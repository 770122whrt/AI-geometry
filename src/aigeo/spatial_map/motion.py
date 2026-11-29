"""General 3D motion sweeps, hinge inference, and parametric enclosure modeling.

Pure-geometry primitives in the ``spatial_map`` layer (one-way DAG: imports only ``io``,
``kernel``, ``facts``, and ``spatial_map`` — never ``agent``, ``tasks``, or ``eval``).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal

import manifold3d as m3
import numpy as np
import trimesh
from numpy.typing import NDArray
from shapely.geometry import MultiPolygon, Polygon, box

from aigeo.facts.relations import detect_slab_through_openings
from aigeo.io import RawPart, RawScene
from aigeo.kernel import (
    ANG_RES_DEG,
    AREA_EPS,
    LEN_TOL,
    NORMAL_DOT_TOL,
    REL_TOL,
    VOL_EPS,
    aabb_distance_lower_bound,
    footprint_center_uv,
    mesh_surface_distance,
    project_mesh_footprint,
    solid_intersection_volume_m3,
)
from aigeo.spatial_map.branch import BranchStore
from aigeo.spatial_map.frame import RoomFrame, build_room_frame, rotate_part_around_axis
from aigeo.spatial_map.openings import WallOpening, detect_wall_openings, door_distance_m

CONTACT_GAP_TOL_M: float = 1e-5
ROTATIONAL_SWEEP_STEP_DEG = 0.5
DEFAULT_CIRCULAR_SEGMENTS = 128
EnclosureWindowShape = Literal["rect", "circle", "square"]


def _as_part_list(parts: Sequence[RawPart] | RawPart) -> list[RawPart]:
    if isinstance(parts, RawPart):
        return [parts]
    return list(parts)


def _normalize_vec(
    vec: NDArray[np.float64] | Sequence[float],
    name: str = "vector",
) -> NDArray[np.float64]:
    arr = np.asarray(vec, dtype=np.float64)
    if arr.shape != (3,):
        raise ValueError(f"{name} must be a 3D vector, got shape {arr.shape}.")
    norm = float(np.linalg.norm(arr))
    if norm < 1e-12:
        raise ValueError(f"{name} has zero length.")
    return arr / norm


# ---- 1. Linear Sweep Collision & Rigid Translation Helpers ----


def translate_part_world(
    part: RawPart,
    delta_world: NDArray[np.float64] | Sequence[float],
) -> RawPart:
    """Return a rigidly translated copy of ``part`` by ``delta_world`` (meters)."""
    delta = np.asarray(delta_world, dtype=np.float64)
    if delta.shape != (3,):
        raise ValueError(f"delta_world must be a 3D vector, got shape {delta.shape}.")
    verts = np.array(part.vertices + delta[None, :], dtype=np.float64, copy=True)
    verts.setflags(write=False)
    return RawPart(part_id=part.part_id, vertices=verts, faces=part.faces)


def translate_parts_along(
    parts: Sequence[RawPart] | RawPart,
    direction: NDArray[np.float64] | Sequence[float],
    distance_m: float,
) -> list[RawPart]:
    """Rigidly translate one or more parts by ``distance_m`` along unit ``direction``."""
    unit_dir = _normalize_vec(direction, "direction")
    delta = float(distance_m) * unit_dir
    return [translate_part_world(p, delta) for p in _as_part_list(parts)]


def linear_sweep_collision(
    moving_parts: Sequence[RawPart] | RawPart,
    obstacle_parts: Sequence[RawPart] | RawPart,
    direction: NDArray[np.float64] | Sequence[float],
    distance_m: float,
    *,
    num_steps: int = 40,
    critical_distances_m: Sequence[float] = (),
) -> dict[str, Any]:
    """Sweep ``moving_parts`` linearly along unit ``direction`` over ``[0, distance_m]``.

    Samples ``num_steps + 1`` uniform distances plus any ``critical_distances_m`` inside
    ``[0, distance_m]``. Uses an exact AABB lower-bound fast-path before calling
    ``solid_intersection_volume_m3``, and computes exact minimum surface distance across
    the sweep via AABB branch-and-bound when separated.
    """
    movers = _as_part_list(moving_parts)
    obstacles = _as_part_list(obstacle_parts)
    unit_dir = _normalize_vec(direction, "direction")
    dist = float(distance_m)
    if dist < 0.0:
        raise ValueError(f"distance_m must be >= 0, got {dist}.")

    if dist <= 1e-12:
        sample_ds = [0.0]
    else:
        n_u = max(1, int(num_steps))
        uniform_d = list(np.linspace(0.0, dist, n_u + 1, dtype=np.float64))
        raw_ds = sorted(
            float(d)
            for d in (uniform_d + list(critical_distances_m))
            if -1e-9 <= float(d) <= dist + 1e-9
        )
        sample_ds = []
        for d in raw_ds:
            clamped = max(0.0, min(dist, d))
            if not sample_ds or abs(clamped - sample_ds[-1]) > 1e-7:
                sample_ds.append(clamped)
        if not sample_ds or abs(sample_ds[0] - 0.0) > 1e-9:
            sample_ds.insert(0, 0.0)
        if abs(sample_ds[-1] - dist) > 1e-9:
            sample_ds.append(dist)

    max_inter_vol = 0.0
    final_inter_vol = 0.0
    collision_steps = 0
    first_collision_d: float | None = None

    # Track per-(step, mover, obstacle) AABB lower bounds for exact branch-and-bound min distance
    step_pair_lbs: list[tuple[float, int, int, int]] = []
    any_pos_vol = False

    for step_idx, d in enumerate(sample_ds):
        shift = d * unit_dir
        step_vol = 0.0
        for mi, mp in enumerate(movers):
            v_step = mp.vertices + shift[None, :]
            for oi, op in enumerate(obstacles):
                lb = aabb_distance_lower_bound(v_step, op.vertices)
                step_pair_lbs.append((lb, step_idx, mi, oi))
                if lb > 0.0:
                    vol = 0.0
                else:
                    vol, _ = solid_intersection_volume_m3(v_step, mp.faces, op.vertices, op.faces)
                if vol > 0.0:
                    any_pos_vol = True
                step_vol += float(vol)

        if step_vol > max_inter_vol:
            max_inter_vol = step_vol
        if step_vol > VOL_EPS:
            collision_steps += 1
            if first_collision_d is None:
                first_collision_d = d
        if step_idx == len(sample_ds) - 1:
            final_inter_vol = step_vol

    # Exact minimum surface distance across all steps when separated
    min_surf_dist: float | None
    min_surf_dist_at: float | None
    if not movers or not obstacles:
        min_surf_dist = None
        min_surf_dist_at = None
    elif any_pos_vol:
        min_surf_dist = 0.0
        min_surf_dist_at = first_collision_d if first_collision_d is not None else sample_ds[-1]
    else:
        min_surf_dist = float("inf")
        min_surf_dist_at = sample_ds[0]
        # Prefer smallest AABB lower bound (tie-break toward final endpoint first)
        for lb, step_idx, mi, oi in sorted(step_pair_lbs, key=lambda t: (t[0], -t[1])):
            if lb >= min_surf_dist:
                break
            d = sample_ds[step_idx]
            mp = movers[mi]
            op = obstacles[oi]
            v_step = mp.vertices + (d * unit_dir)[None, :]
            surf_d = float(
                mesh_surface_distance(
                    v_step, mp.faces, op.vertices, op.faces, edge_sample_step=0.05
                )
            )
            if surf_d < min_surf_dist:
                min_surf_dist = surf_d
                min_surf_dist_at = d
            if min_surf_dist <= 1e-6:
                break

    final_delta = dist * unit_dir
    return {
        "collision_free": collision_steps == 0,
        "collision_step_count": int(collision_steps),
        "first_collision_distance_m": (
            round(float(first_collision_d), 6) if first_collision_d is not None else None
        ),
        "max_intersection_vol_m3": round(float(max_inter_vol), 9),
        "final_intersection_vol_m3": round(float(final_inter_vol), 9),
        "min_surface_distance_m": (
            round(float(min_surf_dist), 6) if min_surf_dist is not None else None
        ),
        "min_surface_distance_at_m": (
            round(float(min_surf_dist_at), 6) if min_surf_dist_at is not None else None
        ),
        "steps_evaluated": len(sample_ds),
        "distance_m": round(dist, 6),
        "direction": [round(float(x), 6) for x in unit_dir],
        "final_translation_world_m": [round(float(x), 6) for x in final_delta],
    }


# ---- 2. Pure-Geometry Hinge Axis Inference & Rotational Sweep Collision ----


def _dominant_horizontal_normal(
    part: RawPart,
    up_axis: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Extract area-weighted dominant planar normal perpendicular to ``up_axis``."""
    up = _normalize_vec(up_axis, "up_axis")
    mesh = part.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    horiz_mask = (np.abs(normals @ up) < 0.2) & (areas > 1e-9)
    if not np.any(horiz_mask):
        raise ValueError(f"Part {part.part_id} has no predominantly horizontal planar faces.")

    proj = normals[horiz_mask] - (normals[horiz_mask] @ up)[:, None] * up[None, :]
    norms = np.linalg.norm(proj, axis=1, keepdims=True)
    valid = norms[:, 0] > 1e-9
    proj = proj[valid] / norms[valid]
    h_areas = areas[horiz_mask][valid]

    clusters_n: list[NDArray[np.float64]] = []
    clusters_a: list[float] = []
    for n, a in zip(proj, h_areas, strict=True):
        matched = False
        for idx, cn in enumerate(clusters_n):
            dot = float(np.dot(cn, n))
            if abs(dot) >= NORMAL_DOT_TOL:
                aligned = n if dot >= 0.0 else -n
                new_a = clusters_a[idx] + float(a)
                avg = cn * clusters_a[idx] + aligned * float(a)
                avg_norm = float(np.linalg.norm(avg))
                if avg_norm > 1e-12:
                    clusters_n[idx] = avg / avg_norm
                clusters_a[idx] = new_a
                matched = True
                break
        if not matched:
            clusters_n.append(n.copy())
            clusters_a.append(float(a))

    best = clusters_n[int(np.argmax(clusters_a))]
    return best / np.linalg.norm(best)


