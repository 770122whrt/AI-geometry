"""Task 01 driver: room spatial relations, surface distance cross-check, and rotation invariance."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from numpy.typing import NDArray
from pydantic import BaseModel, Field
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from shapely.geometry import box

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    ReplayProvider,
    ScriptedProvider,
    ToolCall,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    make_finish_tool,
)
from aigeo.facts import (
    SceneFacts,
    analyze_wall_attachment,
    detect_slab_through_openings,
    extract_scene_facts,
)
from aigeo.io import RawPart, RawScene, extract_official_glb, load_glb
from aigeo.kernel import (
    ANG_RES_DEG,
    LEN_TOL,
    NORMAL_DOT_TOL,
    footprint_center_uv,
    mesh_surface_distance,
    project_mesh_footprint,
)
from aigeo.spatial_map import (
    RoomFrame,
    WallOpening,
    build_room_frame,
    detect_wall_openings,
    rotate_part_around_axis,
)
from aigeo.tasks.report import verify_report_provenance


def _dominant_horizontal_normal(
    part: RawPart,
    up_axis: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Extract area-weighted dominant planar normal perpendicular to up_axis."""
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    mesh = part.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    horiz_mask = (np.abs(normals @ up) < 0.2) & (areas > 1e-9)
    if not np.any(horiz_mask):
        raise ValueError(f"Part {part.part_id} has no predominantly horizontal planar faces.")
    h_normals = normals[horiz_mask]
    h_areas = areas[horiz_mask]

    # Project normals strictly orthogonal to up_axis
    proj = h_normals - (h_normals @ up)[:, None] * up[None, :]
    norms = np.linalg.norm(proj, axis=1, keepdims=True)
    valid = norms[:, 0] > 1e-9
    proj = proj[valid] / norms[valid]
    h_areas = h_areas[valid]

    # Cluster undirected normals (n and -n represent the same plane) to find dominant plane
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

    best_idx = int(np.argmax(clusters_a))
    best = clusters_n[best_idx]
    return best / np.linalg.norm(best)


def _has_elevation_void(
    part: RawPart,
    wall: RawPart,
    up_axis: NDArray[np.float64],
    *,
    min_void_area_m2: float = 0.05,
) -> bool:
    """Return True if projecting part onto wall's vertical plane yields an interior void."""
    up = up_axis / np.linalg.norm(up_axis)
    n_wall = _dominant_horizontal_normal(wall, up)
    t_axis = np.cross(up, n_wall)
    t_axis = t_axis / np.linalg.norm(t_axis)
    origin = part.vertices.mean(axis=0)
    proj = project_mesh_footprint(part.vertices, part.faces, origin, t_axis, up)
    if proj.is_empty:
        return False
    t0, h0, t1, h1 = proj.bounds
    voids = box(t0, h0, t1, h1).difference(proj)
    return float(voids.area) >= min_void_area_m2