def infer_hinge_axis(
    slab_part: RawPart,
    handle_part: RawPart | None,
    up_axis: NDArray[np.float64] | Sequence[float],
    wall_part: RawPart | None = None,
    *,
    inward_dir: NDArray[np.float64] | Sequence[float] | None = None,
) -> dict[str, Any]:
    """Infer vertical hinge axis, closed 0 deg direction, and inward sweep axis from geometry.

    Matches Task 08 exact definition: the hinge axis is the vertical centerline through the
    thickness midpoint of the narrow vertical edge of ``slab_part`` FARTHER from ``handle_part``.
    When ``wall_part`` is supplied, derives the closed 0 deg direction along the host wall plane,
    the current opening angle ``current_angle_deg``, and the right-hand ``axis_world`` that sweeps
    from closed (0 deg) toward the open/inward side (+90 deg).
    """
    up = _normalize_vec(up_axis, "up_axis")
    n_leaf = _dominant_horizontal_normal(slab_part, up)
    t_leaf = np.cross(up, n_leaf)
    t_leaf = t_leaf / np.linalg.norm(t_leaf)

    s_proj = slab_part.vertices @ t_leaf
    q_proj = slab_part.vertices @ n_leaf
    h_proj = slab_part.vertices @ up
    s_min, s_max = float(s_proj.min()), float(s_proj.max())
    q_min, q_max = float(q_proj.min()), float(q_proj.max())
    h_min, h_max = float(h_proj.min()), float(h_proj.max())

    q_mid = 0.5 * (q_min + q_max)
    h_mid = 0.5 * (h_min + h_max)
    edge0 = s_min * t_leaf + q_mid * n_leaf + h_mid * up
    edge1 = s_max * t_leaf + q_mid * n_leaf + h_mid * up

    if handle_part is not None:
        handle_c = np.asarray(handle_part.to_trimesh().centroid, dtype=np.float64)
        d0 = float(np.linalg.norm((edge0 - handle_c) - float(np.dot(edge0 - handle_c, up)) * up))
        d1 = float(np.linalg.norm((edge1 - handle_c) - float(np.dot(edge1 - handle_c, up)) * up))
        if d0 >= d1:
            hinge_pivot = edge0
            leaf_dir_orig = t_leaf
        else:
            hinge_pivot = edge1
            leaf_dir_orig = -t_leaf
    elif wall_part is not None:
        n_wall_fb = _dominant_horizontal_normal(wall_part, up)
        wall_q = wall_part.vertices @ n_wall_fb
        wall_q_mid = 0.5 * float(wall_q.min() + wall_q.max())
        d0 = abs(float(edge0 @ n_wall_fb) - wall_q_mid)
        d1 = abs(float(edge1 @ n_wall_fb) - wall_q_mid)
        if d0 <= d1:
            hinge_pivot = edge0
            leaf_dir_orig = t_leaf
        else:
            hinge_pivot = edge1
            leaf_dir_orig = -t_leaf
    else:
        hinge_pivot = edge0
        leaf_dir_orig = t_leaf

    # Determine closed direction (0 deg), inward direction (+90 deg), and current angle
    if wall_part is not None:
        n_wall = _dominant_horizontal_normal(wall_part, up)
        t_wall = np.cross(up, n_wall)
        t_wall = t_wall / np.linalg.norm(t_wall)

        # Prefer opening center along wall tangent when an opening is present near the hinge
        leaf_dir_closed: NDArray[np.float64] | None = None
        wall_ops = detect_slab_through_openings(wall_part, up)
        if wall_ops:
            wall_centroid = wall_part.vertices.mean(axis=0)
            # Reconstruct slab_t used by detect_slab_through_openings (wall dominant tangent)
            best_op = min(
                wall_ops,
                key=lambda op: abs(
                    0.5 * (op.t_min_m + op.t_max_m)
                    - float((hinge_pivot - wall_centroid) @ t_wall)
                ),
            )
            op_center_t = 0.5 * (best_op.t_min_m + best_op.t_max_m)
            hinge_t = float((hinge_pivot - wall_centroid) @ t_wall)
            if abs(op_center_t - hinge_t) > 0.05:
                leaf_dir_closed = t_wall if (op_center_t - hinge_t) >= 0.0 else -t_wall

        if leaf_dir_closed is None:
            dot_tw = float(np.dot(leaf_dir_orig, t_wall))
            leaf_dir_closed = t_wall if dot_tw >= 0.0 else -t_wall

        # Orient wall_inward normal
        if inward_dir is not None:
            in_vec = _normalize_vec(inward_dir, "inward_dir")
            wall_inward = n_wall if float(np.dot(n_wall, in_vec)) >= 0.0 else -n_wall
        else:
            dot_nw = float(np.dot(leaf_dir_orig, n_wall))
            if abs(dot_nw) > 0.02:
                wall_inward = n_wall if dot_nw > 0.0 else -n_wall
            elif handle_part is not None:
                hc = np.asarray(handle_part.to_trimesh().centroid, dtype=np.float64)
                w_mid = 0.5 * float(
                    (wall_part.vertices @ n_wall).min() + (wall_part.vertices @ n_wall).max()
                )
                wall_inward = n_wall if float(hc @ n_wall) - w_mid >= 0.0 else -n_wall
            else:
                wall_inward = n_wall

        orig_angle_deg = math.degrees(
            math.atan2(
                float(np.dot(leaf_dir_orig, wall_inward)),
                float(np.dot(leaf_dir_orig, leaf_dir_closed)),
            )
        )
    else:
        leaf_dir_closed = leaf_dir_orig
        if inward_dir is not None:
            in_vec = _normalize_vec(inward_dir, "inward_dir")
            wall_inward = n_leaf if float(np.dot(n_leaf, in_vec)) >= 0.0 else -n_leaf
        else:
            wall_inward = np.cross(up, leaf_dir_closed)
            wall_inward = wall_inward / np.linalg.norm(wall_inward)
        orig_angle_deg = 0.0

    sweep_sign = 1.0 if float(np.dot(np.cross(up, leaf_dir_closed), wall_inward)) > 0.0 else -1.0
    sweep_axis = sweep_sign * up

    return {
        "slab_part_id": slab_part.part_id,
        "handle_part_id": handle_part.part_id if handle_part is not None else None,
        "wall_part_id": wall_part.part_id if wall_part is not None else None,
        "pivot_world": [round(float(x), 6) for x in hinge_pivot],
        "axis_world": [round(float(x), 6) for x in sweep_axis],
        "leaf_dir_orig": [round(float(x), 6) for x in leaf_dir_orig],
        "leaf_dir_closed": [round(float(x), 6) for x in leaf_dir_closed],
        "inward_dir": [round(float(x), 6) for x in wall_inward],
        "current_angle_deg": round(float(orig_angle_deg), 4),
        "slab_width_m": round(float(s_max - s_min), 6),
        "slab_thickness_m": round(float(q_max - q_min), 6),
        "slab_height_m": round(float(h_max - h_min), 6),
    }


def _bisect_transition(
    predicate: Any,
    lo: float,
    hi: float,
    lo_val: bool,
    tol_deg: float,
) -> float:
    """Bisect a boolean transition on [lo, hi] down to <= tol_deg and return midpoint."""
    a, b = lo, hi
    while abs(b - a) > tol_deg:
        mid = 0.5 * (a + b)
        if bool(predicate(mid)) == lo_val:
            a = mid
        else:
            b = mid
    return 0.5 * (a + b)


def _merge_angle_intervals(intervals: list[list[float]]) -> list[list[float]]:
    """Merge sorted/unsorted numeric [start, end] angle intervals."""
    if not intervals:
        return []
    ordered = sorted(([min(a, b), max(a, b)] for a, b in intervals), key=lambda x: x[0])
    out: list[list[float]] = [[ordered[0][0], ordered[0][1]]]
    for s, e in ordered[1:]:
        if s <= out[-1][1] + 0.02:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [[round(a, 4), round(b, 4)] for a, b in out]


def _sweep_pair_rotational(
    moving: RawPart,
    obstacle: RawPart,
    pivot: NDArray[np.float64],
    axis: NDArray[np.float64],
    *,
    start_deg: float,
    end_deg: float,
    step_deg: float,
    refine_tol_deg: float,
    current_angle_deg: float,
) -> dict[str, Any]:
    """Sweep one rigid moving part against one rigid obstacle over [start_deg, end_deg]."""
    n_steps = math.ceil(abs(end_deg - start_deg) / step_deg) + 1
    angles = np.linspace(start_deg, end_deg, n_steps).tolist()
    obs_v = obstacle.vertices
    obs_f = obstacle.faces
    max_radius = float(np.linalg.norm(np.cross(moving.vertices - pivot, axis), axis=1).max())

    @cache
    def _vol_and_lb(theta_deg: float) -> tuple[float, float, RawPart]:
        rp = rotate_part_around_axis(moving, pivot, axis, theta_deg - current_angle_deg)
        lb = aabb_distance_lower_bound(rp.vertices, obs_v)
        if lb > 0.0:
            return 0.0, lb, rp
        vol, _ = solid_intersection_volume_m3(rp.vertices, rp.faces, obs_v, obs_f)
        return vol, 0.0, rp

    @cache
    def _gap(theta_deg: float) -> float:
        vol, _, rp = _vol_and_lb(theta_deg)
        if vol > 0.0:
            return 0.0
        return mesh_surface_distance(rp.vertices, rp.faces, obs_v, obs_f, exact=True)

    def _is_overlap(theta_deg: float) -> bool:
        vol, _, _ = _vol_and_lb(theta_deg)
        return vol > VOL_EPS

    def _is_contact(theta_deg: float) -> bool:
        vol, lb, _ = _vol_and_lb(theta_deg)
        return vol > 0.0 or (lb <= CONTACT_GAP_TOL_M and _gap(theta_deg) <= CONTACT_GAP_TOL_M)

    def _safe_angle(gap_m: float) -> float:
        if gap_m > 2.0 * max_radius:
            return math.inf
        return math.degrees(2.0 * math.asin(min(1.0, gap_m / (2.0 * max_radius))))

    def _interval_is_clear(theta_deg: float, span_deg: float) -> bool:
        _, lb, _ = _vol_and_lb(theta_deg)
        # Every moving surface point travels at most the largest-radius chord.
        # Use the exact gap if the AABB cannot certify the interval by itself.
        if lb > CONTACT_GAP_TOL_M and _safe_angle(lb - CONTACT_GAP_TOL_M) > span_deg:
            return True
        gap = _gap(theta_deg) - CONTACT_GAP_TOL_M
        return gap > 0.0 and _safe_angle(gap) > span_deg

    sample_angles = set(angles)
    # At this angular spacing at least one sample near a true grazing pose
    # lies within the contact tolerance, even where the gap just touches zero.
    min_step = min(refine_tol_deg, _safe_angle(CONTACT_GAP_TOL_M))

    def _guard_interval(a: float, b: float) -> None:
        span = abs(b - a)
        mid = a + 0.5 * (b - a)
        if span <= min_step or mid == a or mid == b:
            return
        if span <= ROTATIONAL_SWEEP_STEP_DEG and _is_overlap(a) and _is_overlap(b):
            return
        if _interval_is_clear(a, span) or _interval_is_clear(b, span):
            return
        sample_angles.add(mid)
        if span <= ANG_RES_DEG and _is_contact(a) and _is_contact(b):
            return
        _guard_interval(a, mid)
        _guard_interval(mid, b)

    for a, b in zip(angles[:-1], angles[1:], strict=True):
        _guard_interval(a, b)

    all_angles = sorted(sample_angles, reverse=end_deg < start_deg)
    all_vols = np.asarray([_vol_and_lb(t)[0] for t in all_angles])
    max_vol = float(all_vols.max())
    if max_vol > 0.0:
        min_gap_m = 0.0
        min_gap_angle_deg = all_angles[int(np.flatnonzero(all_vols > 0.0)[0])]
    else:
        min_gap_m = math.inf
        min_gap_angle_deg = all_angles[0]
        # A pose's AABB bound can also rule it out of the sampled minimum.
        for theta_deg in sorted(all_angles, key=lambda t: _vol_and_lb(t)[1]):
            if _vol_and_lb(theta_deg)[1] >= min_gap_m:
                break
            gap = _gap(theta_deg)
            if gap < min_gap_m:
                min_gap_m, min_gap_angle_deg = gap, theta_deg

    # Extract overlap intervals (vol > VOL_EPS) with bisection down to <= refine_tol_deg
    ov_flags = all_vols > VOL_EPS
    intervals: list[list[float]] = []
    cur_start: float | None = float(all_angles[0]) if bool(ov_flags[0]) else None

    for i in range(len(all_angles) - 1):
        f0 = bool(ov_flags[i])
        f1 = bool(ov_flags[i + 1])
        if (not f0) and f1:
            cur_start = _bisect_transition(
                _is_overlap,
                float(all_angles[i]),
                float(all_angles[i + 1]),
                False,
                refine_tol_deg,
            )
        elif f0 and (not f1):
            t_end = _bisect_transition(
                _is_overlap,
                float(all_angles[i]),
                float(all_angles[i + 1]),
                True,
                refine_tol_deg,
            )
            if cur_start is not None:
                intervals.append([min(cur_start, t_end), max(cur_start, t_end)])
                cur_start = None
    if cur_start is not None:
        end_v = float(all_angles[-1])
        intervals.append([min(cur_start, end_v), max(cur_start, end_v)])

    merged_intervals = _merge_angle_intervals(intervals)

    # Exact first_contact_angle_deg via bisection down to <= refine_tol_deg
    first_contact: float | None = None
    if _is_contact(all_angles[0]):
        first_contact = all_angles[0]
    else:
        for a, b in zip(all_angles[:-1], all_angles[1:], strict=True):
            if _is_contact(b):
                first_contact = _bisect_transition(_is_contact, a, b, False, refine_tol_deg)
                break

    return {
        "moving_part_id": moving.part_id,
        "obstacle_part_id": obstacle.part_id,
        "sampled_angles_count": len(all_angles),
        "first_contact_angle_deg": round(first_contact, 4) if first_contact is not None else None,
        "overlap_intervals_deg": merged_intervals,
        "has_contact": first_contact is not None,
        "has_overlap": len(merged_intervals) > 0,
        "max_overlap_volume_m3": round(float(max_vol), 9),
        "min_clearance_m": round(float(min_gap_m), 6),
        "min_clearance_angle_deg": round(float(min_gap_angle_deg), 4),
    }


def rotational_sweep_collision(
    moving_parts: Sequence[RawPart] | RawPart,
    obstacle_parts: Sequence[RawPart] | RawPart,
    pivot_world: NDArray[np.float64] | Sequence[float],
    axis_world: NDArray[np.float64] | Sequence[float],
    start_deg: float,
    end_deg: float,
    *,
    step_deg: float = ROTATIONAL_SWEEP_STEP_DEG,
    refine_tol_deg: float = 0.005,
    current_angle_deg: float = 0.0,
) -> dict[str, Any]:
    """Continuously sweep rigid ``moving_parts`` around ``(pivot_world, axis_world)`` vs obstacles.

    Starts with a grid no wider than ``step_deg`` (default 0.5 deg). It subdivides
    unproven clearance intervals using a bound on rotational displacement and bisects
    observed transitions to ``refine_tol_deg``. The minimum clearance is over evaluated poses.
    """
    if step_deg <= 0.0:
        raise ValueError(f"step_deg must be > 0, got {step_deg}.")
    if refine_tol_deg <= 0.0:
        raise ValueError(f"refine_tol_deg must be > 0, got {refine_tol_deg}.")

    movers = _as_part_list(moving_parts)
    obstacles = _as_part_list(obstacle_parts)
    pivot = np.asarray(pivot_world, dtype=np.float64)
    if pivot.shape != (3,):
        raise ValueError(f"pivot_world must be a 3D point, got shape {pivot.shape}.")
    axis = _normalize_vec(axis_world, "axis_world")

    pair_results: list[dict[str, Any]] = []
    for mp in movers:
        for op in obstacles:
            pair_results.append(
                _sweep_pair_rotational(
                    mp,
                    op,
                    pivot,
                    axis,
                    start_deg=float(start_deg),
                    end_deg=float(end_deg),
                    step_deg=float(step_deg),
                    refine_tol_deg=float(refine_tol_deg),
                    current_angle_deg=float(current_angle_deg),
                )
            )

    ascending = float(end_deg) >= float(start_deg)
    contact_pairs = [r for r in pair_results if r["first_contact_angle_deg"] is not None]
    if contact_pairs:
        best_c = (
            min(contact_pairs, key=lambda r: float(r["first_contact_angle_deg"]))
            if ascending
            else max(contact_pairs, key=lambda r: float(r["first_contact_angle_deg"]))
        )
        first_contact = float(best_c["first_contact_angle_deg"])
        contact_mover_id = str(best_c["moving_part_id"])
        contact_obs_id = str(best_c["obstacle_part_id"])
    else:
        first_contact = None
        contact_mover_id = None
        contact_obs_id = None

    all_intervals: list[list[float]] = []
    for r in pair_results:
        all_intervals.extend(r["overlap_intervals_deg"])
    combined_intervals = _merge_angle_intervals(all_intervals)

    if pair_results:
        min_pair = min(pair_results, key=lambda r: float(r["min_clearance_m"]))
        min_clearance_m = float(min_pair["min_clearance_m"])
        min_clearance_angle_deg = float(min_pair["min_clearance_angle_deg"])
        max_vol = max(float(r["max_overlap_volume_m3"]) for r in pair_results)
    else:
        min_clearance_m = None
        min_clearance_angle_deg = None
        max_vol = 0.0

    overlap_start = combined_intervals[0][0] if combined_intervals else None
    overlap_end = combined_intervals[-1][1] if combined_intervals else None
    has_contact = first_contact is not None
    has_overlap = len(combined_intervals) > 0

    return {
        "start_deg": float(start_deg),
        "end_deg": float(end_deg),
        "step_deg": float(step_deg),
        "refine_tol_deg": float(refine_tol_deg),
        "current_angle_deg": float(current_angle_deg),
        "angle_res_deg": ANG_RES_DEG,
        "collision_free": (not has_contact) and (not has_overlap),
        "has_contact": has_contact,
        "has_overlap": has_overlap,
        "first_contact_angle_deg": round(first_contact, 4) if first_contact is not None else None,
        "first_contact_angle_1dp_deg": (
            round(first_contact, 1) if first_contact is not None else None
        ),
        "contact_moving_part_id": contact_mover_id,
        "contact_obstacle_part_id": contact_obs_id,
        "overlap_start_deg": round(overlap_start, 4) if overlap_start is not None else None,
        "overlap_end_deg": round(overlap_end, 4) if overlap_end is not None else None,
        "overlap_intervals_deg": combined_intervals,
        "overlap_intervals_1dp_deg": [[round(a, 1), round(b, 1)] for a, b in combined_intervals],
        "max_overlap_volume_m3": round(float(max_vol), 9),
        "min_clearance_m": (
            round(float(min_clearance_m), 6) if min_clearance_m is not None else None
        ),
        "min_clearance_angle_deg": (
            round(float(min_clearance_angle_deg), 4)
            if min_clearance_angle_deg is not None
            else None
        ),
        "per_pair": pair_results,
    }