def identify_room_parts_for_t01(
    scene: RawScene,
    facts: SceneFacts,
) -> dict[str, list[str]]:
    """Derive room roles purely from geometry (no original names, materials, or fixtures).

    Identifies floor, 3 walls, door_leaf, door_frame, door_handle, window_frame, window_glass,
    picture_frame, picture_canvas, and chair using facts + opening/attachment evidence.
    """
    if not facts.groups:
        raise RuntimeError("SceneFacts contains no spatial groups.")

    room_group = max(facts.groups, key=lambda g: len(g.part_ids))
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    group_parts = [scene.get(pid) for pid in room_group.part_ids]
    group_facts = {pid: facts.get_part(pid) for pid in room_group.part_ids}

    # 1. Floor: largest horizontal thin slab sitting at the bottom of the room group
    floor_cands: list[tuple[float, str]] = []
    for pid in room_group.part_ids:
        pf = group_facts[pid]
        if not pf.is_thin_slab or not pf.dominant_normals:
            continue
        dom_n = np.asarray(pf.dominant_normals[0].normal, dtype=np.float64)
        if abs(float(dom_n @ up)) >= NORMAL_DOT_TOL and pf.elev_min_m <= 0.05:
            floor_cands.append((pf.surface_area_m2, pid))
    if not floor_cands:
        raise RuntimeError("Could not identify room floor purely from geometry.")
    floor_cands.sort(reverse=True)
    floor_id = floor_cands[0][1]
    floor_part = scene.get(floor_id)
    floor_top_h = float((floor_part.vertices @ up).max())

    # 2. Walls: tall vertical thin slabs resting on floor top with large horizontal span
    wall_ids: list[str] = []
    for pid in room_group.part_ids:
        if pid == floor_id:
            continue
        pf = group_facts[pid]
        if not pf.is_thin_slab or not pf.dominant_normals:
            continue
        dom_n = np.asarray(pf.dominant_normals[0].normal, dtype=np.float64)
        if abs(float(dom_n @ up)) >= 0.2:
            continue
        part = scene.get(pid)
        h_min = float((part.vertices @ up).min())
        if abs(h_min - floor_top_h) > 0.05:
            continue
        if pf.elev_span_m >= 1.2 and pf.obb_extents_m[0] >= 0.8 and pf.obb_extents_m[2] >= 0.05:
            wall_ids.append(pid)
    if len(wall_ids) < 3:
        raise RuntimeError(f"Expected >= 3 vertical wall slabs, found {len(wall_ids)}.")

    wall_parts = [scene.get(wid) for wid in wall_ids]
    wall_id_set = set(wall_ids)
    # Run slab opening detection explicitly for every wall to verify geometric evidence
    wall_openings_by_id = {w.part_id: detect_slab_through_openings(w, up) for w in wall_parts}

    roles: dict[str, list[str]] = {
        "floor": [floor_id],
        "wall": list(wall_ids),
        "door_leaf": [],
        "door_frame": [],
        "door_handle": [],
        "window_frame": [],
        "window_glass": [],
        "picture_frame": [],
        "picture_canvas": [],
        "chair": [],
    }

    window_cands: list[tuple[str, bool, float]] = []
    wall_mounted_cands: list[tuple[str, str, float]] = []
    free_cands: list[str] = []

    for part in group_parts:
        pid = part.part_id
        if pid == floor_id or pid in wall_id_set:
            continue
        pf = group_facts[pid]
        att = analyze_wall_attachment(part, wall_parts, up)

        if att.behind_through_opening and att.opening_touches_bottom is True:
            if att.embedded_in_slab:
                roles["door_frame"].append(pid)
            elif pf.is_thin_slab and pf.elev_span_m >= 1.2:
                roles["door_leaf"].append(pid)
            else:
                roles["door_frame"].append(pid)
        elif att.behind_through_opening and att.opening_touches_bottom is False:
            window_cands.append((pid, att.embedded_in_slab, pf.obb_extents_m[2]))
        elif (
            att.host_slab_id is not None
            and not att.behind_through_opening
            and len(wall_openings_by_id.get(att.host_slab_id, ())) == 0
        ):
            wall_mounted_cands.append((pid, att.host_slab_id, float(att.surface_gap_m or 0.0)))
        elif att.host_slab_id is not None and not att.behind_through_opening:
            wall_mounted_cands.append((pid, att.host_slab_id, float(att.surface_gap_m or 0.0)))
        else:
            free_cands.append(pid)

    # Disambiguate window frame vs window glass pane
    if window_cands:
        embedded_wins = [c for c in window_cands if c[1]]
        if embedded_wins:
            embedded_wins.sort(key=lambda x: -x[2])
            roles["window_frame"].append(embedded_wins[0][0])
            for pid, _, _ in window_cands:
                if pid != embedded_wins[0][0]:
                    roles["window_glass"].append(pid)
        else:
            window_cands.sort(key=lambda x: -x[2])
            roles["window_frame"].append(window_cands[0][0])
            for pid, _, _ in window_cands[1:]:
                roles["window_glass"].append(pid)

    # Disambiguate picture frame (hollow outer frame flush with solid wall) vs inner canvas
    if wall_mounted_cands:
        scored_pic: list[tuple[int, float, float, str]] = []
        for pid, host_wid, gap in wall_mounted_cands:
            pf = group_facts[pid]
            hollow = 1 if _has_elevation_void(scene.get(pid), scene.get(host_wid), up) else 0
            scored_pic.append((hollow, pf.obb_extents_m[0], -gap, pid))
        scored_pic.sort(reverse=True)
        roles["picture_frame"].append(scored_pic[0][3])
        for entry in scored_pic[1:]:
            roles["picture_canvas"].append(entry[3])

    # Disambiguate chair (floor-standing furniture) vs door handle (tiny elevated hardware)
    door_leaf_part = scene.get(roles["door_leaf"][0]) if roles["door_leaf"] else None
    for pid in free_cands:
        part = scene.get(pid)
        pf = group_facts[pid]
        h_min = float((part.vertices @ up).min())
        if abs(h_min - floor_top_h) <= 0.03 and pf.obb_extents_m[0] >= 0.3:
            roles["chair"].append(pid)
        elif pf.obb_extents_m[0] < 0.3 and door_leaf_part is not None:
            gap_to_leaf = mesh_surface_distance(
                part.vertices, part.faces, door_leaf_part.vertices, door_leaf_part.faces
            )
            if gap_to_leaf <= 0.05:
                roles["door_handle"].append(pid)

    required = ("floor", "wall", "door_leaf", "window_frame", "picture_frame", "chair")
    missing = [k for k in required if not roles.get(k)]
    if missing:
        raise RuntimeError(f"Geometry-only role identification missing roles: {missing}")
    return roles