# ---- 3. Parametric Enclosure Model (width + rect/circle window on continuous branch) ----


def _normalize_window_shape(window_shape: str) -> Literal["rect", "circle"]:
    if window_shape in ("rect", "square"):
        return "rect"
    if window_shape == "circle":
        return "circle"
    raise ValueError(
        f"window_shape must be 'rect', 'square', or 'circle', got {window_shape!r}."
    )


def _manifold_to_world_part(part_id: str, mf: m3.Manifold, frame: RoomFrame) -> RawPart:
    """Convert a local-(u,v,h) manifold3d solid to an immutable world-space RawPart."""
    if mf.status() != m3.Error.NoError:
        raise RuntimeError(f"manifold3d error for {part_id}: {mf.status()}")
    if mf.volume() <= 0.0:
        raise RuntimeError(f"manifold3d produced non-positive volume for {part_id}: {mf.volume()}")

    mesh = mf.to_mesh64()
    local_v = np.asarray(mesh.vert_properties[:, :3], dtype=np.float64)
    faces = np.asarray(mesh.tri_verts, dtype=np.int64)
    world_v = np.array(frame.local_to_world(local_v), dtype=np.float64, copy=True)

    tm = trimesh.Trimesh(vertices=world_v, faces=faces, process=False)
    if tm.volume < 0.0:
        faces = np.array(faces[:, [0, 2, 1]], dtype=np.int64, copy=True)

    world_v.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=world_v, faces=faces)


def _translate_part_along_u(part: RawPart, frame: RoomFrame, delta_u_m: float) -> RawPart:
    """Rigidly translate a RawPart along ``frame.u_axis`` by ``delta_u_m`` (meters)."""
    return translate_part_world(part, float(delta_u_m) * frame.u_axis)


def _build_local_box_manifold(
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    h0: float,
    h1: float,
) -> m3.Manifold:
    """Build a watertight axis-aligned box in local (u, v, h) coordinates."""
    du, dv, dh = u1 - u0, v1 - v0, h1 - h0
    if du <= 0.0 or dv <= 0.0 or dh <= 0.0:
        raise ValueError(f"Degenerate box dimensions: du={du}, dv={dv}, dh={dh}")
    return m3.Manifold.cube((float(du), float(dv), float(dh)), center=False).translate(
        (float(u0), float(v0), float(h0))
    )


def _equal_area_polygon_radius(area_m2: float, segments: int) -> float:
    """Radius of a regular polygon whose area equals ``area_m2``."""
    return math.sqrt(2.0 * area_m2 / (segments * math.sin(math.tau / segments)))


def _build_back_wall_manifold(
    *,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    h0: float,
    h1: float,
    u_center: float,
    h_center: float,
    window_shape: Literal["rect", "circle"],
    win_width_m: float,
    win_height_m: float,
    win_area_m2: float,
    circular_segments: int,
) -> m3.Manifold:
    """Build watertight back wall solid with centered rectangular or equal-area circular opening."""
    wall_solid = _build_local_box_manifold(u0, u1, v0, v1, h0, h1)
    v_mid = 0.5 * (v0 + v1)
    cutter_depth = (v1 - v0) + 0.4

    if window_shape == "rect":
        cutter = m3.Manifold.cube(
            (float(win_width_m), float(cutter_depth), float(win_height_m)),
            center=True,
        ).translate((float(u_center), float(v_mid), float(h_center)))
    else:
        radius = _equal_area_polygon_radius(win_area_m2, circular_segments)
        cutter = (
            m3.Manifold.cylinder(
                height=float(cutter_depth),
                radius_low=float(radius),
                radius_high=float(radius),
                circular_segments=int(circular_segments),
                center=True,
            )
            .rotate((90.0, 0.0, 0.0))
            .translate((float(u_center), float(v_mid), float(h_center)))
        )
    return wall_solid - cutter


def _build_circular_frame_manifold(
    *,
    u_center: float,
    h_center: float,
    v0: float,
    v1: float,
    r_outer: float,
    r_inner: float,
    circular_segments: int,
) -> m3.Manifold:
    """Build a watertight circular annular window frame centered at (u_center, h_center)."""
    if r_inner <= 0.0 or r_inner >= r_outer:
        raise ValueError(f"Invalid circular frame radii: r_inner={r_inner}, r_outer={r_outer}")
    depth_v = v1 - v0
    v_mid = 0.5 * (v0 + v1)
    outer = m3.Manifold.cylinder(
        height=float(depth_v),
        radius_low=float(r_outer),
        radius_high=float(r_outer),
        circular_segments=int(circular_segments),
        center=True,
    )
    inner = m3.Manifold.cylinder(
        height=float(depth_v + 0.2),
        radius_low=float(r_inner),
        radius_high=float(r_inner),
        circular_segments=int(circular_segments),
        center=True,
    )
    return (
        (outer - inner)
        .rotate((90.0, 0.0, 0.0))
        .translate((float(u_center), float(v_mid), float(h_center)))
    )


def _build_circular_glass_manifold(
    *,
    u_center: float,
    h_center: float,
    v0: float,
    v1: float,
    r_glass: float,
    circular_segments: int,
) -> m3.Manifold:
    """Build a watertight circular recessed window glass disc centered at (u_center, h_center)."""
    if r_glass <= 0.0:
        raise ValueError(f"Invalid circular glass radius: r_glass={r_glass}")
    depth_v = v1 - v0
    v_mid = 0.5 * (v0 + v1)
    return (
        m3.Manifold.cylinder(
            height=float(depth_v),
            radius_low=float(r_glass),
            radius_high=float(r_glass),
            circular_segments=int(circular_segments),
            center=True,
        )
        .rotate((90.0, 0.0, 0.0))
        .translate((float(u_center), float(v_mid), float(h_center)))
    )


def _trim_depth_at_pane(
    trim_depth: tuple[float, float], glass_depth: tuple[float, float]
) -> tuple[float, float]:
    """Seat the equal-area pane against the trim while keeping solid interiors disjoint."""
    trim_front, trim_back = trim_depth
    pane_front, pane_back = glass_depth
    if pane_front - trim_front >= trim_back - pane_back:
        front = trim_front if trim_front < pane_front else pane_front - (trim_back - trim_front)
        return front, pane_front
    back = trim_back if trim_back > pane_back else pane_back + (trim_back - trim_front)
    return pane_back, back