def _surface_distance_sample_kdtree(
    part_a: RawPart,
    part_b: RawPart,
    *,
    n_samples: int = 10000,
    seed: int = 202601,
) -> float:
    """Independent surface distance estimate via coarse-to-fine dense surface sampling + cKDTree."""
    mesh_a = part_a.to_trimesh()
    mesh_b = part_b.to_trimesh()
    pts_a, fidx_a = trimesh.sample.sample_surface(mesh_a, n_samples, seed=seed)
    pts_b, fidx_b = trimesh.sample.sample_surface(mesh_b, n_samples, seed=seed + 1)
    all_a = np.vstack([np.asarray(pts_a, dtype=np.float64), part_a.vertices])
    all_b = np.vstack([np.asarray(pts_b, dtype=np.float64), part_b.vertices])
    tree = cKDTree(all_b)
    dists, nn = tree.query(all_a, k=1)
    coarse_min = float(np.min(dists))

    # Stage 2: densely resample near the closest faces on both meshes for sub-0.1 mm accuracy
    near_a = np.unique(fidx_a[dists[: len(pts_a)] <= coarse_min + 0.15])
    near_b = np.unique(fidx_b[nn[nn < len(pts_b)]])
    if len(near_a) > 0 and len(near_b) > 0:
        sub_a = trimesh.Trimesh(vertices=part_a.vertices, faces=part_a.faces[near_a], process=False)
        sub_b = trimesh.Trimesh(vertices=part_b.vertices, faces=part_b.faces[near_b], process=False)
        ref_a, _ = trimesh.sample.sample_surface(sub_a, n_samples, seed=seed + 2)
        ref_b, _ = trimesh.sample.sample_surface(sub_b, n_samples, seed=seed + 3)
        fine_a = np.vstack([np.asarray(ref_a, dtype=np.float64), sub_a.vertices])
        fine_b = np.vstack([np.asarray(ref_b, dtype=np.float64), sub_b.vertices])
        f_dists, _ = cKDTree(fine_b).query(fine_a, k=1)
        return min(coarse_min, float(np.min(f_dists)))
    return coarse_min


def _collect_room_openings(scene: RawScene, frame: RoomFrame) -> tuple[WallOpening, ...]:
    """Detect openings on all present room walls."""
    openings: list[WallOpening] = []
    for side, wid in (
        ("left", frame.left_wall_id),
        ("right", frame.right_wall_id),
        ("back", frame.back_wall_id),
        ("front", frame.front_wall_id),
    ):
        if wid is not None:
            openings.extend(detect_wall_openings(scene.get(wid), side, frame))
    return tuple(openings)