def _measure_window_frame_bar_and_glass_inset(
    wf: RawPart,
    wg: RawPart | None,
    frame: RoomFrame,
) -> tuple[float, float]:
    """Measure window frame bar width and glass radial inset purely from baseline geometry."""
    wf_uvh = frame.world_to_local(wf.vertices)
    ou0, ou1 = float(wf_uvh[:, 0].min()), float(wf_uvh[:, 0].max())
    oh0, oh1 = float(wf_uvh[:, 2].min()), float(wf_uvh[:, 2].max())

    bar_width: float | None = None
    wf_2d = project_mesh_footprint(wf.vertices, wf.faces, frame.origin, frame.u_axis, frame.up_axis)
    if not wf_2d.is_empty:
        voids = box(ou0, oh0, ou1, oh1).difference(wf_2d)
        if isinstance(voids, Polygon) and voids.area > 1e-3:
            iu0, ih0, iu1, ih1 = voids.bounds
            bars = [iu0 - ou0, ou1 - iu1, ih0 - oh0, oh1 - ih1]
            positive_bars = [b for b in bars if b > 1e-4]
            if positive_bars:
                bar_width = float(np.mean(positive_bars))
        elif isinstance(voids, MultiPolygon):
            polys = [g for g in voids.geoms if isinstance(g, Polygon) and g.area > 1e-3]
            if polys:
                main_void = max(polys, key=lambda g: g.area)
                iu0, ih0, iu1, ih1 = main_void.bounds
                bars = [iu0 - ou0, ou1 - iu1, ih0 - oh0, oh1 - ih1]
                positive_bars = [b for b in bars if b > 1e-4]
                if positive_bars:
                    bar_width = float(np.mean(positive_bars))

    glass_inset: float | None = None
    if wg is not None:
        wg_uvh = frame.world_to_local(wg.vertices)
        gu0, gu1 = float(wg_uvh[:, 0].min()), float(wg_uvh[:, 0].max())
        gh0, gh1 = float(wg_uvh[:, 2].min()), float(wg_uvh[:, 2].max())
        insets = [gu0 - ou0, ou1 - gu1, gh0 - oh0, oh1 - gh1]
        positive_insets = [x for x in insets if x > 1e-4]
        if positive_insets:
            glass_inset = float(np.mean(positive_insets))

    if bar_width is None:
        bar_width = glass_inset if glass_inset is not None else 0.06
    if glass_inset is None:
        glass_inset = bar_width
    return bar_width, glass_inset


def _analyze_back_wall_opening_2d(
    back_wall: RawPart,
    frame: RoomFrame,
) -> dict[str, Any]:
    """Measure back-wall opening geometry directly from 2D elevation projection void polygon."""
    wall_2d = project_mesh_footprint(
        back_wall.vertices, back_wall.faces, frame.origin, frame.u_axis, frame.up_axis
    )
    if wall_2d.is_empty:
        raise ValueError("Back wall 2D elevation projection is empty.")
    t_min, h_min, t_max, h_max = wall_2d.bounds
    voids = box(t_min, h_min, t_max, h_max).difference(wall_2d)
    if isinstance(voids, Polygon):
        polys = [voids]
    elif isinstance(voids, MultiPolygon):
        polys = list(voids.geoms)
    else:
        polys = [g for g in getattr(voids, "geoms", []) if isinstance(g, Polygon)]
    polys = [p for p in polys if p.area >= 0.1]
    if not polys:
        raise ValueError("No window through-opening detected in back wall.")

    poly = max(polys, key=lambda p: p.area)
    u0, hh0, u1, hh1 = poly.bounds
    uc = 0.5 * (u0 + u1)
    hc = 0.5 * (hh0 + hh1)
    area = float(poly.area)
    perim = float(poly.length)
    circularity = (4.0 * math.pi * area / (perim * perim)) if perim > 1e-9 else 0.0
    coords = np.asarray(poly.exterior.coords[:-1], dtype=np.float64)
    radii = np.hypot(coords[:, 0] - uc, coords[:, 1] - hc)
    mean_r = float(np.mean(radii))
    max_radial_dev = float(np.max(np.abs(radii - mean_r)))
    return {
        "u_min_m": float(u0),
        "u_max_m": float(u1),
        "h_min_m": float(hh0),
        "h_max_m": float(hh1),
        "width_m": float(u1 - u0),
        "height_m": float(hh1 - hh0),
        "center_u_m": float(uc),
        "center_h_m": float(hc),
        "area_m2": area,
        "perimeter_m": perim,
        "circularity": circularity,
        "mean_radius_m": mean_r,
        "max_radial_dev_m": max_radial_dev,
    }


@dataclass(frozen=True)
class EnclosureBaselineSpec:
    """Measured baseline enclosure parameters in local ``(u, v, up)`` coordinates."""

    net_width_m: float
    net_depth_m: float
    wall_height_m: float
    wall_thickness_m: float
    left_wall_thickness_m: float
    right_wall_thickness_m: float
    back_wall_thickness_m: float
    floor_thickness_m: float
    floor_uvh_bounds: tuple[float, float, float, float, float, float]
    back_wall_uvh_bounds: tuple[float, float, float, float, float, float]
    window_width_m: float
    window_height_m: float
    window_area_m2: float
    window_center_u_m: float
    window_center_h_m: float
    window_frame_v_bounds: tuple[float, float]
    window_frame_bar_width_m: float
    window_glass_v_bounds: tuple[float, float]
    window_glass_radial_inset_m: float
    door_opening: dict[str, Any] | None
    chair_baseline_uv_m: tuple[float, float] | None
    chair_baseline_door_dist_m: float | None
    picture_baseline_wall_gap_m: float | None
    floor_id: str
    left_wall_id: str
    right_wall_id: str
    back_wall_id: str
    window_frame_ids: tuple[str, ...]
    window_glass_ids: tuple[str, ...]
    picture_part_ids: tuple[str, ...]
    static_part_ids: tuple[str, ...]
    chair_id: str | None
    room_part_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "net_width_m": round(self.net_width_m, 6),
            "net_depth_m": round(self.net_depth_m, 6),
            "wall_height_m": round(self.wall_height_m, 6),
            "wall_thickness_m": round(self.wall_thickness_m, 6),
            "floor_thickness_m": round(self.floor_thickness_m, 6),
            "window_width_m": round(self.window_width_m, 6),
            "window_height_m": round(self.window_height_m, 6),
            "window_area_m2": round(self.window_area_m2, 6),
            "window_center_u_m": round(self.window_center_u_m, 6),
            "window_center_h_m": round(self.window_center_h_m, 6),
            "window_frame_thickness_m": round(
                self.window_frame_v_bounds[1] - self.window_frame_v_bounds[0], 6
            ),
            "window_frame_bar_width_m": round(self.window_frame_bar_width_m, 6),
            "window_glass_thickness_m": round(
                self.window_glass_v_bounds[1] - self.window_glass_v_bounds[0], 6
            ),
            "door_opening": self.door_opening,
            "chair_baseline_uv_m": (
                None
                if self.chair_baseline_uv_m is None
                else [round(self.chair_baseline_uv_m[0], 6), round(self.chair_baseline_uv_m[1], 6)]
            ),
            "chair_baseline_door_dist_m": (
                None
                if self.chair_baseline_door_dist_m is None
                else round(self.chair_baseline_door_dist_m, 6)
            ),
            "picture_baseline_wall_gap_m": (
                None
                if self.picture_baseline_wall_gap_m is None
                else round(self.picture_baseline_wall_gap_m, 6)
            ),
        }


@dataclass(frozen=True)
class ParametricEnclosureState:
    """Generated geometry snapshot for a given ``(net_width_m, window_shape)`` vector."""

    net_width_m: float
    window_shape: Literal["rect", "circle"]
    parts: dict[str, RawPart]
    updated_part_ids: tuple[str, ...]


class ParametricEnclosureModel:
    """Reusable parametric room/enclosure updater driven by ``(net_width_m, window_shape)``.

    Operates strictly in room local ``(u, v, up)`` coordinates defined by the baseline
    ``RoomFrame`` and maps back to world space via ``frame.local_to_world``:
      - Left wall inner face stays fixed at ``u = 0``.
      - Floor extends rightward along ``+u`` by ``delta_w = net_width_m - baseline.net_width_m``.
      - Back wall extends rightward along ``+u`` by ``+delta_w`` with centered opening at
        ``u_center = net_width_m / 2`` and preserved vertical center ``h_center``.
      - Window opening supports ``"rect"`` (or alias ``"square"``) and ``"circle"``
        (equal-area ``R = sqrt(area / pi)``), with matching watertight window frame & glass.
      - Right wall and right-wall mounted parts (picture frame/canvas) translate rigidly by
        ``+delta_w`` along ``+u``.
      - Left wall, door assembly, and interior floor furniture remain strictly untouched.
    """

    def __init__(
        self,
        *,
        baseline_frame: RoomFrame,
        baseline_parts: dict[str, RawPart],
        spec: EnclosureBaselineSpec,
        circular_segments: int = DEFAULT_CIRCULAR_SEGMENTS,
    ) -> None:
        self.baseline_frame = baseline_frame
        self.baseline_parts = dict(baseline_parts)
        self.spec = spec
        self.circular_segments = int(circular_segments)
        if self.circular_segments < 3:
            raise ValueError("A circular window polygon needs at least three segments.")
        self._current_width_m: float = spec.net_width_m
        self._current_window_shape: Literal["rect", "circle"] = "rect"
        self._history: list[dict[str, Any]] = [
            {
                "step": "baseline",
                "net_width_m": round(spec.net_width_m, 6),
                "window_shape": "rect",
            }
        ]

    @property
    def current_net_width_m(self) -> float:
        return self._current_width_m

    @property
    def current_window_shape(self) -> Literal["rect", "circle"]:
        return self._current_window_shape

    @property
    def history(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._history)

    @classmethod
    def from_scene(
        cls,
        scene: RawScene,
        frame: RoomFrame,
        roles: dict[str, list[str]],
        openings: Sequence[WallOpening],
        *,
        circular_segments: int = DEFAULT_CIRCULAR_SEGMENTS,
    ) -> ParametricEnclosureModel:
        """Initialize parametric enclosure model purely from measured baseline scene geometry."""
        floor_ids = roles.get("floor", [])
        if not floor_ids:
            raise ValueError("Room roles missing 'floor'.")
        floor_id = floor_ids[0]
        if not (frame.left_wall_id and frame.right_wall_id and frame.back_wall_id):
            raise ValueError("Room frame must have left, right, and back walls.")
        left_id = frame.left_wall_id
        right_id = frame.right_wall_id
        back_id = frame.back_wall_id

        room_pids = tuple(
            sorted(
                {floor_id, left_id, right_id, back_id}
                | {pid for pids in roles.values() for pid in pids}
            )
        )
        baseline_parts = {pid: scene.get(pid) for pid in room_pids}

        floor_uvh = frame.world_to_local(baseline_parts[floor_id].vertices)
        fl_bounds = (
            float(floor_uvh[:, 0].min()),
            float(floor_uvh[:, 0].max()),
            float(floor_uvh[:, 1].min()),
            float(floor_uvh[:, 1].max()),
            float(floor_uvh[:, 2].min()),
            float(floor_uvh[:, 2].max()),
        )

        lw_uvh = frame.world_to_local(baseline_parts[left_id].vertices)
        rw_uvh = frame.world_to_local(baseline_parts[right_id].vertices)
        bw_uvh = frame.world_to_local(baseline_parts[back_id].vertices)
        bw_bounds = (
            float(bw_uvh[:, 0].min()),
            float(bw_uvh[:, 0].max()),
            float(bw_uvh[:, 1].min()),
            float(bw_uvh[:, 1].max()),
            float(bw_uvh[:, 2].min()),
            float(bw_uvh[:, 2].max()),
        )
        t_left = float(lw_uvh[:, 0].max() - lw_uvh[:, 0].min())
        t_right = float(rw_uvh[:, 0].max() - rw_uvh[:, 0].min())
        t_back = float(bw_uvh[:, 1].max() - bw_uvh[:, 1].min())
        wall_t = float(np.median([t_left, t_right, t_back]))

        win_ops = [o for o in openings if (not o.touches_floor) and o.wall_side == "back"]
        if not win_ops:
            win_ops = [
                o
                for o in detect_wall_openings(baseline_parts[back_id], "back", frame)
                if not o.touches_floor
            ]
        if not win_ops:
            raise ValueError("No back-wall window opening detected in baseline enclosure.")
        win_op = win_ops[0]
        win_uc = 0.5 * (win_op.span_min_m + win_op.span_max_m)
        win_hc = 0.5 * (win_op.sill_height_m + win_op.head_height_m)

        wf_ids = tuple(roles.get("window_frame", []))
        wg_ids = tuple(roles.get("window_glass", []))
        if wf_ids:
            wf_part = baseline_parts[wf_ids[0]]
            wg_part = baseline_parts[wg_ids[0]] if wg_ids else None
            wf_uvh = frame.world_to_local(wf_part.vertices)
            wf_v_bounds = (float(wf_uvh[:, 1].min()), float(wf_uvh[:, 1].max()))
            bar_w, glass_inset = _measure_window_frame_bar_and_glass_inset(wf_part, wg_part, frame)
        else:
            wf_v_bounds = (bw_bounds[2] - 0.02, bw_bounds[3] + 0.02)
            bar_w, glass_inset = 0.06, 0.06

        if wg_ids:
            wg_uvh = frame.world_to_local(baseline_parts[wg_ids[0]].vertices)
            wg_v_bounds = (float(wg_uvh[:, 1].min()), float(wg_uvh[:, 1].max()))
        else:
            v_mid = 0.5 * (bw_bounds[2] + bw_bounds[3])
            wg_v_bounds = (v_mid - 0.01, v_mid + 0.01)

        door_ops = [o for o in openings if o.touches_floor]
        door_op = door_ops[0] if door_ops else None

        chair_ids = roles.get("chair", [])
        chair_id = chair_ids[0] if chair_ids else None
        chair_uv: tuple[float, float] | None = None
        chair_door_d: float | None = None
        if chair_id is not None:
            ch = baseline_parts[chair_id]
            ch_fp = project_mesh_footprint(
                ch.vertices, ch.faces, frame.origin, frame.u_axis, frame.v_axis
            )
            chair_uv = footprint_center_uv(ch_fp)
            if door_op is not None:
                chair_door_d = door_distance_m(ch, door_op, frame)

        pic_ids = tuple(
            sorted(set(roles.get("picture_frame", [])) | set(roles.get("picture_canvas", [])))
        )
        pic_gap: float | None = None
        pf_ids = roles.get("picture_frame", [])
        if pf_ids:
            pf_part = baseline_parts[pf_ids[0]]
            rw_part = baseline_parts[right_id]
            pic_gap = mesh_surface_distance(
                pf_part.vertices, pf_part.faces, rw_part.vertices, rw_part.faces
            )

        dynamic_ids = {floor_id, right_id, back_id, *wf_ids, *wg_ids, *pic_ids}
        static_ids = tuple(sorted(pid for pid in room_pids if pid not in dynamic_ids))

        spec = EnclosureBaselineSpec(
            net_width_m=float(frame.net_width_m),
            net_depth_m=float(frame.net_depth_m),
            wall_height_m=float(frame.wall_height_m),
            wall_thickness_m=wall_t,
            left_wall_thickness_m=t_left,
            right_wall_thickness_m=t_right,
            back_wall_thickness_m=t_back,
            floor_thickness_m=float(fl_bounds[5] - fl_bounds[4]),
            floor_uvh_bounds=fl_bounds,
            back_wall_uvh_bounds=bw_bounds,
            window_width_m=float(win_op.width_m),
            window_height_m=float(win_op.height_m),
            window_area_m2=float(win_op.area_m2),
            window_center_u_m=float(win_uc),
            window_center_h_m=float(win_hc),
            window_frame_v_bounds=wf_v_bounds,
            window_frame_bar_width_m=float(bar_w),
            window_glass_v_bounds=wg_v_bounds,
            window_glass_radial_inset_m=float(glass_inset),
            door_opening=door_op.to_dict() if door_op is not None else None,
            chair_baseline_uv_m=chair_uv,
            chair_baseline_door_dist_m=chair_door_d,
            picture_baseline_wall_gap_m=pic_gap,
            floor_id=floor_id,
            left_wall_id=left_id,
            right_wall_id=right_id,
            back_wall_id=back_id,
            window_frame_ids=wf_ids,
            window_glass_ids=wg_ids,
            picture_part_ids=pic_ids,
            static_part_ids=static_ids,
            chair_id=chair_id,
            room_part_ids=room_pids,
        )
        return cls(
            baseline_frame=frame,
            baseline_parts=baseline_parts,
            spec=spec,
            circular_segments=circular_segments,
        )

    def validate_parameters(
        self, net_width_m: float, window_shape: EnclosureWindowShape
    ) -> Literal["rect", "circle"]:
        """Validate parameter feasibility and return normalized window shape."""
        norm_shape = _normalize_window_shape(window_shape)
        if norm_shape == "rect":
            req_span_w = self.spec.window_width_m
            req_span_h = self.spec.window_height_m
        else:
            radius = _equal_area_polygon_radius(self.spec.window_area_m2, self.circular_segments)
            req_span_w = 2.0 * radius
            req_span_h = 2.0 * radius
        min_width = req_span_w + 0.20
        if net_width_m < min_width:
            raise ValueError(
                f"net_width_m={net_width_m:.3f} m is too narrow for {norm_shape} window "
                f"(opening span {req_span_w:.3f} m, minimum width {min_width:.3f} m)."
            )
        if self.spec.window_center_h_m - 0.5 * req_span_h <= 0.02:
            raise ValueError("Window opening extends below floor level.")
        if self.spec.window_center_h_m + 0.5 * req_span_h >= self.spec.wall_height_m - 0.02:
            raise ValueError("Window opening exceeds wall height.")
        return norm_shape

    def generate(
        self,
        net_width_m: float,
        window_shape: EnclosureWindowShape = "rect",
    ) -> ParametricEnclosureState:
        """Pure parametric enclosure geometry generation for ``(net_width_m, window_shape)``."""
        norm_shape = self.validate_parameters(net_width_m, window_shape)
        s = self.spec
        frame = self.baseline_frame
        delta_w = float(net_width_m) - s.net_width_m
        u_center = 0.5 * float(net_width_m)
        h_center = s.window_center_h_m

        out_parts: dict[str, RawPart] = dict(self.baseline_parts)
        updated: list[str] = []

        # 1. Floor slab: left edge fixed, right edge extends by +delta_w
        fu0, fu1, fv0, fv1, fh0, fh1 = s.floor_uvh_bounds
        floor_mf = _build_local_box_manifold(fu0, fu1 + delta_w, fv0, fv1, fh0, fh1)
        out_parts[s.floor_id] = _manifold_to_world_part(s.floor_id, floor_mf, frame)
        updated.append(s.floor_id)

        # 2. Right wall: rigid translation by +delta_w along +u
        out_parts[s.right_wall_id] = _translate_part_along_u(
            self.baseline_parts[s.right_wall_id], frame, delta_w
        )
        updated.append(s.right_wall_id)

        # 3. Right-wall mounted parts (picture frame/canvas): rigid translation by +delta_w
        for pid in s.picture_part_ids:
            out_parts[pid] = _translate_part_along_u(self.baseline_parts[pid], frame, delta_w)
            updated.append(pid)

        # 4. Back wall: left edge fixed, right edge extends by +delta_w, centered window opening
        bu0, bu1, bv0, bv1, bh0, bh1 = s.back_wall_uvh_bounds
        bw_mf = _build_back_wall_manifold(
            u0=bu0,
            u1=bu1 + delta_w,
            v0=bv0,
            v1=bv1,
            h0=bh0,
            h1=bh1,
            u_center=u_center,
            h_center=h_center,
            window_shape=norm_shape,
            win_width_m=s.window_width_m,
            win_height_m=s.window_height_m,
            win_area_m2=s.window_area_m2,
            circular_segments=self.circular_segments,
        )
        out_parts[s.back_wall_id] = _manifold_to_world_part(s.back_wall_id, bw_mf, frame)
        updated.append(s.back_wall_id)

        # 5. Window frame & glass: match centered rect or equal-area circular opening
        if norm_shape == "rect":
            win_du = u_center - s.window_center_u_m
            for pid in s.window_frame_ids:
                out_parts[pid] = _translate_part_along_u(self.baseline_parts[pid], frame, win_du)
                updated.append(pid)
            for pid in s.window_glass_ids:
                out_parts[pid] = _translate_part_along_u(self.baseline_parts[pid], frame, win_du)
                updated.append(pid)
        else:
            r_outer = _equal_area_polygon_radius(s.window_area_m2, self.circular_segments)
            r_inner = r_outer - s.window_frame_bar_width_m
            trim_depth = s.window_frame_v_bounds
            if s.window_glass_ids:
                trim_depth = _trim_depth_at_pane(trim_depth, s.window_glass_v_bounds)
            for pid in s.window_frame_ids:
                wf_mf = _build_circular_frame_manifold(
                    u_center=u_center,
                    h_center=h_center,
                    v0=trim_depth[0],
                    v1=trim_depth[1],
                    r_outer=r_outer,
                    r_inner=r_inner,
                    circular_segments=self.circular_segments,
                )
                out_parts[pid] = _manifold_to_world_part(pid, wf_mf, frame)
                updated.append(pid)
            for pid in s.window_glass_ids:
                wg_mf = _build_circular_glass_manifold(
                    u_center=u_center,
                    h_center=h_center,
                    v0=s.window_glass_v_bounds[0],
                    v1=s.window_glass_v_bounds[1],
                    r_glass=r_outer,
                    circular_segments=self.circular_segments,
                )
                out_parts[pid] = _manifold_to_world_part(pid, wg_mf, frame)
                updated.append(pid)

        return ParametricEnclosureState(
            net_width_m=float(net_width_m),
            window_shape=norm_shape,
            parts=out_parts,
            updated_part_ids=tuple(updated),
        )

    def update(
        self,
        *,
        net_width_m: float | None = None,
        window_shape: EnclosureWindowShape | None = None,
        step_label: str = "update",
    ) -> ParametricEnclosureState:
        """Continuously update one or both parameters, preserving unspecified parameters."""
        new_w = self._current_width_m if net_width_m is None else float(net_width_m)
        new_shape: Literal["rect", "circle"] = (
            self._current_window_shape
            if window_shape is None
            else _normalize_window_shape(window_shape)
        )
        state = self.generate(new_w, new_shape)
        self._current_width_m = new_w
        self._current_window_shape = new_shape
        self._history.append(
            {
                "step": step_label,
                "net_width_m": round(new_w, 6),
                "window_shape": new_shape,
                "window_center_u_m": round(0.5 * new_w, 6),
            }
        )
        return state

    def apply_to_branch(
        self,
        branches: BranchStore,
        branch_id: str,
        state: ParametricEnclosureState,
    ) -> None:
        """Write generated enclosure parts onto ``branch_id`` (never mutates ``'main'``)."""
        for pid in state.updated_part_ids:
            branches.set_part(branch_id, state.parts[pid])

    def apply(
        self,
        branches: BranchStore,
        branch_id: str,
        *,
        target_net_width_m: float | None = None,
        window_shape: EnclosureWindowShape | None = None,
        step_label: str = "apply",
    ) -> dict[str, Any]:
        """Apply ``(target_net_width_m, window_shape)`` continuously onto ``branch_id``."""
        state = self.update(
            net_width_m=target_net_width_m,
            window_shape=window_shape,
            step_label=step_label,
        )
        self.apply_to_branch(branches, branch_id, state)
        verification = self.verify_branch_state(
            branches,
            branch_id,
            expected_width_m=state.net_width_m,
            expected_shape=state.window_shape,
        )
        verification["updated_part_ids"] = list(state.updated_part_ids)
        return verification

    def verify_branch_state(
        self,
        branches: BranchStore,
        branch_id: str,
        *,
        expected_width_m: float,
        expected_shape: EnclosureWindowShape,
    ) -> dict[str, Any]:
        """Re-derive ``RoomFrame`` & wall openings on ``branch_id`` and verify all constraints."""
        norm_shape = _normalize_window_shape(expected_shape)
        s = self.spec
        base_frame = self.baseline_frame

        floor = branches.get_part(branch_id, s.floor_id)
        left_w = branches.get_part(branch_id, s.left_wall_id)
        right_w = branches.get_part(branch_id, s.right_wall_id)
        back_w = branches.get_part(branch_id, s.back_wall_id)

        new_frame = build_room_frame(floor, [left_w, right_w, back_w], base_frame.up_axis)

        lw_local = base_frame.world_to_local(left_w.vertices)
        rw_local = base_frame.world_to_local(right_w.vertices)
        bw_local = base_frame.world_to_local(back_w.vertices)
        lw_u_max = float(lw_local[:, 0].max())
        rw_u_min = float(rw_local[:, 0].min())
        lw_thick = float(lw_local[:, 0].max() - lw_local[:, 0].min())
        rw_thick = float(rw_local[:, 0].max() - rw_local[:, 0].min())
        bw_thick = float(bw_local[:, 1].max() - bw_local[:, 1].min())
        bw_outer_span = float(bw_local[:, 0].max() - bw_local[:, 0].min())
        wall_thick_med = float(np.median([lw_thick, rw_thick, bw_thick]))
        wall_thick_err = max(
            abs(lw_thick - s.left_wall_thickness_m),
            abs(rw_thick - s.right_wall_thickness_m),
            abs(bw_thick - s.back_wall_thickness_m),
        )

        fl_local = base_frame.world_to_local(floor.vertices)
        fl_width = float(fl_local[:, 0].max() - fl_local[:, 0].min())
        fl_depth = float(fl_local[:, 1].max() - fl_local[:, 1].min())
        fl_thick = float(fl_local[:, 2].max() - fl_local[:, 2].min())
        fl_area = fl_width * fl_depth

        op_geom = _analyze_back_wall_opening_2d(back_w, new_frame)
        back_ops = detect_wall_openings(back_w, "back", new_frame)
        left_ops = detect_wall_openings(left_w, "left", new_frame)
        door_ops = [o for o in left_ops if o.touches_floor]

        expected_uc = 0.5 * expected_width_m
        left_margin = op_geom["u_min_m"]
        right_margin = new_frame.net_width_m - op_geom["u_max_m"]
        centering_err = abs(op_geom["center_u_m"] - expected_uc)
        margin_diff = abs(left_margin - right_margin)
        h_center_err = abs(op_geom["center_h_m"] - s.window_center_h_m)
        area_rel_err_pct = abs(op_geom["area_m2"] - s.window_area_m2) / s.window_area_m2 * 100.0

        ideal_radius_m = math.sqrt(s.window_area_m2 / math.pi)
        ideal_diameter_m = 2.0 * ideal_radius_m
        polygon_radius = _equal_area_polygon_radius(s.window_area_m2, self.circular_segments)
        if norm_shape == "rect":
            glass_span_u = s.window_width_m - 2.0 * s.window_glass_radial_inset_m
            glass_span_h = glass_span_u
            shape_ok = (
                abs(op_geom["width_m"] - s.window_width_m) <= LEN_TOL
                and abs(op_geom["height_m"] - s.window_height_m) <= LEN_TOL
                and area_rel_err_pct < 0.05
            )
        else:
            angles = np.linspace(0.0, math.tau, self.circular_segments, endpoint=False)
            span_u = polygon_radius * float(np.ptp(np.cos(angles)))
            span_h = polygon_radius * float(np.ptp(np.sin(angles)))
            glass_span_u, glass_span_h = span_u, span_h
            shape_ok = (
                abs(op_geom["width_m"] - span_u) <= LEN_TOL
                and abs(op_geom["height_m"] - span_h) <= LEN_TOL
                and op_geom["circularity"] >= 0.995
                and op_geom["max_radial_dev_m"] <= LEN_TOL
                and abs(op_geom["area_m2"] - s.window_area_m2) < AREA_EPS
            )

        wf_center_err = 0.0
        wf_span_err = 0.0
        wf_watertight = True
        if s.window_frame_ids:
            wf = branches.get_part(branch_id, s.window_frame_ids[0])
            wf_uvh = new_frame.world_to_local(wf.vertices)
            wf_uc = 0.5 * float(wf_uvh[:, 0].min() + wf_uvh[:, 0].max())
            wf_hc = 0.5 * float(wf_uvh[:, 2].min() + wf_uvh[:, 2].max())
            wf_w = float(wf_uvh[:, 0].max() - wf_uvh[:, 0].min())
            wf_h = float(wf_uvh[:, 2].max() - wf_uvh[:, 2].min())
            wf_center_err = math.hypot(wf_uc - expected_uc, wf_hc - s.window_center_h_m)
            wf_span_err = max(abs(wf_w - op_geom["width_m"]), abs(wf_h - op_geom["height_m"]))
            wf_watertight = bool(wf.to_trimesh().is_watertight)

        wg_center_err = 0.0
        wg_watertight = True
        wg_radius_err = 0.0
        wg_area: float | None = None
        wg_area_ok = True
        if s.window_glass_ids:
            wg = branches.get_part(branch_id, s.window_glass_ids[0])
            wg_uvh = new_frame.world_to_local(wg.vertices)
            wg_uc = 0.5 * float(wg_uvh[:, 0].min() + wg_uvh[:, 0].max())
            wg_hc = 0.5 * float(wg_uvh[:, 2].min() + wg_uvh[:, 2].max())
            wg_w = float(wg_uvh[:, 0].max() - wg_uvh[:, 0].min())
            wg_h = float(wg_uvh[:, 2].max() - wg_uvh[:, 2].min())
            wg_center_err = math.hypot(wg_uc - expected_uc, wg_hc - s.window_center_h_m)
            wg_radius_err = max(abs(wg_w - glass_span_u), abs(wg_h - glass_span_h))
            wg_watertight = bool(wg.to_trimesh().is_watertight)
            wg_area = float(
                project_mesh_footprint(
                    wg.vertices, wg.faces, new_frame.origin, new_frame.u_axis, new_frame.up_axis
                ).area
            )
            if norm_shape == "circle":
                wg_area_ok = abs(wg_area - s.window_area_m2) < AREA_EPS

        pic_wall_gap = 0.0
        pic_u_max_err = 0.0
        if s.picture_part_ids:
            gaps: list[float] = []
            u_maxes: list[float] = []
            for pid in s.picture_part_ids:
                pp = branches.get_part(branch_id, pid)
                gaps.append(
                    mesh_surface_distance(pp.vertices, pp.faces, right_w.vertices, right_w.faces)
                )
                u_maxes.append(float(new_frame.world_to_local(pp.vertices)[:, 0].max()))
            pic_wall_gap = float(min(gaps))
            pic_u_max_err = abs(max(u_maxes) - expected_width_m)

        max_static_disp = 0.0
        for pid in s.static_part_ids:
            orig_p = branches.get_part("main", pid)
            cur_p = branches.get_part(branch_id, pid)
            disp = float(np.max(np.linalg.norm(cur_p.vertices - orig_p.vertices, axis=1)))
            max_static_disp = max(max_static_disp, disp)

        chair_u_m: float | None = None
        chair_v_m: float | None = None
        chair_door_dist_m: float | None = None
        if s.chair_id is not None:
            ch = branches.get_part(branch_id, s.chair_id)
            ch_fp = project_mesh_footprint(
                ch.vertices, ch.faces, new_frame.origin, new_frame.u_axis, new_frame.v_axis
            )
            chair_u_m, chair_v_m = footprint_center_uv(ch_fp)
            if door_ops:
                chair_door_dist_m = door_distance_m(ch, door_ops[0], new_frame)

        all_watertight = all(
            bool(branches.get_part(branch_id, pid).to_trimesh().is_watertight)
            for pid in s.room_part_ids
        )

        all_checks_pass = (
            abs(new_frame.net_width_m - expected_width_m) <= LEN_TOL
            and abs(new_frame.net_depth_m - s.net_depth_m) <= LEN_TOL
            and abs(new_frame.wall_height_m - s.wall_height_m) <= LEN_TOL
            and abs(lw_u_max) <= LEN_TOL
            and abs(rw_u_min - expected_width_m) <= LEN_TOL
            and wall_thick_err <= LEN_TOL
            and abs(fl_width - expected_width_m) <= LEN_TOL
            and abs(fl_depth - s.net_depth_m) <= LEN_TOL
            and abs(fl_thick - s.floor_thickness_m) <= LEN_TOL
            and len(back_ops) == 1
            and centering_err <= LEN_TOL
            and margin_diff <= LEN_TOL
            and h_center_err <= LEN_TOL
            and shape_ok
            and wf_center_err <= LEN_TOL
            and wf_span_err <= LEN_TOL
            and wf_watertight
            and wg_center_err <= LEN_TOL
            and wg_radius_err <= LEN_TOL
            and wg_watertight
            and wg_area_ok
            and pic_wall_gap <= LEN_TOL
            and pic_u_max_err <= LEN_TOL
            and max_static_disp <= 1e-6
            and all_watertight
        )

        return {
            "branch_id": branch_id,
            "target_net_width_m": round(expected_width_m, 6),
            "window_shape": norm_shape,
            "net_width_m": round(new_frame.net_width_m, 6),
            "net_depth_m": round(new_frame.net_depth_m, 6),
            "wall_height_m": round(new_frame.wall_height_m, 6),
            "wall_thickness_m": round(wall_thick_med, 6),
            "left_wall_inner_u_m": round(lw_u_max, 6),
            "right_wall_inner_u_m": round(rw_u_min, 6),
            "back_wall_outer_span_m": round(bw_outer_span, 6),
            "floor_width_m": round(fl_width, 6),
            "floor_depth_m": round(fl_depth, 6),
            "floor_area_m2": round(fl_area, 6),
            "window_width_m": round(op_geom["width_m"], 6),
            "window_height_m": round(op_geom["height_m"], 6),
            "window_area_m2": round(op_geom["area_m2"], 6),
            "target_window_area_m2": round(s.window_area_m2, 6),
            "area_rel_err_pct": round(area_rel_err_pct, 4),
            "rel_tol_pct": round(REL_TOL * 100.0, 4),
            "ideal_circle_radius_m": round(ideal_radius_m, 6),
            "ideal_circle_diameter_m": round(ideal_diameter_m, 6),
            "window_polygon_radius_m": round(polygon_radius, 6) if norm_shape == "circle" else None,
            "window_glass_projected_area_m2": round(wg_area, 6) if wg_area is not None else None,
            "window_circularity": round(op_geom["circularity"], 6),
            "window_max_radial_dev_m": round(op_geom["max_radial_dev_m"], 6),
            "window_center_u_m": round(op_geom["center_u_m"], 6),
            "window_center_h_m": round(op_geom["center_h_m"], 6),
            "window_left_margin_m": round(left_margin, 6),
            "window_right_margin_m": round(right_margin, 6),
            "window_centering_err_m": round(centering_err, 6),
            "window_margin_diff_m": round(margin_diff, 6),
            "window_frame_center_err_m": round(wf_center_err, 6),
            "window_frame_span_err_m": round(wf_span_err, 6),
            "window_glass_center_err_m": round(wg_center_err, 6),
            "window_glass_span_err_m": round(wg_radius_err, 6),
            "picture_wall_gap_m": round(pic_wall_gap, 6),
            "picture_u_max_err_m": round(pic_u_max_err, 6),
            "max_static_part_disp_m": round(max_static_disp, 9),
            "chair_center_u_m": None if chair_u_m is None else round(chair_u_m, 6),
            "chair_center_v_m": None if chair_v_m is None else round(chair_v_m, 6),
            "chair_door_dist_m": None if chair_door_dist_m is None else round(chair_door_dist_m, 6),
            "all_watertight": all_watertight,
            "all_checks_pass": all_checks_pass,
        }

    def to_spec_dict(self) -> dict[str, Any]:
        """Serialize complete parametric enclosure specification."""
        s = self.spec
        return {
            "model_class": "aigeo.spatial_map.motion.ParametricEnclosureModel",
            "parameters": {
                "net_width_m": {
                    "type": "float",
                    "unit": "m",
                    "baseline": round(s.net_width_m, 6),
                    "current": round(self._current_width_m, 6),
                },
                "window_shape": {
                    "type": "enum['rect', 'circle']",
                    "baseline": "rect",
                    "current": self._current_window_shape,
                },
                "circular_segments": self.circular_segments,
                "circle_geometry": {
                    "target_area_m2": round(s.window_area_m2, 6),
                    "ideal_radius_m": round(math.sqrt(s.window_area_m2 / math.pi), 6),
                    "polygon_vertex_radius_m": round(
                        _equal_area_polygon_radius(s.window_area_m2, self.circular_segments), 6
                    ),
                },
            },
            "baseline_measurements": s.to_dict(),
        }