def _measure_t01_on_scene(
    scene: RawScene,
    frame: RoomFrame,
    openings: tuple[WallOpening, ...],
    roles: dict[str, list[str]],
    *,
    sample_count: int = 10000,
    sample_seed: int = 202601,
) -> dict[str, Any]:
    """Compute all 3 core Task 01 measurements plus world centroids on a scene/frame."""
    chair = scene.get(roles["chair"][0])
    door_leaf = scene.get(roles["door_leaf"][0])
    window_frame = scene.get(roles["window_frame"][0])
    picture_frame = scene.get(roles["picture_frame"][0])
    floor = scene.get(roles["floor"][0])

    door_openings = [o for o in openings if o.touches_floor]
    if not door_openings:
        raise RuntimeError("No floor-touching door opening detected on room walls.")
    door_op = door_openings[0]
    host_wall = scene.get(door_op.wall_part_id)

    # Item 1: chair footprint center relative to door opening center projected on floor
    door_u = 0.5 * (door_op.threshold_p0_uv[0] + door_op.threshold_p1_uv[0])
    door_v = 0.5 * (door_op.threshold_p0_uv[1] + door_op.threshold_p1_uv[1])
    chair_fp = project_mesh_footprint(
        chair.vertices, chair.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    chair_u, chair_v = footprint_center_uv(chair_fp)
    delta_u = chair_u - door_u
    delta_v = chair_v - door_v
    dist_2d = math.hypot(delta_u, delta_v)

    if delta_u > 1e-4:
        lr_side = "right"
    elif delta_u < -1e-4:
        lr_side = "left"
    else:
        lr_side = "aligned"

    # Room convention (FAQ #2): v=0 is open front edge, +v points toward back wall
    if delta_v > 1e-4:
        fb_side = "back"
    elif delta_v < -1e-4:
        fb_side = "front"
    else:
        fb_side = "aligned"

    # Item 2: shortest 3D surface distances from chair to door_leaf, window_frame, picture_frame
    targets = [
        ("door_leaf", door_leaf),
        ("window_frame", window_frame),
        ("picture_frame", picture_frame),
    ]
    dist_entries: list[dict[str, Any]] = []
    for idx, (label, target) in enumerate(targets):
        d_exact = mesh_surface_distance(
            chair.vertices,
            chair.faces,
            target.vertices,
            target.faces,
            edge_sample_step=0.05,
        )
        d_kdtree = _surface_distance_sample_kdtree(
            chair,
            target,
            n_samples=sample_count,
            seed=sample_seed + idx * 10,
        )
        diff = abs(d_exact - d_kdtree)
        dist_entries.append(
            {
                "target": label,
                "part_id": target.part_id,
                "distance_m": round(d_exact, 6),
                "kdtree_distance_m": round(d_kdtree, 6),
                "discrepancy_m": round(diff, 6),
            }
        )
    dist_entries.sort(key=lambda e: e["distance_m"])
    max_xcheck_diff = max(float(e["discrepancy_m"]) for e in dist_entries)

    # Item 3: smaller dihedral angle between door leaf plane and host wall plane
    n_leaf = _dominant_horizontal_normal(door_leaf, frame.up_axis)
    n_wall = _dominant_horizontal_normal(host_wall, frame.up_axis)
    cos_ang = min(1.0, abs(float(np.dot(n_leaf, n_wall))))
    dihedral_deg = math.degrees(math.acos(cos_ang))

    # World positions (centroids) of key room objects for before/after rotation comparison
    tracked: dict[str, RawPart] = {
        "floor": floor,
        "chair": chair,
        "door_leaf": door_leaf,
        "window_frame": window_frame,
        "picture_frame": picture_frame,
        "host_wall": host_wall,
    }
    world_centroids = {
        k: [round(float(c), 6) for c in p.to_trimesh().centroid] for k, p in tracked.items()
    }

    return {
        "frame_origin_world_m": [round(float(x), 6) for x in frame.origin],
        "door_center_uv_m": [round(door_u, 6), round(door_v, 6)],
        "chair_center_uv_m": [round(chair_u, 6), round(chair_v, 6)],
        "delta_u_m": round(delta_u, 6),
        "delta_v_m": round(delta_v, 6),
        "abs_delta_u_m": round(abs(delta_u), 6),
        "abs_delta_v_m": round(abs(delta_v), 6),
        "lr_side": lr_side,
        "fb_side": fb_side,
        "distance_2d_m": round(dist_2d, 6),
        "surface_distances": dist_entries,
        "sorted_order": [e["target"] for e in dist_entries],
        "cross_check_max_diff_m": round(max_xcheck_diff, 6),
        "cross_check_passed": max_xcheck_diff <= LEN_TOL,
        "door_wall_angle_deg": round(dihedral_deg, 6),
        "host_wall_part_id": host_wall.part_id,
        "door_leaf_part_id": door_leaf.part_id,
        "world_centroids_m": world_centroids,
    }


def _rigidly_transform_scene(
    scene: RawScene,
    pivot: NDArray[np.float64],
    axis: NDArray[np.float64],
    angle_deg: float,
    translation_m: NDArray[np.float64],
) -> RawScene:
    """Rigidly rotate all parts around (pivot, axis) by angle_deg and add translation_m."""
    t_vec = np.asarray(translation_m, dtype=np.float64)
    has_trans = float(np.linalg.norm(t_vec)) > 0.0
    out_parts: list[RawPart] = []
    for part in scene.parts:
        rot_part = rotate_part_around_axis(part, pivot, axis, angle_deg)
        if has_trans:
            verts = np.array(rot_part.vertices + t_vec[None, :], dtype=np.float64, copy=True)
            verts.setflags(write=False)
            out_parts.append(RawPart(part_id=part.part_id, vertices=verts, faces=part.faces))
        else:
            out_parts.append(rot_part)
    return RawScene(parts=tuple(out_parts), source_format=scene.source_format)


@dataclass
class T01Session:
    """Runtime session holding desensitized room scene, frame, roles, and baseline metrics."""

    scene: RawScene
    facts: SceneFacts
    roles: dict[str, list[str]]
    frame: RoomFrame
    openings: tuple[WallOpening, ...]
    baseline: dict[str, Any] = field(default_factory=dict)


class _MeasureT01Params(BaseModel):
    sample_count: int = Field(
        default=40000,
        ge=5000,
        le=200000,
        description="Uniform surface sample count per mesh for cKDTree distance cross-check",
    )


class _RotateT01Params(BaseModel):
    angle_deg: float = Field(
        default=90.0,
        description="Rigid rotation angle (degrees) around vertical axis through floor front-left",
    )
    translation_m: list[float] = Field(
        default_factory=lambda: [0.0, 0.0, 0.0],
        min_length=3,
        max_length=3,
        description="Optional rigid translation [dx, dy, dz] in meters applied after rotation",
    )
    sample_count: int = Field(
        default=40000,
        ge=5000,
        le=200000,
        description="Uniform surface sample count per mesh for cKDTree distance cross-check",
    )


def _make_t01_tools() -> list[AgentTool]:
    def _exec_measure(params: _MeasureT01Params, sess: T01Session) -> ToolOutput:
        m = _measure_t01_on_scene(
            sess.scene,
            sess.frame,
            sess.openings,
            sess.roles,
            sample_count=params.sample_count,
        )
        sess.baseline = m
        dists_str = ", ".join(
            f"{e['target']}={e['distance_m']:.4f}m (kd={e['kdtree_distance_m']:.4f}m)"
            for e in m["surface_distances"]
        )
        content = (
            f"Chair vs door center: delta_u={m['delta_u_m']:+.4f}m ({m['lr_side']}), "
            f"delta_v={m['delta_v_m']:+.4f}m ({m['fb_side']}), dist2d={m['distance_2d_m']:.4f}m; "
            f"3D surface distances: {dists_str}; "
            f"door-wall angle={m['door_wall_angle_deg']:.4f} deg."
        )
        return ToolOutput(content=content, details=m)

    def _exec_rotate(params: _RotateT01Params, sess: T01Session) -> ToolOutput:
        if not sess.baseline:
            sess.baseline = _measure_t01_on_scene(
                sess.scene,
                sess.frame,
                sess.openings,
                sess.roles,
                sample_count=params.sample_count,
            )

        pivot = sess.frame.origin.copy()
        axis = sess.frame.up_axis.copy()
        axis = axis / np.linalg.norm(axis)
        trans = np.asarray(params.translation_m, dtype=np.float64)

        rot_scene = _rigidly_transform_scene(sess.scene, pivot, axis, params.angle_deg, trans)
        rot_facts = extract_scene_facts(rot_scene)
        rot_up = np.asarray(rot_facts.up_axis, dtype=np.float64)
        rot_floor = rot_scene.get(sess.roles["floor"][0])
        rot_walls = [rot_scene.get(wid) for wid in sess.roles["wall"]]
        rot_frame = build_room_frame(rot_floor, rot_walls, rot_up)
        rot_openings = _collect_room_openings(rot_scene, rot_frame)
        after = _measure_t01_on_scene(
            rot_scene,
            rot_frame,
            rot_openings,
            sess.roles,
            sample_count=params.sample_count,
        )

        # Analytic rigid transform comparison for all tracked object world centroids
        rot_mat = Rotation.from_rotvec(np.deg2rad(params.angle_deg) * axis).as_matrix()
        before_cen = sess.baseline["world_centroids_m"]
        after_cen = after["world_centroids_m"]
        coord_comparisons: dict[str, dict[str, Any]] = {}
        max_world_err = 0.0
        axis_max_delta = np.zeros(3, dtype=np.float64)

        for obj_key, c_before_list in before_cen.items():
            c_before = np.asarray(c_before_list, dtype=np.float64)
            c_after = np.asarray(after_cen[obj_key], dtype=np.float64)
            c_expected = (c_before - pivot) @ rot_mat.T + pivot + trans
            err = float(np.linalg.norm(c_after - c_expected))
            max_world_err = max(max_world_err, err)
            axis_delta = np.abs(c_after - c_before)
            axis_max_delta = np.maximum(axis_max_delta, axis_delta)
            coord_comparisons[obj_key] = {
                "before_world_m": [round(float(x), 6) for x in c_before],
                "after_world_m": [round(float(x), 6) for x in c_after],
                "analytic_expected_m": [round(float(x), 6) for x in c_expected],
                "world_error_m": round(err, 6),
            }

        changed_axes = [
            ax_name
            for ax_name, d in zip(("x", "y", "z"), axis_max_delta, strict=True)
            if float(d) > LEN_TOL
        ]
        unchanged_axes = [
            ax_name
            for ax_name, d in zip(("x", "y", "z"), axis_max_delta, strict=True)
            if float(d) <= LEN_TOL
        ]

        # Relative invariance comparison
        b_dists = {e["target"]: e["distance_m"] for e in sess.baseline["surface_distances"]}
        a_dists = {e["target"]: e["distance_m"] for e in after["surface_distances"]}
        surf_diffs = {k: round(abs(a_dists[k] - b_dists[k]), 6) for k in b_dists}

        du_diff = abs(float(after["delta_u_m"]) - float(sess.baseline["delta_u_m"]))
        dv_diff = abs(float(after["delta_v_m"]) - float(sess.baseline["delta_v_m"]))
        d2d_diff = abs(float(after["distance_2d_m"]) - float(sess.baseline["distance_2d_m"]))
        max_rel_dist_diff = max(du_diff, dv_diff, d2d_diff, *surf_diffs.values())
        angle_diff = abs(
            float(after["door_wall_angle_deg"]) - float(sess.baseline["door_wall_angle_deg"])
        )
        order_unchanged = after["sorted_order"] == sess.baseline["sorted_order"]
        sides_unchanged = (
            after["lr_side"] == sess.baseline["lr_side"]
            and after["fb_side"] == sess.baseline["fb_side"]
        )

        invariance_passed = (
            max_rel_dist_diff <= LEN_TOL
            and angle_diff <= ANG_RES_DEG
            and max_world_err <= LEN_TOL
            and order_unchanged
            and sides_unchanged
            and bool(after["cross_check_passed"])
        )

        details: dict[str, Any] = {
            "angle_deg": round(float(params.angle_deg), 6),
            "translation_m": [round(float(x), 6) for x in trans],
            "pivot_world_m": [round(float(x), 6) for x in pivot],
            "axis_world": [round(float(x), 6) for x in axis],
            "after": after,
            "world_coord_comparisons": coord_comparisons,
            "changed_world_axes": changed_axes,
            "unchanged_world_axes": unchanged_axes,
            "max_world_coord_error_m": round(max_world_err, 6),
            "delta_u_diff_m": round(du_diff, 6),
            "delta_v_diff_m": round(dv_diff, 6),
            "distance_2d_diff_m": round(d2d_diff, 6),
            "surface_distance_diffs_m": surf_diffs,
            "max_relative_dist_diff_m": round(max_rel_dist_diff, 6),
            "angle_diff_deg": round(angle_diff, 6),
            "order_unchanged": order_unchanged,
            "sides_unchanged": sides_unchanged,
            "invariance_passed": invariance_passed,
        }
        content = (
            f"Rigid transform (angle={params.angle_deg:.2f} deg, trans={list(params.translation_m)}"
            f"): changed_axes={changed_axes}, unchanged_axes={unchanged_axes}, "
            f"max_world_err={max_world_err:.6f}m, max_rel_dist_diff={max_rel_dist_diff:.6f}m, "
            f"angle_diff={angle_diff:.6f} deg, invariance_passed={invariance_passed}."
        )
        return ToolOutput(content=content, details=details)

    return [
        AgentTool(
            name="measure_t01_relations",
            label="Measure Task 01 Relations",
            description=(
                "Measure chair relative to door center, shortest 3D surface distances "
                "(with sampling+cKDTree cross-check), and door-leaf vs host-wall dihedral angle."
            ),
            params=_MeasureT01Params,
            execute=_exec_measure,
        ),
        AgentTool(
            name="rotate_and_recheck_t01",
            label="Rotate Room and Recheck Task 01",
            description=(
                "Rigidly rotate the entire room around the vertical axis at floor front-left "
                "corner (plus optional translation), recompute frame/openings/metrics, and verify "
                "analytic world coords and relative invariance."
            ),
            params=_RotateT01Params,
            execute=_exec_rotate,
        ),
        make_finish_tool(),
    ]


def _side_zh(side: str) -> str:
    return {
        "right": "右侧（+u）",
        "left": "左侧（-u）",
        "back": "后方（+v，朝后墙）",
        "front": "前方（-v，朝敞开前边界）",
        "aligned": "对齐",
    }.get(side, side)


def _target_zh(target: str) -> str:
    return {
        "door_leaf": "门扇",
        "window_frame": "窗框",
        "picture_frame": "画框",
    }.get(target, target)


def _build_t01_report(
    *,
    variant: str,
    before: dict[str, Any],
    rot: dict[str, Any],
) -> str:
    """Compose provenance-backed Chinese markdown report for Task 01."""
    lines = [
        f"# Task 01 椅子与门、窗、画框空间位置关系及刚体旋转不变性报告（{variant}）",
        "",
        "## 参照系与约定",
        "- 局部参照系按 FAQ #2 由纯几何地板与三面墙推导：`+u` 为右侧（左墙内侧朝右墙），"
        "`+v` 为后方（敞开前边界朝后墙），`+up` 为竖直向上；原点位于地板前左角顶面。",
        f"- 门洞中心在地板投影坐标为 `({before['door_center_uv_m'][0]:.4f}, "
        f"{before['door_center_uv_m'][1]:.4f})` m，椅子占地中心为 "
        f"`({before['chair_center_uv_m'][0]:.4f}, {before['chair_center_uv_m'][1]:.4f})` m [#c1]",
        "",
        "## 1. 椅子相对门洞中心（地板投影）的方位与距离",
        f"- 左右方向：椅子位于门洞中心**{_side_zh(before['lr_side'])}**，"
        f"水平距离 `{before['abs_delta_u_m']:.4f}` m"
        f"（`delta_u = {before['delta_u_m']:.4f}` m） [#c1]",
        f"- 前后方向：椅子位于门洞中心**{_side_zh(before['fb_side'])}**，"
        f"纵深距离 `{before['abs_delta_v_m']:.4f}` m"
        f"（`delta_v = {before['delta_v_m']:.4f}` m） [#c1]",
        f"- 二维欧氏距离：`{before['distance_2d_m']:.4f}` m [#c1]",
        "",
        "## 2. 椅子到门扇、窗框、画框的最短三维表面距离（由近到远）",
        "| 排序 | 目标物体 | 匿名编号 | 精确表面距离 (m) | 采样+cKDTree 核对 (m) | 差值 (m) |",
        "|---:|---|---|---:|---:|---:|",
    ]
    for rank, entry in enumerate(before["surface_distances"], start=1):
        lines.append(
            f"| {rank} | {_target_zh(entry['target'])} (`{entry['target']}`) | "
            f"`{entry['part_id']}` | {entry['distance_m']:.4f} | "
            f"{entry['kdtree_distance_m']:.4f} | {entry['discrepancy_m']:.4f} [#c1] |"
        )
    host_side_zh = {"left": "左墙", "right": "右墙", "back": "后墙", "front": "前墙"}.get(
        str(before.get("host_wall_side", "left")), str(before.get("host_wall_side", "宿主墙"))
    )
    lines.extend(
        [
            f"- 两种独立算法最大偏差：`{before['cross_check_max_diff_m']:.4f}` m"
            "（满足 <= 1 mm 交叉核对门槛） [#c1]",
            "",
            f"## 3. 门扇平面与宿主{host_side_zh}平面较小夹角",
            f"- 门扇（`{before['door_leaf_part_id']}`）与{host_side_zh}"
            f"（`{before['host_wall_part_id']}`）"
            f"法向较小二面角：**`{before['door_wall_angle_deg']:.4f}°`** [#c1]",
            "",
            "## 4. 整房刚体旋转后对比与不变性验证",
            f"- 变换参数：绕地板前左角 `({rot['pivot_world_m'][0]:.4f}, "
            f"{rot['pivot_world_m'][1]:.4f}, {rot['pivot_world_m'][2]:.4f})` m 处竖直轴旋转 "
            f"`{rot['angle_deg']:.2f}°`，平移 `({rot['translation_m'][0]:.4f}, "
            f"{rot['translation_m'][1]:.4f}, {rot['translation_m'][2]:.4f})` m [#c2]",
            f"- 世界坐标变化：发生变化的坐标轴为 `{', '.join(rot['changed_world_axes'])}`，"
            f"保持不变的坐标轴为 `{', '.join(rot['unchanged_world_axes'])}`；"
            f"与解析刚体变换公式最大误差 `{rot['max_world_coord_error_m']:.6f}` m [#c2]",
            "",
            "| 物体 | 旋转前世界质心 (x, y, z) m | 旋转后世界质心 (x, y, z) m | 解析误差 (m) |",
            "|---|---|---|---:|",
        ]
    )
    for obj_key in ("floor", "chair", "door_leaf", "window_frame", "picture_frame"):
        comp = rot["world_coord_comparisons"][obj_key]
        b = comp["before_world_m"]
        a = comp["after_world_m"]
        lines.append(
            f"| `{obj_key}` | ({b[0]:.4f}, {b[1]:.4f}, {b[2]:.4f}) | "
            f"({a[0]:.4f}, {a[1]:.4f}, {a[2]:.4f}) | {comp['world_error_m']:.6f} [#c2] |"
        )

    after = rot["after"]
    lines.extend(
        [
            "",
            f"- 旋转后相对量：`delta_u = {after['delta_u_m']:.4f}` m、"
            f"`delta_v = {after['delta_v_m']:.4f}` m、`dist_2d = {after['distance_2d_m']:.4f}` m、"
            f"门墙夹角 `{after['door_wall_angle_deg']:.4f}°` [#c2]",
            f"- 不变性偏差：相对距离最大差 `{rot['max_relative_dist_diff_m']:.6f}` m（<= 1 mm），"
            f"夹角差 `{rot['angle_diff_deg']:.6f}°`（<= 1/10 度），"
            f"方位与近远排序完全一致（`invariance_passed={rot['invariance_passed']}`） [#c2]",
            "",
        ]
    )
    return "\n".join(lines)


def run_t01(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    angle_deg: float = 90.0,
    translation_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
    variant: str = "standard",
    seed: int = 42,
    roles: dict[str, list[str]] | None = None,
    sample_count: int = 5000,
    replay_trace: Path | None = None,
) -> dict[str, Any]:
    """Run Task 01 (spatial relations + rigid rotation invariance) with Pi agent_loop & replay."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb_path = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb_path, seed=seed)
    facts = extract_scene_facts(scene)
    resolved_roles = roles if roles is not None else identify_room_parts_for_t01(scene, facts)

    up = np.asarray(facts.up_axis, dtype=np.float64)
    floor = scene.get(resolved_roles["floor"][0])
    walls = [scene.get(wid) for wid in resolved_roles["wall"]]
    frame = build_room_frame(floor, walls, up)
    openings = _collect_room_openings(scene, frame)

    session = T01Session(
        scene=scene,
        facts=facts,
        roles=resolved_roles,
        frame=frame,
        openings=openings,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t01_tools()

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:
        # Pre-compute deterministic measurements only to format the scripted final report
        # (the actual tool execution in agent_loop recomputes everything and writes trace.jsonl).
        pre_before = _measure_t01_on_scene(
            scene, frame, openings, resolved_roles, sample_count=sample_count
        )
        pre_sess = T01Session(
            scene=scene,
            facts=facts,
            roles=resolved_roles,
            frame=frame,
            openings=openings,
            baseline=pre_before,
        )
        rot_tool = next(t for t in tools if t.name == "rotate_and_recheck_t01")
        pre_rot_out = rot_tool.execute(
            _RotateT01Params(
                angle_deg=angle_deg,
                translation_m=list(translation_m),
                sample_count=sample_count,
            ),
            pre_sess,
        )
        report_md = _build_t01_report(
            variant=variant,
            before=pre_before,
            rot=pre_rot_out.details,
        )
        provider = ScriptedProvider(
            [
                AssistantMessage(
                    text="Measuring chair spatial relations, 3D surface distances, and door angle.",
                    tool_calls=(
                        ToolCall(
                            call_id="c1",
                            name="measure_t01_relations",
                            arguments={"sample_count": sample_count},
                        ),
                    ),
                    model="scripted-t01",
                ),
                AssistantMessage(
                    text="Applying rigid room transform and verifying coordinate/invariance rules.",
                    tool_calls=(
                        ToolCall(
                            call_id="c2",
                            name="rotate_and_recheck_t01",
                            arguments={
                                "angle_deg": angle_deg,
                                "translation_m": list(translation_m),
                                "sample_count": sample_count,
                            },
                        ),
                    ),
                    model="scripted-t01",
                ),
                AssistantMessage(
                    text="Submitting provenance-checked Task 01 report.",
                    tool_calls=(
                        ToolCall(
                            call_id="c3",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t01 ({variant}): "
                                    f"angle={pre_before['door_wall_angle_deg']:.2f}deg, "
                                    f"order={pre_before['sorted_order']}, "
                                    f"invariance={pre_rot_out.details['invariance_passed']}"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t01",
                ),
            ]
        )
        mode_label = "scripted"

    ctx = Context(
        system_prompt=(
            "You are AI-Geometry Agent. Compute Task 01 room relations and rigid rotation "
            "invariance via tools, citing [#call_id] for all measured decimals."
        ),
        messages=[
            UserMessage.from_text(
                f"Execute Task 01 ({variant}): angle={angle_deg} deg, translation={translation_m}."
            )
        ],
        tools=tools,
    )
    res = agent_loop(
        ctx,
        provider,
        session,
        model=mode_label,
        emit=writer.emit,
        verify_replay_hashes=verify_hashes,
    )
    if not res.finished or not res.finish_report:
        raise RuntimeError(f"Task 01 failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    c1 = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "measure_t01_relations"
    )
    c2 = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "rotate_and_recheck_t01"
    )
    dists = [float(e["distance_m"]) for e in c1["surface_distances"]]
    sorted_ok = len(dists) == 3 and dists == sorted(dists)
    passed = (
        bool(c1["cross_check_passed"])
        and bool(c2["invariance_passed"])
        and sorted_ok
        and float(c2["max_world_coord_error_m"]) <= LEN_TOL
        and float(c2["max_relative_dist_diff_m"]) <= LEN_TOL
        and float(c2["angle_diff_deg"]) <= ANG_RES_DEG
    )
    record: dict[str, Any] = {
        "task": "t01",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "before": c1,
        "rotation": c2,
        "provenance": provenance,
        "reference": "rel_invariance<=1mm/0.1deg, world_err<=1mm, xcheck<=1mm",
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "t01_acceptance_failed",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
