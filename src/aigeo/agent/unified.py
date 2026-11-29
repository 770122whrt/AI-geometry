"""Grand unified, domain-agnostic 3D geometry Agent toolset (21 low-level tools).

Strictly obeys the one-way DAG: imports ONLY from ``io``, ``kernel``, ``facts``,
``spatial_map``, and ``agent`` (NEVER imports ``tasks`` or ``eval``).
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Self

import manifold3d as m3
import numpy as np
import trimesh
from numpy.typing import NDArray
from pydantic import BaseModel, Field, model_validator
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

from aigeo.agent.kb_loader import make_read_kb_tool
from aigeo.agent.llm import LLMProvider
from aigeo.agent.tools import make_finish_tool
from aigeo.agent.types import AgentTool, ToolOutput
from aigeo.agent.vision import visual_check_claims
from aigeo.facts import (
    SceneFacts,
    analyze_slab_contact,
    analyze_wall_attachment,
    classify_contact_topology,
    compare_mesh_shapes,
    detect_slab_through_openings,
    extract_protruding_features,
    extract_recessed_features,
    solve_feature_registration,
    split_part_into_components,
)
from aigeo.facts.relations import measure_closed_region_relation
from aigeo.facts.slabs import split_orthogonal_slabs
from aigeo.io import GLTF_UP_AXIS, RawPart, RawScene
from aigeo.kernel import (
    AREA_EPS,
    LEN_TOL,
    NORMAL_DOT_TOL,
    aabb_distance_lower_bound,
    cut_and_cap_horizontal,
    export_parts_glb,
    find_section_height_for_area,
    footprint_aabb_uv,
    footprint_center_uv,
    horizontal_section_area,
    ideal_sphere_cut_metrics,
    ideal_sphere_metrics,
    ideal_sphere_section_height,
    mesh_surface_distance,
    mesh_volume_and_area,
    project_mesh_footprint,
    raise_box_top,
    validate_glb_batch_in_subprocess,
)
from aigeo.spatial_map import (
    BranchStore,
    ParametricEnclosureModel,
    RoomFrame,
    SceneEdge,
    SceneGraph,
    SceneNode,
    StoryLevel,
    WallOpening,
    build_room_frame,
    check_all_room_rules,
    detect_wall_openings,
    door_distance_m,
    export_room_params,
    infer_hinge_axis,
    linear_sweep_collision,
    load_spatial_map,
    place_part_at_uv,
    query_feasible_margins,
    render_room_v1_views,
    render_scene_view,
    render_topview_evidence_png,
    rotate_part_around_axis,
    rotational_sweep_collision,
    translate_part_uv,
    translate_part_world,
)
from aigeo.spatial_map import (
    build_scene_graph as build_spatial_scene_graph,
)

# ---------------------------------------------------------------------------
# Pure-Geometry Helpers
# ---------------------------------------------------------------------------

_WALL_SIDE_LABELS = frozenset({"left_wall", "right_wall", "back_wall", "front_wall"})


def _unit_vec(vec: Sequence[float] | NDArray[np.float64]) -> NDArray[np.float64]:
    arr = np.asarray(vec, dtype=np.float64)
    norm = float(np.linalg.norm(arr))
    if norm < 1e-12:
        raise ValueError("Zero-length direction vector.")
    return arr / norm


def _orthonormal_plane_basis(
    up: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Build deterministic right-handed frame (e1, e2, up) with e1 x e2 = up."""
    u = _unit_vec(up)
    ref = np.array([1.0, 0.0, 0.0]) if abs(float(u[0])) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(ref, u)
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    e2 = e2 / np.linalg.norm(e2)
    return e1, e2, u


def _mesh_component_count(part: RawPart) -> int:
    n_verts = int(part.vertices.shape[0])
    faces = part.faces
    if n_verts == 0 or len(faces) == 0:
        return 0
    rows = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    cols = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    graph = coo_matrix((np.ones(len(rows), dtype=np.int8), (rows, cols)), shape=(n_verts, n_verts))
    n_comp, _ = connected_components(graph, directed=False)
    return int(n_comp)


def _compute_obb_extents(part: RawPart) -> tuple[float, float, float]:
    verts = part.vertices
    if len(verts) == 0:
        return (0.0, 0.0, 0.0)
    if len(verts) > 150:
        stride = max(1, len(verts) // 100)
        to_origin, _ = trimesh.bounds.oriented_bounds(verts[::stride])
        rot = np.asarray(to_origin[:3, :3], dtype=np.float64)
        rot = rot / np.linalg.norm(rot, axis=1, keepdims=True)
        proj = verts @ rot.T
        ext = proj.max(axis=0) - proj.min(axis=0)
    else:
        _, ext = trimesh.bounds.oriented_bounds(part.to_trimesh())
        ext = np.asarray(ext, dtype=np.float64)
    s = np.sort(ext)[::-1]
    return (float(s[0]), float(s[1]), float(s[2]))


def _cluster_horizontal_faces(
    part: RawPart,
    up: NDArray[np.float64],
    direction: int,
    *,
    elev_tol_m: float = 1e-3,
) -> list[dict[str, Any]]:
    """Cluster horizontal faces aligned with +up (direction>0) or -up (direction<0)."""
    mesh = part.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    centers_h = np.asarray(mesh.triangles_center, dtype=np.float64) @ up
    dots = normals @ up
    if direction > 0:
        mask = (dots >= NORMAL_DOT_TOL) & (areas > AREA_EPS)
    else:
        mask = (dots <= -NORMAL_DOT_TOL) & (areas > AREA_EPS)
    idx = np.nonzero(mask)[0]
    if len(idx) == 0:
        return []

    order = idx[np.argsort(centers_h[idx])]
    clusters: list[dict[str, Any]] = []
    cur_h_sum = 0.0
    cur_a_sum = 0.0
    cur_count = 0
    cur_ref_h: float | None = None
    for fi in order:
        h = float(centers_h[fi])
        a = float(areas[fi])
        if cur_ref_h is None or abs(h - cur_ref_h) <= elev_tol_m:
            cur_h_sum += h * a
            cur_a_sum += a
            cur_count += 1
            cur_ref_h = cur_h_sum / cur_a_sum
        else:
            clusters.append(
                {
                    "elev_m": round(cur_h_sum / cur_a_sum, 6),
                    "area_m2": round(cur_a_sum, 6),
                    "face_count": cur_count,
                }
            )
            cur_h_sum = h * a
            cur_a_sum = a
            cur_count = 1
            cur_ref_h = h
    if cur_count > 0:
        clusters.append(
            {
                "elev_m": round(cur_h_sum / cur_a_sum, 6),
                "area_m2": round(cur_a_sum, 6),
                "face_count": cur_count,
            }
        )
    return clusters


def _check_analytic_sphere(
    part: RawPart,
    up: NDArray[np.float64],
    *,
    obb_extents: tuple[float, float, float] | None = None,
    watertight: bool | None = None,
    comp_count: int | None = None,
) -> dict[str, Any]:
    """Check whether part is nearly spherical and compare against ideal sphere formulas."""
    ext = _compute_obb_extents(part) if obb_extents is None else obb_extents
    mesh = part.to_trimesh()
    wt = bool(mesh.is_watertight) if watertight is None else watertight
    n_comp = _mesh_component_count(part) if comp_count is None else comp_count
    proj = part.vertices @ up
    h_min = float(proj.min())
    h_max = float(proj.max())
    radius = 0.5 * (h_max - h_min)

    if not wt or n_comp != 1 or radius <= 1e-4 or ext[0] <= 1e-6:
        return {"is_nearly_spherical": False}

    aspect = ext[2] / ext[0]
    if aspect < 0.95:
        return {"is_nearly_spherical": False}

    bbox_center = 0.5 * (part.vertices.min(axis=0) + part.vertices.max(axis=0))
    radii = np.linalg.norm(part.vertices - bbox_center[None, :], axis=1)
    max_rad_dev = float(np.max(np.abs(radii - radius)))
    rel_rad_dev = max_rad_dev / radius
    if rel_rad_dev > 0.03:
        return {"is_nearly_spherical": False}

    ideal = ideal_sphere_metrics(radius)
    actual_vol = abs(float(mesh.volume))
    actual_area = float(mesh.area)
    vol_rel_err = abs(actual_vol - ideal["volume_m3"]) / max(ideal["volume_m3"], 1e-12)
    area_rel_err = abs(actual_area - ideal["surface_area_m2"]) / max(
        ideal["surface_area_m2"], 1e-12
    )
    return {
        "is_nearly_spherical": True,
        "radius_m": round(radius, 6),
        "max_radial_dev_m": round(max_rad_dev, 6),
        "analytic_volume_m3": round(ideal["volume_m3"], 6),
        "analytic_surface_area_m2": round(ideal["surface_area_m2"], 6),
        "volume_rel_err": round(vol_rel_err, 6),
        "area_rel_err": round(area_rel_err, 6),
    }


def _max_edge_length_diff(orig: RawPart, moved: RawPart) -> float:
    """Compute maximum triangle edge-length change between original and transformed meshes."""
    if orig.faces.shape != moved.faces.shape or len(orig.faces) == 0:
        return 0.0
    f = orig.faces
    va, vb = orig.vertices, moved.vertices
    max_d = 0.0
    for i, j in ((0, 1), (1, 2), (2, 0)):
        la = np.linalg.norm(va[f[:, j]] - va[f[:, i]], axis=1)
        lb = np.linalg.norm(vb[f[:, j]] - vb[f[:, i]], axis=1)
        d = float(np.max(np.abs(lb - la)))
        if d > max_d:
            max_d = d
    return max_d


def _slice_mesh_polygons(
    part: RawPart,
    up: NDArray[np.float64],
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    h_world_m: float,
) -> tuple[list[Polygon], list[Polygon], Any]:
    """Slice a mesh at dot(p, up) == h_world_m, returning (outers, interior_holes, net_solid)."""
    mesh = part.to_trimesh()
    origin = h_world_m * up
    lines = trimesh.intersections.mesh_plane(mesh, plane_normal=up, plane_origin=origin)
    if lines is None or len(lines) == 0:
        return [], [], Polygon()

    rel = lines - origin[None, None, :]
    pts2 = np.round(np.stack([rel @ e1, rel @ e2], axis=-1), 9)
    segs = [
        LineString([tuple(seg[0]), tuple(seg[1])])
        for seg in pts2
        if not np.allclose(seg[0], seg[1], atol=1e-9)
    ]
    if not segs:
        return [], [], Polygon()

    raw_polys = [
        p for p in polygonize(segs) if isinstance(p, Polygon) and p.is_valid and p.area > 1e-6
    ]
    if not raw_polys:
        return [], [], Polygon()

    # Classify nesting depth to separate outer contours from interior holes
    outers: list[Polygon] = []
    holes: list[Polygon] = []
    for i, p in enumerate(raw_polys):
        depth = 0
        for j, q in enumerate(raw_polys):
            if i != j and q.area > p.area and Polygon(q.exterior).contains(p.centroid):
                depth += 1
        if depth % 2 == 0:
            outers.append(p)
        else:
            holes.append(p)

    net_solid = unary_union(outers) if outers else Polygon()
    if holes and not net_solid.is_empty:
        net_solid = net_solid.difference(unary_union(holes))
    return outers, holes, net_solid


def _to_manifold(part: RawPart, shift: NDArray[np.float64]) -> m3.Manifold:
    v = np.ascontiguousarray(part.vertices - shift[None, :], dtype=np.float32)
    f = np.ascontiguousarray(part.faces, dtype=np.uint32)
    mf = m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=f))
    if mf.status() != m3.Error.NoError:
        mf_rev = m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=f[:, [0, 2, 1]]))
        if mf_rev.status() == m3.Error.NoError and mf_rev.volume() > 0.0:
            return mf_rev
        raise ValueError(f"Part {part.part_id!r} is not a valid manifold ({mf.status()}).")
    if mf.volume() < 0.0:
        mf_rev = m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=f[:, [0, 2, 1]]))
        if mf_rev.status() == m3.Error.NoError:
            return mf_rev
    return mf


def _is_vertical_wall_slab(
    part: RawPart,
    obb_extents: tuple[float, float, float],
    floor: RawPart,
    floor_top_h: float,
    floor_min_edge_m: float,
    up: NDArray[np.float64],
    dom_normal: NDArray[np.float64],
) -> bool:
    """Pure-geometry perimeter wall test (scale-independent, no semantic assumptions)."""
    if abs(float(np.dot(dom_normal, up))) > 0.15:
        return False
    proj = part.vertices @ up
    h_min, h_max = float(proj.min()), float(proj.max())
    height = h_max - h_min
    if abs(h_min - floor_top_h) > 0.08 or height < 1.8:
        return False
    horiz_t = np.cross(up, dom_normal)
    t_norm = float(np.linalg.norm(horiz_t))
    if t_norm < 1e-6:
        return False
    horiz_t = horiz_t / t_norm
    horiz_span = float((part.vertices @ horiz_t).max() - (part.vertices @ horiz_t).min())
    thickness = obb_extents[2]
    if thickness > 0.60 or horiz_span < max(0.80, 0.70 * floor_min_edge_m):
        return False
    gap = mesh_surface_distance(
        part.vertices, part.faces, floor.vertices, floor.faces, edge_sample_step=0.2
    )
    return gap <= 0.15


def _infer_enclosure_pure_geometry(
    branch_parts: dict[str, RawPart],
    facts: SceneFacts,
    up: NDArray[np.float64],
) -> tuple[str, RoomFrame, tuple[WallOpening, ...], list[dict[str, Any]], dict[str, list[str]]]:
    """Infer architectural enclosure frame, openings, and component roles purely from geometry."""
    room_group = next((g for g in facts.groups if len(g.part_ids) >= 4), facts.groups[0])
    room_gid = room_group.group_id
    room_pfs = [pf for pf in facts.parts_in_group(room_gid) if pf.part_id in branch_parts]
    room_parts = {pf.part_id: branch_parts[pf.part_id] for pf in room_pfs}

    floor_pf = None
    best_floor_area = -1.0
    for pf in room_pfs:
        if not pf.is_thin_slab or not pf.dominant_normals:
            continue
        n0 = np.asarray(pf.dominant_normals[0].normal, dtype=np.float64)
        if abs(float(np.dot(n0, up))) >= 0.98 and pf.dominant_normals[0].area_m2 > best_floor_area:
            best_floor_area = pf.dominant_normals[0].area_m2
            floor_pf = pf
    if floor_pf is None:
        raise ValueError("Could not infer horizontal floor slab from scene geometry.")

    floor_part = room_parts[floor_pf.part_id]
    floor_top_h = float((floor_part.vertices @ up).max())
    floor_min_edge_m = min(floor_pf.obb_extents_m[0], floor_pf.obb_extents_m[1])

    wall_ids: list[str] = []
    for pf in room_pfs:
        if pf.part_id == floor_pf.part_id or not pf.is_thin_slab or not pf.dominant_normals:
            continue
        n0 = np.asarray(pf.dominant_normals[0].normal, dtype=np.float64)
        if _is_vertical_wall_slab(
            room_parts[pf.part_id],
            pf.obb_extents_m,
            floor_part,
            floor_top_h,
            floor_min_edge_m,
            up,
            n0,
        ):
            wall_ids.append(pf.part_id)
    if not wall_ids:
        raise ValueError("Could not infer perimeter vertical wall slabs from scene geometry.")

    wall_parts = [room_parts[wid] for wid in wall_ids]
    frame = build_room_frame(floor_part, wall_parts, up)
    floor_fp = project_mesh_footprint(
        floor_part.vertices, floor_part.faces, frame.origin, frame.u_axis, frame.v_axis
    )

    wall_side_by_id: dict[str, str] = {}
    for side, wid in (
        ("left", frame.left_wall_id),
        ("right", frame.right_wall_id),
        ("back", frame.back_wall_id),
        ("front", frame.front_wall_id),
    ):
        if wid is not None:
            wall_side_by_id[wid] = side

    all_openings: list[WallOpening] = []
    for wid, side in wall_side_by_id.items():
        all_openings.extend(detect_wall_openings(room_parts[wid], side, frame))

    door_openings = [o for o in all_openings if o.touches_floor]
    ref_door_h = door_openings[0].height_m if door_openings else 2.1
    ref_door_w = door_openings[0].width_m if door_openings else 1.0

    idents: list[dict[str, Any]] = [
        {
            "target_id": floor_part.part_id,
            "source_part_id": floor_part.part_id,
            "is_subregion": False,
            "role": "floor",
            "assembly": "floor",
            "host_wall_side": None,
            "evidence": f"Largest horizontal supporting slab (area={best_floor_area:.2f} m^2).",
            "missing_info": None,
        }
    ]
    for wid in wall_ids:
        side = wall_side_by_id.get(wid, "unknown")
        idents.append(
            {
                "target_id": wid,
                "source_part_id": wid,
                "is_subregion": False,
                "role": f"{side}_wall" if side != "unknown" else "wall",
                "assembly": "wall",
                "host_wall_side": side if side != "unknown" else None,
                "evidence": (
                    f"Vertical slab along {side} floor boundary "
                    f"(height={frame.wall_height_m:.2f} m)."
                ),
                "missing_info": None,
            }
        )

    structural = {floor_part.part_id, *wall_ids}
    candidates: list[tuple[RawPart, str, bool]] = []
    for pf in room_pfs:
        if pf.part_id in structural:
            continue
        comps = split_part_into_components(room_parts[pf.part_id])
        is_sub = len(comps) > 1
        for comp in comps:
            candidates.append((comp, pf.part_id, is_sub))

    def _matches_door_leaf(ext: tuple[float, float, float]) -> bool:
        return (
            0.70 * ref_door_h <= ext[0] <= 1.15 * ref_door_h
            and 0.55 * ref_door_w <= ext[1] <= 1.15 * ref_door_w
            and ext[2] <= 0.12
        )

    door_leaves: list[tuple[RawPart, str]] = []
    pending: list[tuple[RawPart, str, bool, tuple[float, float, float]]] = []

    for reg, src_id, is_sub in candidates:
        ext = _compute_obb_extents(reg)
        proj = reg.vertices @ up
        h_min, h_max = float(proj.min()) - floor_top_h, float(proj.max()) - floor_top_h
        att = analyze_wall_attachment(reg, wall_parts, up, attach_tol_m=0.08)

        if (
            att.host_slab_id is not None
            and att.behind_through_opening
            and att.opening_touches_bottom
        ):
            side = wall_side_by_id.get(att.host_slab_id)
            if _matches_door_leaf(ext) and not att.embedded_in_slab:
                door_leaves.append((reg, att.host_slab_id))
                role = "door_leaf"
            else:
                span_h = h_max - h_min
                horiz_uv = frame.world_to_local(reg.vertices)[:, :2]
                span_horiz = float(
                    max(
                        horiz_uv[:, 0].max() - horiz_uv[:, 0].min(),
                        horiz_uv[:, 1].max() - horiz_uv[:, 1].min(),
                    )
                )
                role = "door_frame_jamb" if span_h >= span_horiz else "door_frame_header"
            idents.append(
                {
                    "target_id": reg.part_id,
                    "source_part_id": src_id,
                    "is_subregion": is_sub,
                    "role": role,
                    "assembly": "door",
                    "host_wall_side": side,
                    "evidence": (
                        f"Adjacent to floor-level opening on {side} wall "
                        f"({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m)."
                    ),
                    "missing_info": None,
                }
            )
            continue

        if (
            att.host_slab_id is not None
            and att.behind_through_opening
            and not att.opening_touches_bottom
        ):
            side = wall_side_by_id.get(att.host_slab_id)
            role = "window_glass" if ext[2] <= 0.04 else "window_frame"
            idents.append(
                {
                    "target_id": reg.part_id,
                    "source_part_id": src_id,
                    "is_subregion": is_sub,
                    "role": role,
                    "assembly": "window",
                    "host_wall_side": side,
                    "evidence": (
                        f"Seated in elevated opening on {side} wall "
                        f"({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m)."
                    ),
                    "missing_info": None,
                }
            )
            continue

        if att.host_slab_id is not None and not att.behind_through_opening and h_min > 0.25:
            side = wall_side_by_id.get(att.host_slab_id)
            role = "picture_canvas" if ext[2] <= 0.035 else "picture_frame"
            idents.append(
                {
                    "target_id": reg.part_id,
                    "source_part_id": src_id,
                    "is_subregion": is_sub,
                    "role": role,
                    "assembly": "picture_frame",
                    "host_wall_side": side,
                    "evidence": (
                        f"Mounted on solid {side} wall without through-opening "
                        f"({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m)."
                    ),
                    "missing_info": None,
                }
            )
            continue

        pending.append((reg, src_id, is_sub, ext))

    door_wall_ids = {o.wall_part_id for o in door_openings}
    still_pending: list[tuple[RawPart, str, bool, tuple[float, float, float]]] = []
    for reg, src_id, is_sub, ext in pending:
        h_min = float((reg.vertices @ up).min()) - floor_top_h
        if _matches_door_leaf(ext) and h_min <= 0.08 and door_wall_ids:
            best_dw = min(
                door_wall_ids,
                key=lambda dw_id: mesh_surface_distance(
                    reg.vertices, reg.faces, room_parts[dw_id].vertices, room_parts[dw_id].faces
                ),
            )
            d_dw = mesh_surface_distance(
                reg.vertices, reg.faces, room_parts[best_dw].vertices, room_parts[best_dw].faces
            )
            if d_dw <= 0.30:
                door_leaves.append((reg, best_dw))
                side = wall_side_by_id.get(best_dw)
                idents.append(
                    {
                        "target_id": reg.part_id,
                        "source_part_id": src_id,
                        "is_subregion": is_sub,
                        "role": "door_leaf",
                        "assembly": "door",
                        "host_wall_side": side,
                        "evidence": f"Swinging panel near {side} wall doorway (gap={d_dw:.3f} m).",
                        "missing_info": None,
                    }
                )
                continue
        still_pending.append((reg, src_id, is_sub, ext))

    for reg, src_id, is_sub, ext in still_pending:
        h_min = float((reg.vertices @ up).min()) - floor_top_h
        matched_leaf_wall: str | None = None
        if ext[0] <= 0.25 and door_leaves:
            for leaf_p, leaf_wid in door_leaves:
                if (
                    mesh_surface_distance(reg.vertices, reg.faces, leaf_p.vertices, leaf_p.faces)
                    <= 0.04
                ):
                    matched_leaf_wall = leaf_wid
                    break
        if matched_leaf_wall is not None:
            side = wall_side_by_id.get(matched_leaf_wall)
            idents.append(
                {
                    "target_id": reg.part_id,
                    "source_part_id": src_id,
                    "is_subregion": is_sub,
                    "role": "door_handle",
                    "assembly": "door",
                    "host_wall_side": side,
                    "evidence": f"Compact hardware on door leaf at h={h_min:.2f} m.",
                    "missing_info": None,
                }
            )
            continue

        reg_fp = project_mesh_footprint(
            reg.vertices, reg.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        inside_room = not reg_fp.is_empty and floor_fp.contains(reg_fp.centroid)
        if abs(h_min) <= 0.03 and inside_room and 0.20 <= ext[0] <= 2.5 and ext[2] >= 0.15:
            idents.append(
                {
                    "target_id": reg.part_id,
                    "source_part_id": src_id,
                    "is_subregion": is_sub,
                    "role": "chair",
                    "assembly": "chair",
                    "host_wall_side": None,
                    "evidence": (
                        f"Free-standing 3D furniture resting on floor "
                        f"({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.2f} m)."
                    ),
                    "missing_info": None,
                }
            )
            continue

        idents.append(
            {
                "target_id": reg.part_id,
                "source_part_id": src_id,
                "is_subregion": is_sub,
                "role": "unknown",
                "assembly": "unknown",
                "host_wall_side": None,
                "evidence": f"Unclassified geometry ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m).",
                "missing_info": (
                    "Geometry does not match standard room enclosure or hardware criteria."
                ),
            }
        )

    roles_map: dict[str, list[str]] = {"floor": [floor_part.part_id], "wall": list(wall_ids)}
    for rec in idents:
        role = str(rec["role"])
        tid = str(rec["target_id"])
        if role in _WALL_SIDE_LABELS:
            if tid not in roles_map.setdefault(role, []):
                roles_map[role].append(tid)
            continue
        if role == "floor":
            continue
        if tid not in roles_map.setdefault(role, []):
            roles_map[role].append(tid)

    return room_gid, frame, tuple(all_openings), idents, roles_map


def _parse_scene_graph_dict(raw_sg: dict[str, Any]) -> SceneGraph:
    """Reconstruct a SceneGraph dataclass from a serialized spatial_map.json dict."""
    up = raw_sg.get("up_axis", [0.0, 1.0, 0.0])
    stories = tuple(
        StoryLevel(
            story_id=str(s["story_id"]),
            level_index=int(s["level_index"]),
            elevation_m=float(s["elevation_m"]),
            slab_part_ids=tuple(str(pid) for pid in s.get("slab_part_ids", [])),
        )
        for s in raw_sg.get("stories", [])
    )
    nodes = tuple(
        SceneNode(
            node_id=str(n["node_id"]),
            kind=n["kind"],
            parent_id=n.get("parent_id"),
            role=n.get("role"),
            geometry_ref=n.get("geometry_ref"),
            frame=n.get("frame"),
            metrics=dict(n.get("metrics", {})),
            evidence=n.get("evidence"),
            missing_info=n.get("missing_info"),
            call_id=n.get("call_id"),
        )
        for n in raw_sg.get("nodes", [])
    )
    edges = tuple(
        SceneEdge(
            source_id=str(e["source_id"]),
            target_id=str(e["target_id"]),
            relation=e["relation"],
            metrics=dict(e.get("metrics", {})),
        )
        for e in raw_sg.get("edges", [])
    )
    return SceneGraph(
        up_axis=(float(up[0]), float(up[1]), float(up[2])),
        stories=stories,
        nodes=nodes,
        edges=edges,
    )


# ---------------------------------------------------------------------------
# Unified Session State
# ---------------------------------------------------------------------------


@dataclass
class UnifiedGeoSession:
    """Unified mutable session shared across all 21 general-purpose geometry tools."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    out_dir: Path
    roles: dict[str, list[str]] = field(default_factory=dict)
    labels: dict[str, dict[str, Any]] = field(default_factory=dict)
    subregions: dict[str, RawPart] = field(default_factory=dict)
    frame: RoomFrame | None = None
    openings: tuple[WallOpening, ...] = ()
    scene_graph: SceneGraph | None = None
    parametric_models: dict[str, ParametricEnclosureModel] = field(default_factory=dict)
    vision_enabled: bool = True
    vision_model: str = "deepseek-flash"
    vision_provider: LLMProvider | None = None
    replay_vision_outputs: list[dict[str, Any]] = field(default_factory=list)
    visual_checks_log: list[dict[str, Any]] = field(default_factory=list)
    exported_files: list[dict[str, Any]] = field(default_factory=list)

    @property
    def up_axis_vec(self) -> NDArray[np.float64]:
        """Normalized global up axis vector inferred from scene facts."""
        return _unit_vec(self.facts.up_axis)

    def resolve_part(self, branch_id: str, part_id: str) -> RawPart:
        """Resolve a branch part_id or a split subregion id (e.g. 'p05#r0')."""
        if branch_id not in self.branches.branch_ids():
            raise KeyError(f"Unknown branch_id: {branch_id!r}")
        if part_id in self.subregions:
            return self.subregions[part_id]
        if "#" in part_id:
            base_id = part_id.split("#", 1)[0]
            base_part = self.branches.get_part(branch_id, base_id)
            for comp in split_part_into_components(base_part):
                self.subregions[comp.part_id] = comp
            if part_id in self.subregions:
                return self.subregions[part_id]
            raise KeyError(f"Unknown subregion part_id {part_id!r} on branch {branch_id!r}")
        return self.branches.get_part(branch_id, part_id)

    def role_parts(self, branch_id: str, role: str) -> list[RawPart]:
        """Return RawPart objects assigned to ``role`` on ``branch_id``."""
        return [self.resolve_part(branch_id, pid) for pid in self.roles.get(role, [])]

    def load_pretrained_spatial_map(self, path: Path | str) -> None:
        """Load spatial_map.json (e.g. from Task 09) and populate roles, frame, openings, graph."""
        frame, openings, roles, raw = load_spatial_map(path)
        self.frame = frame
        self.openings = openings
        self.roles = {k: list(v) for k, v in roles.items()}

        # Ensure generic 'wall' role includes all directional wall IDs from frame/roles
        wall_ids = list(self.roles.get("wall", []))
        for side_key in ("left_wall", "right_wall", "back_wall", "front_wall"):
            for wid in self.roles.get(side_key, []):
                if wid not in wall_ids:
                    wall_ids.append(wid)
        for wid in (
            frame.left_wall_id,
            frame.right_wall_id,
            frame.back_wall_id,
            frame.front_wall_id,
        ):
            if wid is not None and wid not in wall_ids:
                wall_ids.append(wid)
        if wall_ids:
            self.roles["wall"] = wall_ids

        for rec in raw.get("identifications", []):
            tid = str(rec.get("target_id", ""))
            if tid:
                self.labels[tid] = dict(rec)

        raw_sg = raw.get("scene_graph")
        if isinstance(raw_sg, dict):
            self.scene_graph = _parse_scene_graph_dict(raw_sg)


# ---------------------------------------------------------------------------
# Pydantic Tool Parameter Schemas (21 General Low-Level Tools)
# ---------------------------------------------------------------------------


class _ListPartsParams(BaseModel):
    branch_id: str = Field(default="main", description="Geometry branch identifier to inspect")
    group_id: str | None = Field(default=None, description="Optional spatial group filter")


class _InspectPartParams(BaseModel):
    part_id: str | None = Field(
        None, min_length=1, description="Part or subregion id (e.g. 'p01', 'p05#r0')"
    )
    part_ids: list[str] | None = Field(
        None, min_length=1, max_length=25, description="Inspect up to 25 parts in a batch"
    )
    branch_id: str = Field(default="main", description="Geometry branch identifier")

    @model_validator(mode="after")
    def _one_selection(self) -> Self:
        if (self.part_id is None) == (self.part_ids is None):
            raise ValueError("Supply either part_id or part_ids.")
        return self


class _SplitComponentsParams(BaseModel):
    part_id: str = Field(
        ..., min_length=1, description="Part id to split into connected components"
    )
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    mode: Literal["connected", "connected_or_planar_slabs"] = Field(
        default="connected",
        description="Optionally partition a fused orthogonal assembly into geometric slab regions",
    )


class _CompareShapesParams(BaseModel):
    part_a: str = Field(..., min_length=1, description="First part/subregion id")
    part_b: str = Field(..., min_length=1, description="Second part/subregion id")
    branch_id: str = Field(default="main", description="Geometry branch identifier")


class _MeasureRelationParams(BaseModel):
    part_a: str = Field(..., min_length=1, description="First part/subregion id")
    part_b: str = Field(..., min_length=1, description="Second part/subregion id")
    branch_id: str = Field(default="main", description="Geometry branch identifier")


class _InspectSlabFeaturesParams(BaseModel):
    part_id: str = Field(..., min_length=1, description="Part/subregion id to analyze")
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    mode: Literal["auto", "openings", "recessed_sockets", "protruding_pins"] = Field(
        default="auto",
        description="Feature extractor mode: auto, openings, recessed_sockets, or protruding_pins",
    )


class _QuerySlabContactParams(BaseModel):
    target_id: str = Field(..., min_length=1, description="Target part/subregion id")
    slab_id: str = Field(..., min_length=1, description="Reference slab part id")
    branch_id: str = Field(default="main", description="Geometry branch identifier")


class _SliceSectionParams(BaseModel):
    part_ids: list[str] = Field(..., min_length=1, description="One or more part ids to slice")
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    height_m: float | None = Field(
        default=None,
        description="Horizontal slice plane height (m) for Mode B cross-section inspection",
    )
    height_reference: Literal["world", "part_min"] = Field(
        default="world",
        description="Reference for height_m: 'world' elevation along up_axis or 'part_min'",
    )
    target_area_m2: float | None = Field(
        default=None,
        gt=0.0,
        description="Target horizontal cross-section area (m^2) for Mode A height solver",
    )
    prefer: Literal["upper", "lower"] = Field(
        default="upper",
        description=(
            "When solving target_area_m2 on a symmetric body, prefer keeping 'upper' or 'lower'"
        ),
    )


class _AnnotatePartParams(BaseModel):
    target_id: str = Field(..., min_length=1, description="Part or subregion id to annotate")
    label: str = Field(..., min_length=1, description="Semantic label or 'unknown'")
    assembly: str | None = Field(default=None, description="Optional assembly group name")
    host_wall_side: str | None = Field(
        default=None, description="Optional host boundary side (left/right/back/front)"
    )
    confidence: Literal["high", "medium", "low"] = Field(
        default="high", description="Qualitative confidence level"
    )
    evidence: str = Field(default="", description="Geometric evidence supporting this label")
    missing_info: str = Field(
        default="", description="Required when label='unknown': what evidence is missing"
    )


class _BuildSceneGraphParams(BaseModel):
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    auto_infer_room: bool = Field(
        default=False,
        description=(
            "If true and floor/walls are not yet annotated, infer enclosure purely from geometry"
        ),
    )


class _ForkBranchParams(BaseModel):
    from_branch: str = Field(default="main", description="Source branch to fork from")
    new_branch: str = Field(default="b1", min_length=1, description="New destination branch id")
    note: str = Field(default="", description="Optional descriptive note for the new branch")


class _TransformPartsParams(BaseModel):
    branch_id: str = Field(..., min_length=1, description="Target non-'main' branch to modify")
    part_ids: list[str] = Field(..., min_length=1, description="Part ids to rigidly transform")
    translation_world_m: tuple[float, float, float] | None = Field(
        default=None, description="Rigid world translation vector [dx, dy, dz] in meters"
    )
    translation_uv_m: tuple[float, float] | None = Field(
        default=None, description="Local frame translation [du, dv] in meters (requires frame)"
    )
    place_center_uv_m: tuple[float, float] | None = Field(
        default=None, description="Target local frame footprint center [u, v] in meters"
    )
    rotation_deg: float = Field(
        default=0.0, description="Right-hand rotation angle in degrees around (pivot, axis)"
    )
    pivot_world_m: tuple[float, float, float] | None = Field(
        default=None, description="3D rotation pivot in world meters (defaults to part centroid)"
    )
    axis_world: tuple[float, float, float] | None = Field(
        default=None, description="3D rotation axis vector (defaults to scene up_axis)"
    )
    keep_on_floor: bool = Field(
        default=True, description="When translating in (u, v), keep lowest point at floor h=0"
    )


class _EditGeometryParams(BaseModel):
    branch_id: str = Field(..., min_length=1, description="Target non-'main' branch to modify")
    op: Literal["raise_top_face", "cut_and_cap_horizontal", "boolean", "parametric_resize"] = Field(
        ..., description="Watertight geometry editing operation"
    )
    target_id: str | None = Field(default=None, description="Primary part id to edit")
    delta_m: float | None = Field(
        default=None, description="Vertical displacement (m) for raise_top_face"
    )
    cut_height_m: float | None = Field(
        default=None, description="Horizontal cut plane height (m) for cut_and_cap_horizontal"
    )
    keep: Literal["upper", "lower"] = Field(
        default="upper", description="Retained side for cut_and_cap_horizontal"
    )
    height_reference: Literal["part_min", "world"] = Field(
        default="part_min", description="Reference for cut_height_m: 'part_min' or 'world'"
    )
    tool_part_id: str | None = Field(default=None, description="Secondary tool part id for boolean")
    boolean_op: Literal["difference", "union", "intersection"] = Field(
        default="difference", description="Boolean CSG operator"
    )
    target_net_width_m: float | None = Field(
        default=None, gt=0.0, description="Target interior net width (m) for parametric_resize"
    )
    window_shape: Literal["rect", "circle", "square"] | None = Field(
        default=None, description="Target opening shape for parametric_resize"
    )


class _SolveRigidRegistrationParams(BaseModel):
    moving_part_id: str = Field(
        ..., min_length=1, description="Moving part with protruding features"
    )
    fixed_part_id: str = Field(..., min_length=1, description="Fixed host with recessed features")
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    dist_tol_m: float = Field(
        default=0.05, gt=0.0, description="Pairwise distance pruning tolerance (m)"
    )
    size_tol_m: float = Field(default=0.005, ge=0.0, description="Feature dimension tolerance (m)")
    verify_3d: bool = Field(
        default=True, description="Run exact 3D manifold boolean collision check"
    )


class _SweepCollisionParams(BaseModel):
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    moving_part_ids: list[str] = Field(..., min_length=1, description="Rigid moving part ids")
    obstacle_part_ids: list[str] = Field(..., min_length=1, description="Static obstacle part ids")
    mode: Literal["translate", "rotate"] = Field(
        default="translate", description="Sweep motion mode: 'translate' or 'rotate'"
    )
    direction: tuple[float, float, float] | None = Field(
        default=None, description="3D translation direction vector for mode='translate'"
    )
    distance_m: float | None = Field(
        default=None, ge=0.0, description="Translation travel distance (m) for mode='translate'"
    )
    num_steps: int = Field(default=40, ge=1, le=500, description="Uniform sweep sample count")
    critical_distances_m: list[float] | None = Field(
        default=None, description="Optional extra sample distances (m) along linear sweep"
    )
    apply_final_pose: bool = Field(
        default=False,
        description="If true on a non-'main' branch, apply final translate pose onto branch_id",
    )
    pivot_world_m: tuple[float, float, float] | None = Field(
        default=None, description="3D hinge/rotation pivot for mode='rotate'"
    )
    axis_world: tuple[float, float, float] | None = Field(
        default=None, description="3D rotation axis vector for mode='rotate'"
    )
    infer_hinge_slab_id: str | None = Field(
        default=None, description="Thin vertical slab id for automatic hinge axis inference"
    )
    infer_hinge_handle_id: str | None = Field(
        default=None, description="Hardware/handle id identifying the non-hinge edge"
    )
    infer_hinge_wall_id: str | None = Field(
        default=None, description="Host wall slab id for closed 0-deg reference & inward direction"
    )
    start_deg: float = Field(default=0.0, description="Start sweep angle (deg)")
    end_deg: float = Field(default=90.0, description="End sweep angle (deg)")
    step_deg: float = Field(default=0.5, gt=0.0, le=30.0, description="Angular scan step (deg)")


_RuleName = Literal["furniture_count", "footprint_in_floor", "door_clearance", "wall_penetration"]


class _EvaluateConstraintsParams(BaseModel):
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    rules: list[_RuleName] | None = Field(
        default=None, description="Optional subset of placement rules to evaluate"
    )
    min_furniture_count: int = Field(default=1, ge=0, description="Minimum object count required")
    min_door_clearance_m: float = Field(
        default=1.0,
        gt=0.0,
        le=20.0,
        description="Minimum planar clearance from doorway threshold (m)",
    )
    query_margins: bool = Field(
        default=False,
        description="If true, also solve cardinal translation margins and feasible repair shifts",
    )


class _RenderViewParams(BaseModel):
    branch_id: str = Field(default="main", description="Geometry branch identifier")
    view_type: Literal["iso", "top", "front", "side", "slice", "room_v1", "room_v2"] = Field(
        default="iso",
        description="View type: iso, top, front, side, slice (universal), or room_v1 / room_v2",
    )
    part_ids: list[str] | None = Field(
        default=None, description="Optional subset of part ids to render"
    )
    slice_height_m: float | None = Field(
        default=None, description="Optional horizontal slice height (m) for view_type='slice'"
    )
    highlight_ids: list[str] | None = Field(
        default=None, description="Optional part ids to highlight with crisp silhouette"
    )
    title: str = Field(default="", description="Optional title banner for the rendered PNG")
    door_clearance_m: float = Field(
        default=1.0, gt=0.0, le=20.0, description="Clearance arc radius (m) for view_type='room_v2'"
    )


class _VisualCheckParams(BaseModel):
    image_path: str = Field(..., min_length=1, description="Path to rendered PNG image")
    claims: list[str] = Field(
        ..., min_length=1, description="Qualitative spatial claims to verify visually"
    )


class _ExportVerifyGlbParams(BaseModel):
    branch_id: str = Field(..., min_length=1, description="Geometry branch to export")
    filename: str = Field(
        ..., min_length=1, description="Output GLB filename under session out_dir"
    )
    part_ids: list[str] | None = Field(
        default=None,
        description="Optional list of part ids to export (defaults to all branch parts)",
    )


# ---------------------------------------------------------------------------
# Tool Implementations
# ---------------------------------------------------------------------------


def _require_mutable_branch(session: UnifiedGeoSession, branch_id: str) -> None:
    if branch_id == "main":
        raise ValueError("Cannot mutate 'main' branch directly; call fork_branch first.")
    if branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {branch_id!r}")


def _unique_view_path(views_dir: Path, stem: str, suffix: str = ".png") -> Path:
    views_dir.mkdir(parents=True, exist_ok=True)
    cand = views_dir / f"{stem}{suffix}"
    idx = 2
    while cand.exists():
        cand = views_dir / f"{stem}_{idx}{suffix}"
        idx += 1
    return cand


def _execute_list_parts(params: _ListPartsParams, session: UnifiedGeoSession) -> ToolOutput:
    if params.branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {params.branch_id!r}")

    part_to_group: dict[str, str] = {}
    for g in session.facts.groups:
        for pid in g.part_ids:
            part_to_group[pid] = g.group_id

    if params.group_id is not None:
        valid_groups = {g.group_id for g in session.facts.groups}
        if params.group_id not in valid_groups:
            raise ValueError(
                f"Unknown group_id {params.group_id!r}. Available: {sorted(valid_groups)}"
            )

    up = session.up_axis_vec
    fact_by_id = {pf.part_id: pf for pf in session.facts.parts}

    # Precompute group baseline elevations along up_axis from main scene
    group_base_elev: dict[str, float] = {}
    for g in session.facts.groups:
        g_min = min(
            float((session.branches.get_part("main", pid).vertices @ up).min())
            for pid in g.part_ids
        )
        group_base_elev[g.group_id] = g_min

    rows: list[dict[str, Any]] = []
    for part in session.branches.parts_of(params.branch_id):
        gid = part_to_group.get(part.part_id, "g0")
        if params.group_id is not None and gid != params.group_id:
            continue

        main_part = (
            session.branches.get_part("main", part.part_id) if part.part_id in fact_by_id else None
        )
        if main_part is not None and part is main_part:
            pf = fact_by_id[part.part_id]
            rows.append(
                {
                    "part_id": pf.part_id,
                    "group_id": pf.group_id,
                    "obb_extents_m": [round(x, 4) for x in pf.obb_extents_m],
                    "elev_min_m": round(pf.elev_min_m, 4),
                    "elev_max_m": round(pf.elev_max_m, 4),
                    "surface_area_m2": round(pf.surface_area_m2, 4),
                    "volume_m3": round(pf.volume_m3, 6),
                    "watertight": pf.watertight,
                    "component_count": pf.component_count,
                }
            )
        else:
            ext = _compute_obb_extents(part)
            metrics = mesh_volume_and_area(part.vertices, part.faces)
            proj = part.vertices @ up
            base = group_base_elev.get(gid, 0.0)
            rows.append(
                {
                    "part_id": part.part_id,
                    "group_id": gid,
                    "obb_extents_m": [round(x, 4) for x in ext],
                    "elev_min_m": round(float(proj.min()) - base, 4),
                    "elev_max_m": round(float(proj.max()) - base, 4),
                    "surface_area_m2": round(float(metrics["surface_area_m2"]), 4),
                    "volume_m3": round(float(metrics["volume_m3"]), 6),
                    "watertight": bool(metrics["watertight"]),
                    "component_count": _mesh_component_count(part),
                }
            )

    header = (
        f"branch={params.branch_id} up_axis={tuple(round(c, 4) for c in session.facts.up_axis)} "
        f"({len(rows)} parts)"
    )
    cols_hdr = (
        "part_id | grp | obb_extents_m (L1,L2,L3) | elev_m [min,max] "
        "| area_m2 | vol_m3 | wt | comps"
    )
    lines = [header, cols_hdr]
    for r in rows:
        e = r["obb_extents_m"]
        lines.append(
            f"{r['part_id']} | {r['group_id']} | ({e[0]:.3f},{e[1]:.3f},{e[2]:.3f}) | "
            f"[{r['elev_min_m']:.3f},{r['elev_max_m']:.3f}] | {r['surface_area_m2']:.3f} | "
            f"{r['volume_m3']:.4f} | {'Y' if r['watertight'] else 'N'} | {r['component_count']}"
        )

    return ToolOutput(
        content="\n".join(lines),
        details={
            "branch_id": params.branch_id,
            "group_id": params.group_id,
            "up_axis": [round(float(x), 6) for x in up],
            "groups": [
                {"group_id": g.group_id, "part_ids": list(g.part_ids)} for g in session.facts.groups
            ],
            "part_count": len(rows),
            "part_ids": [r["part_id"] for r in rows],
            "parts": rows,
        },
    )


def _execute_inspect_part(params: _InspectPartParams, session: UnifiedGeoSession) -> ToolOutput:
    distances: dict[tuple[str, str], float] = {}
    if params.part_ids is None:
        assert params.part_id is not None
        return _inspect_single_part(params.part_id, params.branch_id, session, distances)
    outputs = [
        _inspect_single_part(part_id, params.branch_id, session, distances)
        for part_id in params.part_ids
    ]
    return ToolOutput(
        content=f"Inspected {len(outputs)} parts ({params.branch_id})\n"
        + "\n".join(output.content for output in outputs),
        details={
            "branch_id": params.branch_id,
            "part_count": len(outputs),
            "parts": [output.details for output in outputs],
        },
    )


def _inspect_single_part(
    part_id: str,
    branch_id: str,
    session: UnifiedGeoSession,
    distances: dict[tuple[str, str], float],
) -> ToolOutput:
    part = session.resolve_part(branch_id, part_id)
    up = session.up_axis_vec
    mesh = part.to_trimesh()
    verts = part.vertices

    aabb_min = verts.min(axis=0)
    aabb_max = verts.max(axis=0)
    obb_ext = _compute_obb_extents(part)
    signed_vol = float(mesh.volume)
    abs_vol = abs(signed_vol)
    surf_area = float(mesh.area)
    wt = bool(mesh.is_watertight)
    n_comp = _mesh_component_count(part)
    cen = np.asarray(mesh.centroid, dtype=np.float64)
    proj = verts @ up
    h_min = float(proj.min())
    h_max = float(proj.max())

    up_clusters = _cluster_horizontal_faces(part, up, direction=+1)
    down_clusters = _cluster_horizontal_faces(part, up, direction=-1)
    sphere_check = _check_analytic_sphere(
        part, up, obb_extents=obb_ext, watertight=wt, comp_count=n_comp
    )

    local_fp_info: dict[str, Any] | None = None
    if session.frame is not None:
        fr = session.frame
        fp = project_mesh_footprint(verts, part.faces, fr.origin, fr.u_axis, fr.v_axis)
        if not fp.is_empty:
            u0, v0, u1, v1 = footprint_aabb_uv(fp)
            uc, vc = footprint_center_uv(fp)
            loc_h = (verts - fr.origin) @ fr.up_axis
            rel_ops: list[dict[str, Any]] = []
            for o in session.openings:
                if o.touches_floor:
                    oc_u = 0.5 * (o.threshold_p0_uv[0] + o.threshold_p1_uv[0])
                    oc_v = 0.5 * (o.threshold_p0_uv[1] + o.threshold_p1_uv[1])
                    du = uc - oc_u
                    dv = vc - oc_v
                    rel_ops.append(
                        {
                            "wall_side": o.wall_side,
                            "opening_center_uv_m": [round(oc_u, 6), round(oc_v, 6)],
                            "delta_u_m": round(du, 6),
                            "delta_v_m": round(dv, 6),
                            "abs_du_m": round(abs(du), 6),
                            "abs_dv_m": round(abs(dv), 6),
                            "lr": "right" if du >= 0.0 else "left",
                            "fb": "back" if dv >= 0.0 else "front",
                        }
                    )
            local_fp_info = {
                "aabb_uv_m": [round(u0, 6), round(v0, 6), round(u1, 6), round(v1, 6)],
                "center_uv_m": [round(uc, 6), round(vc, 6)],
                "size_uv_m": [round(u1 - u0, 6), round(v1 - v0, 6)],
                "footprint_area_m2": round(float(fp.area), 6),
                "local_h_min_m": round(float(loc_h.min()), 6),
                "local_h_max_m": round(float(loc_h.max()), 6),
                "relative_to_floor_openings": rel_ops,
            }

    # Find 5 nearest neighbors on branch_id using AABB lower-bound branch-and-bound
    base_parent = part_id.split("#", 1)[0]
    cand_neighbors: list[tuple[float, RawPart]] = []
    for other in session.branches.parts_of(branch_id):
        if other.part_id == part_id or ("#" in part_id and other.part_id == base_parent):
            continue
        lb = aabb_distance_lower_bound(verts, other.vertices)
        cand_neighbors.append((lb, other))
    cand_neighbors.sort(key=lambda item: item[0])

    top_neighbors: list[tuple[float, str]] = []
    for lb, other in cand_neighbors:
        if len(top_neighbors) >= 5 and lb >= top_neighbors[-1][0]:
            break
        pair = min(part_id, other.part_id), max(part_id, other.part_id)
        if pair not in distances:
            distances[pair] = float(
                mesh_surface_distance(
                    verts, part.faces, other.vertices, other.faces, edge_sample_step=0.1
                )
            )
        d = distances[pair]
        top_neighbors.append((d, other.part_id))
        top_neighbors.sort(key=lambda item: item[0])
        if len(top_neighbors) > 5:
            top_neighbors.pop()

    nearest_list = [
        {"part_id": pid, "surface_distance_m": round(d, 6), "touching": d <= 0.015}
        for d, pid in top_neighbors
    ]

    details: dict[str, Any] = {
        "branch_id": branch_id,
        "part_id": part_id,
        "vertex_count": int(len(verts)),
        "face_count": int(len(part.faces)),
        "component_count": n_comp,
        "watertight": wt,
        "centroid_world_m": [round(float(x), 6) for x in cen],
        "world_aabb_min_m": [round(float(x), 6) for x in aabb_min],
        "world_aabb_max_m": [round(float(x), 6) for x in aabb_max],
        "obb_extents_m": [round(x, 6) for x in obb_ext],
        "world_elev_min_m": round(h_min, 6),
        "world_elev_max_m": round(h_max, 6),
        "height_span_m": round(h_max - h_min, 6),
        "surface_area_m2": round(surf_area, 6),
        "signed_volume_m3": round(signed_vol, 6),
        "volume_m3": round(abs_vol, 6),
        "upward_face_clusters": up_clusters,
        "downward_face_clusters": down_clusters,
        "local_footprint": local_fp_info,
        "sphere_check": sphere_check,
        "nearest_neighbors": nearest_list,
    }

    lines = [
        f"Part {part_id} ({branch_id}): OBB={tuple(round(x, 4) for x in obb_ext)} m, "
        f"elev=[{h_min:.4f}, {h_max:.4f}] m (span={h_max - h_min:.4f} m), "
        f"area={surf_area:.4f} m^2, vol={abs_vol:.6f} m^3, wt={wt}, comps={n_comp}",
        f"  centroid={[round(float(x), 4) for x in cen]}, "
        f"up_faces={len(up_clusters)}, down_faces={len(down_clusters)}",
    ]
    if sphere_check["is_nearly_spherical"]:
        lines.append(
            f"  sphere_match: R={sphere_check['radius_m']:.6f} m, "
            f"ideal_vol={sphere_check['analytic_volume_m3']:.6f} m^3 "
            f"(err={sphere_check['volume_rel_err'] * 100:.3f}%), "
            f"ideal_area={sphere_check['analytic_surface_area_m2']:.6f} m^2 "
            f"(err={sphere_check['area_rel_err'] * 100:.3f}%)"
        )
    if local_fp_info is not None:
        lines.append(
            f"  local_uv: center={local_fp_info['center_uv_m']}, "
            f"aabb={local_fp_info['aabb_uv_m']}, "
            f"fp_area={local_fp_info['footprint_area_m2']:.4f} m^2"
        )
        for ro in local_fp_info.get("relative_to_floor_openings", []):
            lines.append(
                f"  rel_to_{ro['wall_side']}_door_center: "
                f"{ro['lr']}={ro['abs_du_m']:.4f} m (du={ro['delta_u_m']:+.4f}), "
                f"{ro['fb']}={ro['abs_dv_m']:.4f} m (dv={ro['delta_v_m']:+.4f})"
            )
    if nearest_list:
        nb_str = ", ".join(f"{n['part_id']}({n['surface_distance_m']:.4f}m)" for n in nearest_list)
        lines.append(f"  nearest: {nb_str}")

    return ToolOutput(content="\n".join(lines), details=details)


def _execute_split_components(
    params: _SplitComponentsParams, session: UnifiedGeoSession
) -> ToolOutput:
    part = session.resolve_part(params.branch_id, params.part_id)
    up = session.up_axis_vec
    comps = split_part_into_components(part)
    if len(comps) == 1 and params.mode == "connected_or_planar_slabs":
        comps = split_orthogonal_slabs(comps[0])
    sub_list: list[dict[str, Any]] = []
    for comp in comps:
        if len(comps) > 1:
            session.subregions[comp.part_id] = comp
        ext = _compute_obb_extents(comp)
        m = mesh_volume_and_area(comp.vertices, comp.faces)
        proj = comp.vertices @ up
        cen = comp.vertices.mean(axis=0)
        sub_list.append(
            {
                "part_id": comp.part_id,
                "obb_extents_m": [round(x, 4) for x in ext],
                "surface_area_m2": round(float(m["surface_area_m2"]), 4),
                "volume_m3": round(float(m["volume_m3"]), 6),
                "watertight": bool(m["watertight"]),
                "world_elev_min_m": round(float(proj.min()), 4),
                "world_elev_max_m": round(float(proj.max()), 4),
                "centroid_world_m": [round(float(x), 4) for x in cen],
            }
        )

    lines = [f"split_components({params.part_id}): {len(sub_list)} component(s)"]
    for s in sub_list:
        lines.append(
            f"  - {s['part_id']}: OBB={s['obb_extents_m']} m, "
            f"elev=[{s['world_elev_min_m']:.3f},{s['world_elev_max_m']:.3f}] m, "
            f"area={s['surface_area_m2']:.4f} m^2, vol={s['volume_m3']:.6f} m^3"
        )
    return ToolOutput(
        content="\n".join(lines),
        details={
            "branch_id": params.branch_id,
            "source_part_id": params.part_id,
            "component_count": len(sub_list),
            "subregions": sub_list,
        },
    )


def _execute_compare_shapes(params: _CompareShapesParams, session: UnifiedGeoSession) -> ToolOutput:
    pa = session.resolve_part(params.branch_id, params.part_a)
    pb = session.resolve_part(params.branch_id, params.part_b)
    cmp = compare_mesh_shapes(pa, pb)
    d = cmp.to_dict()
    d["branch_id"] = params.branch_id
    content = (
        f"compare_shapes({params.part_a}, {params.part_b}): relation={cmp.relation}, "
        f"scale_b/a={cmp.scale_ratio_b_over_a:.4f}, vol_ratio={cmp.volume_ratio_b_over_a:.4f}, "
        f"area_ratio={cmp.area_ratio_b_over_a:.4f}, "
        f"sym_err={cmp.aligned_surface_err_m}"
    )
    return ToolOutput(content=content, details=d)


def _dominant_planar_normal(part: RawPart) -> NDArray[np.float64] | None:
    """Return unit normal of the largest coplanar orientation cluster (up to sign)."""
    mesh = part.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    clusters: list[list[Any]] = []
    for n, a in zip(normals, areas, strict=True):
        if a <= AREA_EPS:
            continue
        norm = float(np.linalg.norm(n))
        if norm < 1e-12:
            continue
        u = n / norm
        matched = False
        for cl in clusters:
            dot = float(np.dot(u, cl[0]))
            if abs(dot) >= 0.98:
                sign = 1.0 if dot >= 0.0 else -1.0
                cl[1] = cl[1] + sign * a * u
                cl[2] += float(a)
                norm_sum = float(np.linalg.norm(cl[1]))
                if norm_sum > 1e-12:
                    cl[0] = cl[1] / norm_sum
                matched = True
                break
        if not matched:
            clusters.append([u.copy(), float(a) * u, float(a)])
    if not clusters:
        return None
    best = max(clusters, key=lambda c: c[2])
    return np.asarray(best[0], dtype=np.float64)


def _execute_measure_relation(
    params: _MeasureRelationParams, session: UnifiedGeoSession
) -> ToolOutput:
    pa = session.resolve_part(params.branch_id, params.part_a)
    pb = session.resolve_part(params.branch_id, params.part_b)
    up = session.up_axis_vec

    topo = classify_contact_topology(pa, pb)
    ma = mesh_volume_and_area(pa.vertices, pa.faces)
    mb = mesh_volume_and_area(pb.vertices, pb.faces)
    vol_a = float(ma["volume_m3"])
    vol_b = float(mb["volume_m3"])
    inter_vol = float(topo.solid_overlap_volume_m3)
    vol_a_out = max(0.0, vol_a - inter_vol)
    surface_distance = topo.surface_distance_m
    region_relation = None
    if (
        ma["watertight"]
        and mb["watertight"]
        and topo.volume_method in ("manifold3d", "aabb_disjoint")
    ):
        region_relation = measure_closed_region_relation(
            pa,
            pb,
            subject_volume_m3=vol_a,
            region_volume_m3=vol_b,
            intersection_volume_m3=inter_vol,
            surface_distance_m=surface_distance,
        )
        surface_distance = region_relation["surface_distance_m"]
        vol_a_out = region_relation["volume_out_m3"]

    pa_proj = pa.vertices @ up
    pb_proj = pb.vertices @ up
    ea_min, ea_max = float(pa_proj.min()), float(pa_proj.max())
    eb_min, eb_max = float(pb_proj.min()), float(pb_proj.max())

    if session.frame is not None:
        origin = session.frame.origin
        ax1, ax2 = session.frame.u_axis, session.frame.v_axis
    else:
        ax1, ax2, _ = _orthonormal_plane_basis(up)
        origin = pa.vertices.mean(axis=0)

    fp_a = project_mesh_footprint(pa.vertices, pa.faces, origin, ax1, ax2)
    fp_b = project_mesh_footprint(pb.vertices, pb.faces, origin, ax1, ax2)
    fp_overlap = (
        float(fp_a.intersection(fp_b).area) if (not fp_a.is_empty and not fp_b.is_empty) else 0.0
    )

    boundary_info: dict[str, Any] | None = None
    if session.frame is not None and not fp_a.is_empty:
        fr = session.frame
        u0, v0, u1, v1 = footprint_aabb_uv(fp_a)
        boundary_info = {
            "part_a_aabb_uv_m": [round(u0, 6), round(v0, 6), round(u1, 6), round(v1, 6)],
            "dist_to_left_u_m": round(u0, 6),
            "dist_to_right_u_m": round(fr.net_width_m - u1, 6),
            "dist_to_front_v_m": round(v0, 6),
            "dist_to_back_v_m": round(fr.net_depth_m - v1, 6),
        }
        door_ops = [o for o in session.openings if o.touches_floor]
        if door_ops:
            boundary_info["min_door_distance_m"] = round(
                min(door_distance_m(pa, o, fr) for o in door_ops), 6
            )

    na = _dominant_planar_normal(pa)
    nb = _dominant_planar_normal(pb)
    planar_angle_deg: float | None = None
    if na is not None and nb is not None:
        cos_ang = min(1.0, max(0.0, abs(float(np.dot(na, nb)))))
        planar_angle_deg = round(math.degrees(math.acos(cos_ang)), 4)

    cen_a = np.asarray(pa.to_trimesh().centroid, dtype=np.float64)
    cen_b = np.asarray(pb.to_trimesh().centroid, dtype=np.float64)
    centroid_dist = float(np.linalg.norm(cen_a - cen_b))

    details: dict[str, Any] = {
        "branch_id": params.branch_id,
        "part_a": params.part_a,
        "part_b": params.part_b,
        "topology": topo.contact_type,
        "surface_distance_m": round(surface_distance, 6),
        "centroid_distance_m": round(centroid_dist, 6),
        "centroid_a_world_m": [round(float(x), 6) for x in cen_a],
        "centroid_b_world_m": [round(float(x), 6) for x in cen_b],
        "planar_angle_deg": planar_angle_deg,
        "intersection_volume_m3": round(inter_vol, 9),
        "volume_method": topo.volume_method,
        "contact_area_m2": round(topo.contact_area_m2, 6),
        "coplanar_face_pair_count": topo.coplanar_face_pair_count,
        "volume_a_m3": round(vol_a, 6),
        "volume_b_m3": round(vol_b, 6),
        "volume_a_outside_b_m3": round(vol_a_out, 6),
        "footprint_a_area_m2": round(float(fp_a.area), 6),
        "footprint_b_area_m2": round(float(fp_b.area), 6),
        "footprint_overlap_area_m2": round(fp_overlap, 6),
        "elev_a_min_m": round(ea_min, 6),
        "elev_a_max_m": round(ea_max, 6),
        "elev_b_min_m": round(eb_min, 6),
        "elev_b_max_m": round(eb_max, 6),
        "a_resting_on_b": bool(surface_distance <= 0.015 and abs(ea_min - eb_max) <= 0.015),
        "b_resting_on_a": bool(surface_distance <= 0.015 and abs(eb_min - ea_max) <= 0.015),
        "room_boundary_distances": boundary_info,
        "region_relation_a_to_b": region_relation,
    }
    content = (
        f"measure_relation({params.part_a}, {params.part_b}): topology={topo.contact_type}, "
        f"surf_dist={surface_distance:.6f} m, cen_dist={centroid_dist:.6f} m, "
        f"planar_angle={planar_angle_deg} deg, "
        f"inter_vol={inter_vol:.9f} m^3, "
        f"contact_area={topo.contact_area_m2:.6f} m^2, vol_a_out_b={vol_a_out:.6f} m^3, "
        f"fp_overlap={fp_overlap:.4f} m^2"
    )
    if region_relation:
        content += (
            f"\n  A vs region B: {region_relation['relation']}, "
            f"signed inner clearance={region_relation['signed_boundary_clearance_m']} m, "
            f"mesh V_in={region_relation['volume_in_m3']:.6f} m^3, "
            f"V_out={region_relation['volume_out_m3']:.6f} m^3"
        )
        if sphere := region_relation["sphere_reference"]:
            content += (
                f"\n  Fitted sphere: R={sphere['radius_m']:.6f} m, "
                f"center-to-inward-plane={sphere['center_min_inward_plane_distance_m']:.6f} m, "
                f"signed inner clearance={sphere['signed_boundary_clearance_m']:.6f} m, "
                f"analytic V_in={sphere['volume_in_m3']} m^3, V_out={sphere['volume_out_m3']} m^3"
            )
    return ToolOutput(content=content, details=details)


def _execute_inspect_slab_features(
    params: _InspectSlabFeaturesParams, session: UnifiedGeoSession
) -> ToolOutput:
    part = session.resolve_part(params.branch_id, params.part_id)
    up = session.up_axis_vec

    openings_out: list[dict[str, Any]] = []
    recessed_out: dict[str, Any] | None = None
    protruding_out: dict[str, Any] | None = None

    if params.mode in ("auto", "openings"):
        ops = detect_slab_through_openings(part, up)
        for op in ops:
            rec = op.to_dict()
            rec["top_from_slab_bottom_m"] = round(op.sill_from_slab_bottom_m + op.height_m, 4)
            rec["center_th_m"] = [
                round(0.5 * (op.t_min_m + op.t_max_m), 4),
                round(0.5 * (op.h_min_m + op.h_max_m), 4),
            ]
            openings_out.append(rec)

    if params.mode in ("auto", "recessed_sockets"):
        rec_feat = extract_recessed_features(part, up)
        if rec_feat is not None:
            recessed_out = rec_feat.to_dict()

    if params.mode in ("auto", "protruding_pins"):
        prot_feat = extract_protruding_features(part, up)
        if prot_feat is not None:
            protruding_out = prot_feat.to_dict()

    details: dict[str, Any] = {
        "branch_id": params.branch_id,
        "part_id": params.part_id,
        "mode": params.mode,
        "openings": openings_out,
        "recessed_host": recessed_out,
        "protruding_part": protruding_out,
    }

    parts_summary: list[str] = []
    if openings_out:
        parts_summary.append(
            f"openings={len(openings_out)} ("
            + ", ".join(
                f"{o['width_m']:.2f}x{o['height_m']:.2f}m sill={o['sill_from_slab_bottom_m']:.2f}m"
                for o in openings_out
            )
            + ")"
        )
    if recessed_out is not None:
        sock_lines = [
            f"{s['label']}(mrr={s['mrr_dims_m'][0]:.3f}x{s['mrr_dims_m'][1]:.3f}m,"
            f"area={s['area_m2']:.4f}m^2,depth={s['depth_or_length_m']:.3f}m,"
            f"cen={s['centroid_uv_m']})"
            for s in recessed_out.get("sockets", [])
        ]
        parts_summary.append(
            f"recessed_sockets={recessed_out['socket_count']} "
            f"(top_h={recessed_out['top_h_m']:.4f}m, "
            f"top_area={recessed_out['top_surface_area_m2']:.4f}m^2; "
            + ", ".join(sock_lines)
            + ")"
        )
    if protruding_out is not None:
        pin_lines = [
            f"{p['label']}(mrr={p['mrr_dims_m'][0]:.3f}x{p['mrr_dims_m'][1]:.3f}m,"
            f"area={p['area_m2']:.4f}m^2,len={p['depth_or_length_m']:.3f}m,"
            f"cen={p['centroid_uv_m']})"
            for p in protruding_out.get("pins", [])
        ]
        parts_summary.append(
            f"protruding_pins={protruding_out['pin_count']} "
            f"(bearing_h={protruding_out['bearing_h_m']:.4f}m, "
            f"area={protruding_out['bearing_surface_area_m2']:.4f}m^2, "
            f"pivot={protruding_out['pivot_world_m']}; "
            + ", ".join(pin_lines)
            + ")"
        )
    if not parts_summary:
        parts_summary.append("no matching slab/socket/pin features detected")

    content = f"inspect_slab_features({params.part_id}, mode={params.mode}): " + "; ".join(
        parts_summary
    )
    return ToolOutput(content=content, details=details)


def _execute_query_slab_contact(
    params: _QuerySlabContactParams, session: UnifiedGeoSession
) -> ToolOutput:
    target = session.resolve_part(params.branch_id, params.target_id)
    slab = session.resolve_part(params.branch_id, params.slab_id)
    up = session.up_axis_vec

    fact = analyze_slab_contact(target, slab, up)
    d = fact.to_dict()
    d["branch_id"] = params.branch_id

    # Enrich with opening sill height if overlapping an opening
    sill_m: float | None = None
    if fact.overlaps_through_opening:
        ops = detect_slab_through_openings(slab, up)
        for op in ops:
            if (
                fact.opening_width_m is not None
                and abs(op.width_m - fact.opening_width_m) < 1e-3
                and fact.opening_height_m is not None
                and abs(op.height_m - fact.opening_height_m) < 1e-3
            ):
                sill_m = round(op.sill_from_slab_bottom_m, 4)
                break
    d["opening_sill_m"] = sill_m

    content = (
        f"query_slab_contact({params.target_id}, {params.slab_id}): "
        f"dist={fact.surface_gap_m:.4f} m, attached={fact.is_attached}, "
        f"embedded={fact.embedded_in_slab} (depth={fact.embed_depth_m:.4f} m), "
        f"overlaps_opening={fact.overlaps_through_opening}, "
        f"opening_sill={sill_m}, opening_wh=({fact.opening_width_m}, {fact.opening_height_m})"
    )
    return ToolOutput(content=content, details=d)


def _execute_slice_section(params: _SliceSectionParams, session: UnifiedGeoSession) -> ToolOutput:
    up = session.up_axis_vec
    e1, e2, _ = _orthonormal_plane_basis(up)

    if params.target_area_m2 is not None:
        if len(params.part_ids) != 1:
            raise ValueError("Mode A (target_area_m2) requires exactly one part_id.")
        part = session.resolve_part(params.branch_id, params.part_ids[0])
        proj = part.vertices @ up
        h_min, h_max = float(proj.min()), float(proj.max())
        span = h_max - h_min

        # Preferred half: keeping 'upper' body slices in lower half [0, span/2];
        # keeping 'lower' body slices in upper half [span/2, span].
        halves = (
            [(1e-5, 0.5 * span), (0.5 * span, span - 1e-5)]
            if params.prefer == "upper"
            else [(0.5 * span, span - 1e-5), (1e-5, 0.5 * span)]
        )
        h_from_bottom: float | None = None
        alt_h_from_bottom: float | None = None
        last_err: Exception | None = None
        for lo, hi in halves:
            try:
                root = find_section_height_for_area(
                    part.vertices,
                    part.faces,
                    up,
                    params.target_area_m2,
                    h_low_m=lo,
                    h_high_m=hi,
                )
                if h_from_bottom is None:
                    h_from_bottom = root
                else:
                    alt_h_from_bottom = root
            except ValueError as exc:
                last_err = exc

        if h_from_bottom is None:
            raise ValueError(
                f"Could not find horizontal section with area {params.target_area_m2} m^2 "
                f"on {part.part_id}: {last_err}"
            )

        h_world = h_min + h_from_bottom
        verified_area = horizontal_section_area(part.vertices, part.faces, up, h_from_bottom)
        sphere = _check_analytic_sphere(part, up)
        ideal_h: float | None = None
        if sphere["is_nearly_spherical"]:
            r_m = float(sphere["radius_m"])
            h_low_ideal = ideal_sphere_section_height(r_m, params.target_area_m2)
            ideal_h = h_low_ideal if params.prefer == "upper" else (2.0 * r_m - h_low_ideal)

        details: dict[str, Any] = {
            "mode": "solve_height_for_area",
            "branch_id": params.branch_id,
            "part_id": part.part_id,
            "target_area_m2": round(params.target_area_m2, 6),
            "prefer": params.prefer,
            "h_from_bottom_m": round(h_from_bottom, 6),
            "h_world_m": round(h_world, 6),
            "part_h_min_m": round(h_min, 6),
            "part_h_max_m": round(h_max, 6),
            "verified_area_m2": round(verified_area, 6),
            "alternate_h_from_bottom_m": (
                None if alt_h_from_bottom is None else round(alt_h_from_bottom, 6)
            ),
            "ideal_sphere_h_from_bottom_m": None if ideal_h is None else round(ideal_h, 6),
        }
        content = (
            f"slice_section({part.part_id}, target_area={params.target_area_m2:.4f} m^2, "
            f"prefer={params.prefer}): h_from_bottom={h_from_bottom:.6f} m, "
            f"h_world={h_world:.6f} m, verified_area={verified_area:.6f} m^2"
        )
        if ideal_h is not None:
            content += f", ideal_sphere_h={ideal_h:.6f} m"
        return ToolOutput(content=content, details=details)

    if params.height_m is None:
        raise ValueError("Provide either target_area_m2 (Mode A) or height_m (Mode B).")

    parts = [session.resolve_part(params.branch_id, pid) for pid in params.part_ids]
    if params.height_reference == "part_min":
        ref_min = float((parts[0].vertices @ up).min())
        h_world = ref_min + params.height_m
    else:
        h_world = params.height_m

    section_records: list[dict[str, Any]] = []
    sliced_data: list[tuple[list[Polygon], list[Polygon], Any]] = []
    for p in parts:
        outers, holes, net_solid = _slice_mesh_polygons(p, up, e1, e2, h_world)
        sliced_data.append((outers, holes, net_solid))
        bbox = list(net_solid.bounds) if not net_solid.is_empty else None
        section_records.append(
            {
                "part_id": p.part_id,
                "outer_polygon_count": len(outers),
                "hole_polygon_count": len(holes),
                "section_area_m2": round(float(net_solid.area), 6),
                "bbox_2d_m": None if bbox is None else [round(x, 6) for x in bbox],
                "outer_areas_m2": [round(float(poly.area), 6) for poly in outers],
                "hole_areas_m2": [round(float(poly.area), 6) for poly in holes],
            }
        )

    pair_check: dict[str, Any] | None = None
    if len(parts) == 2:
        outers_a, _holes_a, solid_a = sliced_data[0]
        outers_b, holes_b, solid_b = sliced_data[1]
        solid_overlap = (
            float(solid_a.intersection(solid_b).area)
            if (not solid_a.is_empty and not solid_b.is_empty)
            else 0.0
        )

        # Check containment of A's polygons inside B's interior holes (pin-in-socket) or B's outers
        target_regions = holes_b if holes_b else outers_b
        containment_mode = "inside_b_holes" if holes_b else "inside_b_outers"
        per_poly: list[dict[str, Any]] = []
        all_inside = bool(outers_a) and bool(target_regions)
        min_clr = float("inf")
        for idx, pa_poly in enumerate(outers_a):
            if not target_regions:
                all_inside = False
                break
            best_host = min(target_regions, key=lambda h: pa_poly.centroid.distance(h.centroid))
            outside = pa_poly.difference(best_host)
            inside = outside.is_empty or float(outside.area) <= AREA_EPS
            clr = (
                float(pa_poly.distance(best_host.boundary))
                if inside
                else -float(math.sqrt(max(0.0, float(outside.area))))
            )
            if not inside:
                all_inside = False
            if clr < min_clr:
                min_clr = clr
            per_poly.append(
                {
                    "poly_index": idx,
                    "contained": inside,
                    "outside_area_m2": round(float(outside.area), 6),
                    "edge_clearance_m": round(clr, 6),
                }
            )
        pair_check = {
            "part_a": parts[0].part_id,
            "part_b": parts[1].part_id,
            "containment_mode": containment_mode,
            "solid_overlap_area_m2": round(solid_overlap, 6),
            "all_contained": all_inside,
            "min_edge_clearance_m": (None if not math.isfinite(min_clr) else round(min_clr, 6)),
            "per_polygon": per_poly,
        }

    lines = [f"slice_section(h_world={h_world:.6f} m, ref={params.height_reference}):"]
    for sr in section_records:
        lines.append(
            f"  - {sr['part_id']}: area={sr['section_area_m2']:.6f} m^2, "
            f"outers={sr['outer_polygon_count']}, holes={sr['hole_polygon_count']}"
        )
    if pair_check is not None:
        lines.append(
            f"  pair({pair_check['part_a']} vs {pair_check['part_b']}, "
            f"{pair_check['containment_mode']}): "
            f"all_contained={pair_check['all_contained']}, "
            f"min_edge_clearance={pair_check['min_edge_clearance_m']} m, "
            f"solid_overlap={pair_check['solid_overlap_area_m2']:.6f} m^2"
        )

    return ToolOutput(
        content="\n".join(lines),
        details={
            "mode": "slice_at_height",
            "branch_id": params.branch_id,
            "h_world_m": round(h_world, 6),
            "height_reference": params.height_reference,
            "sections": section_records,
            "pair_check": pair_check,
        },
    )


def _execute_annotate_part(params: _AnnotatePartParams, session: UnifiedGeoSession) -> ToolOutput:
    label = params.label.strip().lower()
    if label == "unknown" and not params.missing_info.strip():
        raise ValueError(
            "When label='unknown', missing_info must describe what geometric evidence is missing."
        )

    rec = {
        "target_id": params.target_id,
        "source_part_id": params.target_id.split("#", 1)[0],
        "is_subregion": "#" in params.target_id,
        "role": label,
        "assembly": params.assembly or ("wall" if label in _WALL_SIDE_LABELS else label),
        "host_wall_side": params.host_wall_side,
        "confidence": params.confidence,
        "evidence": params.evidence,
        "missing_info": params.missing_info or None,
    }
    session.labels[params.target_id] = rec

    if params.target_id not in session.roles.setdefault(label, []):
        session.roles[label].append(params.target_id)
    if label in _WALL_SIDE_LABELS and params.target_id not in session.roles.setdefault("wall", []):
        session.roles["wall"].append(params.target_id)

    return ToolOutput(
        content=(
            f"Annotated {params.target_id} as '{label}' (assembly={rec['assembly']}, "
            f"confidence={params.confidence})."
        ),
        details=rec,
    )


def _execute_build_scene_graph(
    params: _BuildSceneGraphParams, session: UnifiedGeoSession
) -> ToolOutput:
    if params.branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {params.branch_id!r}")

    up = session.up_axis_vec
    branch_parts = {p.part_id: p for p in session.branches.parts_of(params.branch_id)}

    floor_ids = list(session.roles.get("floor", []))
    wall_ids = list(session.roles.get("wall", []))
    for side_key in ("left_wall", "right_wall", "back_wall", "front_wall"):
        for wid in session.roles.get(side_key, []):
            if wid not in wall_ids:
                wall_ids.append(wid)

    idents: list[dict[str, Any]] = []
    if floor_ids and wall_ids:
        floor_part = session.resolve_part(params.branch_id, floor_ids[0])
        wall_parts = [session.resolve_part(params.branch_id, wid) for wid in wall_ids]
        frame = build_room_frame(floor_part, wall_parts, up)
        ops: list[WallOpening] = []
        for side, wid in (
            ("left", frame.left_wall_id),
            ("right", frame.right_wall_id),
            ("back", frame.back_wall_id),
            ("front", frame.front_wall_id),
        ):
            if wid is not None:
                ops.extend(
                    detect_wall_openings(session.resolve_part(params.branch_id, wid), side, frame)
                )
        openings_t = tuple(ops)

        # Find room_group_id containing floor_part
        room_gid = session.facts.groups[0].group_id
        floor_source_id = floor_part.part_id.split("#", 1)[0]
        for g in session.facts.groups:
            if floor_source_id in g.part_ids:
                room_gid = g.group_id
                break

        seen_tids: set[str] = set()
        for tid, rec in session.labels.items():
            idents.append(dict(rec))
            seen_tids.add(tid)
        for role, pids in session.roles.items():
            for pid in pids:
                if pid not in seen_tids:
                    idents.append(
                        {
                            "target_id": pid,
                            "source_part_id": pid.split("#", 1)[0],
                            "is_subregion": "#" in pid,
                            "role": role,
                            "assembly": "wall" if role in _WALL_SIDE_LABELS else role,
                            "host_wall_side": None,
                            "evidence": "annotated_role",
                            "missing_info": None,
                        }
                    )
                    seen_tids.add(pid)
    elif params.auto_infer_room:
        room_gid, frame, openings_t, idents, inferred_roles = _infer_enclosure_pure_geometry(
            branch_parts, session.facts, up
        )
        for role, pids in inferred_roles.items():
            existing = session.roles.setdefault(role, [])
            for pid in pids:
                if pid not in existing:
                    existing.append(pid)
        for rec in idents:
            tid = str(rec["target_id"])
            if tid not in session.labels:
                session.labels[tid] = dict(rec)
    else:
        raise ValueError(
            "No 'floor' and 'wall' annotations found. "
            "Call annotate_part first or pass auto_infer_room=True."
        )

    branch_scene = RawScene(
        parts=session.branches.parts_of(params.branch_id),
        source_format=session.scene.source_format,
        source_up_axis=session.scene.source_up_axis,
    )
    sg = build_spatial_scene_graph(
        scene=branch_scene,
        facts=session.facts,
        room_group_id=room_gid,
        frame=frame,
        openings=openings_t,
        identifications=idents,
        subregions=session.subregions,
    )
    room = next(node for node in sg.nodes if node.kind == "room")
    room_identity = {
        key: room.metrics[key]
        for key in ("enclosure_group_id", "room_semantic_name", "missing_information")
    }
    furniture_enclosure = {
        node.geometry_ref: node.metrics
        for node in sg.nodes
        if node.role in ("chair", "furniture") and node.geometry_ref is not None
    }

    session.frame = frame
    session.openings = openings_t
    session.scene_graph = sg

    room_params = export_room_params(branch_scene, frame, openings_t, session.roles)
    session.out_dir.mkdir(parents=True, exist_ok=True)
    sm_path = session.out_dir / "spatial_map.json"
    sm_payload = {
        "room_group_id": room_gid,
        **room_identity,
        "furniture_enclosure": furniture_enclosure,
        "frame": frame.to_dict(),
        "openings": [o.to_dict() for o in openings_t],
        "identifications": idents,
        "roles": session.roles,
        "scene_graph": sg.to_dict(),
    }
    sm_path.write_text(json.dumps(sm_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    chair_fp_area_m2: float | None = None
    remaining_floor_area_m2: float | None = None
    chair_ids = session.roles.get("chair", [])
    cur_floor_ids = session.roles.get("floor", [])
    if chair_ids and cur_floor_ids:
        fp_floor = project_mesh_footprint(
            session.resolve_part(params.branch_id, cur_floor_ids[0]).vertices,
            session.resolve_part(params.branch_id, cur_floor_ids[0]).faces,
            frame.origin,
            frame.u_axis,
            frame.v_axis,
        )
        chair_fps = [
            project_mesh_footprint(
                session.resolve_part(params.branch_id, cid).vertices,
                session.resolve_part(params.branch_id, cid).faces,
                frame.origin,
                frame.u_axis,
                frame.v_axis,
            )
            for cid in chair_ids
        ]
        chair_union = unary_union([fp for fp in chair_fps if not fp.is_empty])
        chair_fp_area_m2 = round(float(chair_union.area), 6)
        remaining_floor_area_m2 = round(float(fp_floor.difference(chair_union).area), 6)

    openings_summary: list[dict[str, Any]] = []
    for o in openings_t:
        od = o.to_dict()
        c_u = 0.5 * (o.threshold_p0_uv[0] + o.threshold_p1_uv[0])
        c_v = 0.5 * (o.threshold_p0_uv[1] + o.threshold_p1_uv[1])
        od["center_uv_m"] = [round(c_u, 6), round(c_v, 6)]
        openings_summary.append(od)

    details: dict[str, Any] = {
        "branch_id": params.branch_id,
        "room_group_id": room_gid,
        **room_identity,
        "furniture_enclosure": furniture_enclosure,
        "spatial_map_path": "spatial_map.json",
        "net_width_m": round(frame.net_width_m, 6),
        "net_depth_m": round(frame.net_depth_m, 6),
        "wall_height_m": round(frame.wall_height_m, 6),
        "wall_thickness_m": room_params["wall_thickness_m"],
        "floor_area_m2": room_params["floor_area_m2"],
        "chair_footprint_area_m2": chair_fp_area_m2,
        "remaining_floor_area_m2": remaining_floor_area_m2,
        "floor_front_left_corner_world_m": [round(float(x), 6) for x in frame.origin],
        "frame": frame.to_dict(),
        "openings": openings_summary,
        "roles": {k: list(v) for k, v in session.roles.items()},
        "story_count": len(sg.stories),
        "node_count": len(sg.nodes),
        "edge_count": len(sg.edges),
        "stories": [s.to_dict() for s in sg.stories],
    }
    op_strs = [
        f"{od['wall_side']}(w={od['width_m']:.3f}m,h={od['height_m']:.3f}m,"
        f"sill={od['sill_height_m']:.3f}m,center_uv={od['center_uv_m']})"
        for od in openings_summary
    ]
    content = (
        f"SceneGraph built ({params.branch_id}, group={room_gid}): "
        f"net={frame.net_width_m:.4f}m x {frame.net_depth_m:.4f}m x {frame.wall_height_m:.4f}m, "
        f"origin_front_left={details['floor_front_left_corner_world_m']}, "
        f"floor_area={room_params['floor_area_m2']} m^2, "
        f"chair_fp={chair_fp_area_m2} m^2, remaining_floor={remaining_floor_area_m2} m^2, "
        f"openings=[{'; '.join(op_strs)}], roles={dict(session.roles)}; "
        f"saved=spatial_map.json\n"
        f"  enclosure_group_id={room_gid}, room_semantic_name=unknown, "
        f"missing_information={room_identity['missing_information']}. "
        f"Furniture enclosure by part: "
        f"{ {pid: info['enclosure_group_id'] for pid, info in furniture_enclosure.items()} }"
    )
    return ToolOutput(content=content, details=details)


def _execute_fork_branch(params: _ForkBranchParams, session: UnifiedGeoSession) -> ToolOutput:
    meta = session.branches.fork(params.from_branch, params.new_branch, note=params.note)
    return ToolOutput(
        content=f"Forked branch '{meta.branch_id}' from '{meta.parent}'.",
        details={
            "branch_id": meta.branch_id,
            "parent": meta.parent,
            "note": meta.note,
            "all_branches": list(session.branches.branch_ids()),
        },
    )


def _execute_transform_parts(
    params: _TransformPartsParams, session: UnifiedGeoSession
) -> ToolOutput:
    _require_mutable_branch(session, params.branch_id)
    up = session.up_axis_vec

    if (params.translation_uv_m is not None or params.place_center_uv_m is not None) and (
        session.frame is None
    ):
        raise ValueError(
            "Local (u, v) transform requires an initialized RoomFrame; "
            "call build_scene_graph first."
        )

    target_ids: list[str] = []
    for pid in params.part_ids:
        if pid in ("*", "ALL", "all"):
            target_ids.extend(p.part_id for p in session.branches.parts_of(params.branch_id))
        else:
            target_ids.append(pid)
    target_ids = list(dict.fromkeys(target_ids))

    part_reports: list[dict[str, Any]] = []
    for pid in target_ids:
        orig = session.branches.get_part(params.branch_id, pid)
        orig_m = mesh_volume_and_area(orig.vertices, orig.faces)
        cur = orig

        if abs(params.rotation_deg) > 1e-12:
            ax = _unit_vec(params.axis_world) if params.axis_world is not None else up
            piv = (
                np.asarray(params.pivot_world_m, dtype=np.float64)
                if params.pivot_world_m is not None
                else cur.vertices.mean(axis=0)
            )
            cur = rotate_part_around_axis(cur, piv, ax, params.rotation_deg)

        if params.translation_world_m is not None:
            cur = translate_part_world(cur, params.translation_world_m)

        if params.translation_uv_m is not None and session.frame is not None:
            cur = translate_part_uv(
                cur,
                session.frame,
                params.translation_uv_m[0],
                params.translation_uv_m[1],
                keep_on_floor=params.keep_on_floor,
            )

        if params.place_center_uv_m is not None and session.frame is not None:
            cur = place_part_at_uv(
                cur,
                session.frame,
                params.place_center_uv_m[0],
                params.place_center_uv_m[1],
            )

        session.branches.set_part(params.branch_id, cur)

        new_m = mesh_volume_and_area(cur.vertices, cur.faces)
        vol_diff = abs(float(new_m["volume_m3"]) - float(orig_m["volume_m3"]))
        edge_diff = _max_edge_length_diff(orig, cur)
        new_cen = np.asarray(cur.to_trimesh().centroid, dtype=np.float64)

        fp_center_uv: list[float] | None = None
        if session.frame is not None:
            fr = session.frame
            fp = project_mesh_footprint(cur.vertices, cur.faces, fr.origin, fr.u_axis, fr.v_axis)
            if not fp.is_empty:
                uc, vc = footprint_center_uv(fp)
                fp_center_uv = [round(uc, 6), round(vc, 6)]

        part_reports.append(
            {
                "part_id": pid,
                "volume_m3": round(float(new_m["volume_m3"]), 6),
                "volume_diff_m3": round(vol_diff, 9),
                "max_edge_len_diff_m": round(edge_diff, 9),
                "new_centroid_world_m": [round(float(x), 6) for x in new_cen],
                "new_footprint_center_uv_m": fp_center_uv,
            }
        )

    lines = [f"transform_parts on '{params.branch_id}' ({len(part_reports)} part(s)):"]
    for pr in part_reports:
        lines.append(
            f"  - {pr['part_id']}: centroid={pr['new_centroid_world_m']}, "
            f"uv={pr['new_footprint_center_uv_m']}, "
            f"vol_diff={pr['volume_diff_m3']:.9f}, edge_diff={pr['max_edge_len_diff_m']:.9f}"
        )
    return ToolOutput(
        content="\n".join(lines),
        details={
            "branch_id": params.branch_id,
            "rotation_deg": round(float(params.rotation_deg), 6),
            "pivot_world_m": (
                [round(float(x), 6) for x in params.pivot_world_m]
                if params.pivot_world_m is not None
                else None
            ),
            "translation_world_m": (
                [round(float(x), 6) for x in params.translation_world_m]
                if params.translation_world_m is not None
                else None
            ),
            "translation_uv_m": (
                [round(float(x), 6) for x in params.translation_uv_m]
                if params.translation_uv_m is not None
                else None
            ),
            "place_center_uv_m": (
                [round(float(x), 6) for x in params.place_center_uv_m]
                if params.place_center_uv_m is not None
                else None
            ),
            "parts": part_reports,
            "rigid_invariance_ok": all(
                pr["volume_diff_m3"] <= 1e-5 and pr["max_edge_len_diff_m"] <= 1e-6
                for pr in part_reports
            ),
        },
    )


def _execute_edit_geometry(params: _EditGeometryParams, session: UnifiedGeoSession) -> ToolOutput:
    _require_mutable_branch(session, params.branch_id)
    up = session.up_axis_vec

    if params.op == "raise_top_face":
        if not params.target_id or params.delta_m is None:
            raise ValueError("op='raise_top_face' requires target_id and delta_m.")
        orig = session.branches.get_part(params.branch_id, params.target_id)
        before_m = mesh_volume_and_area(orig.vertices, orig.faces)
        b_proj = orig.vertices @ up
        before_h = float(b_proj.max() - b_proj.min())

        edited = raise_box_top(orig, params.delta_m, up)
        session.branches.set_part(params.branch_id, edited)

        after_m = mesh_volume_and_area(edited.vertices, edited.faces)
        a_proj = edited.vertices @ up
        after_h = float(a_proj.max() - a_proj.min())

        details: dict[str, Any] = {
            "branch_id": params.branch_id,
            "op": params.op,
            "target_id": params.target_id,
            "delta_m": round(params.delta_m, 6),
            "before": {
                "volume_m3": round(float(before_m["volume_m3"]), 6),
                "surface_area_m2": round(float(before_m["surface_area_m2"]), 6),
                "height_span_m": round(before_h, 6),
                "watertight": bool(before_m["watertight"]),
            },
            "after": {
                "volume_m3": round(float(after_m["volume_m3"]), 6),
                "surface_area_m2": round(float(after_m["surface_area_m2"]), 6),
                "height_span_m": round(after_h, 6),
                "watertight": bool(after_m["watertight"]),
            },
        }
        content = (
            f"raise_top_face({params.target_id}, delta={params.delta_m:+.4f} m) "
            f"on '{params.branch_id}': "
            f"height {before_h:.4f} -> {after_h:.4f} m, "
            f"vol {before_m['volume_m3']:.6f} -> {after_m['volume_m3']:.6f} m^3, "
            f"area {before_m['surface_area_m2']:.6f} -> {after_m['surface_area_m2']:.6f} m^2, "
            f"wt={after_m['watertight']}"
        )
        return ToolOutput(content=content, details=details)

    if params.op == "cut_and_cap_horizontal":
        if not params.target_id or params.cut_height_m is None:
            raise ValueError("op='cut_and_cap_horizontal' requires target_id and cut_height_m.")
        orig = session.branches.get_part(params.branch_id, params.target_id)
        before_m = mesh_volume_and_area(orig.vertices, orig.faces)
        sphere_before = _check_analytic_sphere(orig, up)

        b_proj = orig.vertices @ up
        h_min, h_max = float(b_proj.min()), float(b_proj.max())
        if params.height_reference == "part_min":
            cut_from_bottom = params.cut_height_m
            cut_h_world = h_min + cut_from_bottom
        else:
            cut_h_world = params.cut_height_m
            cut_from_bottom = cut_h_world - h_min

        if params.keep == "upper":
            edited = cut_and_cap_horizontal(orig, cut_from_bottom, up)
        else:
            edited = cut_and_cap_horizontal(orig, h_max - cut_h_world, -up)

        session.branches.set_part(params.branch_id, edited)
        after_m = mesh_volume_and_area(edited.vertices, edited.faces)
        a_proj = edited.vertices @ up

        # Measure exact triangulated cap area on the cut plane
        e_mesh = edited.to_trimesh()
        face_h = a_proj[edited.faces]
        on_cap = np.all(np.abs(face_h - cut_h_world) <= 1e-4, axis=1)
        cap_area = float(np.sum(np.asarray(e_mesh.area_faces, dtype=np.float64)[on_cap]))

        sphere_cut_check: dict[str, Any] | None = None
        if sphere_before["is_nearly_spherical"]:
            r_m = float(sphere_before["radius_m"])
            ideal_cut = ideal_sphere_cut_metrics(r_m, cut_from_bottom)
            expected_vol = (
                ideal_cut["retained_volume_m3"]
                if params.keep == "upper"
                else (ideal_sphere_metrics(r_m)["volume_m3"] - ideal_cut["retained_volume_m3"])
            )
            sphere_cut_check = {
                "radius_m": round(r_m, 6),
                "analytic_cap_area_m2": round(ideal_cut["cap_area_m2"], 6),
                "analytic_retained_volume_m3": round(expected_vol, 6),
                "cap_area_rel_err": round(
                    abs(cap_area - ideal_cut["cap_area_m2"]) / max(ideal_cut["cap_area_m2"], 1e-12),
                    6,
                ),
                "volume_rel_err": round(
                    abs(float(after_m["volume_m3"]) - expected_vol) / max(expected_vol, 1e-12),
                    6,
                ),
            }

        details = {
            "branch_id": params.branch_id,
            "op": params.op,
            "target_id": params.target_id,
            "keep": params.keep,
            "cut_h_from_bottom_m": round(cut_from_bottom, 6),
            "cut_h_world_m": round(cut_h_world, 6),
            "cut_section_area_m2": round(cap_area, 6),
            "before": {
                "volume_m3": round(float(before_m["volume_m3"]), 6),
                "surface_area_m2": round(float(before_m["surface_area_m2"]), 6),
                "height_span_m": round(h_max - h_min, 6),
                "watertight": bool(before_m["watertight"]),
            },
            "after": {
                "volume_m3": round(float(after_m["volume_m3"]), 6),
                "surface_area_m2": round(float(after_m["surface_area_m2"]), 6),
                "height_span_m": round(float(a_proj.max() - a_proj.min()), 6),
                "watertight": bool(after_m["watertight"]),
            },
            "analytic_sphere_cut_check": sphere_cut_check,
        }
        content = (
            f"cut_and_cap_horizontal({params.target_id}, keep={params.keep}, "
            f"h_from_bottom={cut_from_bottom:.6f} m) on '{params.branch_id}': "
            f"vol {before_m['volume_m3']:.6f} -> {after_m['volume_m3']:.6f} m^3, "
            f"cap_area={cap_area:.6f} m^2, wt={after_m['watertight']}"
        )
        return ToolOutput(content=content, details=details)

    if params.op == "boolean":
        if not params.target_id or not params.tool_part_id:
            raise ValueError("op='boolean' requires target_id and tool_part_id.")
        target = session.branches.get_part(params.branch_id, params.target_id)
        tool_p = session.branches.get_part(params.branch_id, params.tool_part_id)
        before_m = mesh_volume_and_area(target.vertices, target.faces)

        shift = 0.5 * (target.vertices.mean(axis=0) + tool_p.vertices.mean(axis=0))
        m_target = _to_manifold(target, shift)
        m_tool = _to_manifold(tool_p, shift)
        if params.boolean_op == "difference":
            res_mf = m_target - m_tool
        elif params.boolean_op == "union":
            res_mf = m_target + m_tool
        else:
            res_mf = m_target ^ m_tool

        if res_mf.status() != m3.Error.NoError:
            raise RuntimeError(
                f"manifold3d boolean '{params.boolean_op}' failed: {res_mf.status()}"
            )
        tm = res_mf.to_mesh()
        out_v = np.asarray(tm.vert_properties[:, :3], dtype=np.float64) + shift[None, :]
        out_f = np.asarray(tm.tri_verts, dtype=np.int64)
        out_v.setflags(write=False)
        out_f.setflags(write=False)
        edited = RawPart(part_id=params.target_id, vertices=out_v, faces=out_f)
        session.branches.set_part(params.branch_id, edited)

        after_m = mesh_volume_and_area(edited.vertices, edited.faces)
        details = {
            "branch_id": params.branch_id,
            "op": params.op,
            "boolean_op": params.boolean_op,
            "target_id": params.target_id,
            "tool_part_id": params.tool_part_id,
            "before": before_m,
            "after": after_m,
        }
        return ToolOutput(
            content=(
                f"boolean({params.target_id} {params.boolean_op} {params.tool_part_id}) on "
                f"'{params.branch_id}': vol={after_m['volume_m3']:.6f} m^3, "
                f"area={after_m['surface_area_m2']:.6f} m^2, wt={after_m['watertight']}"
            ),
            details=details,
        )

    # op == "parametric_resize"
    if session.frame is None:
        raise ValueError(
            "op='parametric_resize' requires an initialized RoomFrame; "
            "call build_scene_graph first."
        )
    if params.target_net_width_m is None and params.window_shape is None:
        raise ValueError("op='parametric_resize' requires target_net_width_m and/or window_shape.")

    model = session.parametric_models.get(params.branch_id)
    if model is None:
        model = ParametricEnclosureModel.from_scene(
            session.scene, session.frame, session.roles, session.openings
        )
        session.parametric_models[params.branch_id] = model

    verification = model.apply(
        session.branches,
        params.branch_id,
        target_net_width_m=params.target_net_width_m,
        window_shape=params.window_shape,
    )

    # Refresh session frame and openings from updated branch geometry
    s = model.spec
    floor_p = session.branches.get_part(params.branch_id, s.floor_id)
    walls_p = [
        session.branches.get_part(params.branch_id, s.left_wall_id),
        session.branches.get_part(params.branch_id, s.right_wall_id),
        session.branches.get_part(params.branch_id, s.back_wall_id),
    ]
    new_frame = build_room_frame(floor_p, walls_p, model.baseline_frame.up_axis)
    new_ops: list[WallOpening] = []
    for side, wid in (
        ("left", new_frame.left_wall_id),
        ("right", new_frame.right_wall_id),
        ("back", new_frame.back_wall_id),
        ("front", new_frame.front_wall_id),
    ):
        if wid is not None:
            new_ops.extend(
                detect_wall_openings(
                    session.branches.get_part(params.branch_id, wid), side, new_frame
                )
            )
    session.frame = new_frame
    session.openings = tuple(new_ops)

    rad_str = (
        f", radius={verification['window_radius_m']:.6f} m"
        if verification.get("window_radius_m") is not None
        else ""
    )
    content = (
        f"parametric_resize on '{params.branch_id}': "
        f"net_width={verification['net_width_m']:.4f} m, "
        f"window_shape={verification['window_shape']}, "
        f"window={verification['window_width_m']:.4f}x{verification['window_height_m']:.4f} m"
        f"{rad_str} "
        f"(center_u={verification.get('window_center_u_m')} m, "
        f"area={verification['window_area_m2']:.4f} m^2, "
        f"err={verification['area_rel_err_pct']:.3f}%), "
        f"margins=({verification['window_left_margin_m']:.4f}, "
        f"{verification['window_right_margin_m']:.4f}) m, "
        f"centering_err={verification.get('window_centering_err_m', 0.0):.6f} m, "
        f"all_watertight={verification['all_watertight']}, "
        f"all_checks_pass={verification['all_checks_pass']}"
    )
    return ToolOutput(content=content, details=verification)


def _execute_solve_rigid_registration(
    params: _SolveRigidRegistrationParams, session: UnifiedGeoSession
) -> ToolOutput:
    moving = session.resolve_part(params.branch_id, params.moving_part_id)
    fixed = session.resolve_part(params.branch_id, params.fixed_part_id)
    res = solve_feature_registration(
        moving,
        fixed,
        session.up_axis_vec,
        dist_tol_m=params.dist_tol_m,
        size_tol_m=params.size_tol_m,
        verify_3d=params.verify_3d,
    )
    d = res.to_dict()
    d["branch_id"] = params.branch_id
    d["moving_part_id"] = params.moving_part_id
    d["fixed_part_id"] = params.fixed_part_id

    if res.feasible:
        sel = d.get("selected") or {}
        pairs = d.get("pin_socket_pairs") or d.get("selected_mapping") or []
        pair_summary = [
            f"{p.get('pin_label')}->{p.get('socket_label')}"
            f"(rad_clr={p.get('radial_clearance_m')}m,bot_clr={p.get('tip_bottom_clearance_m')}m)"
            for p in pairs
        ]
        content = (
            f"solve_rigid_registration({params.moving_part_id} -> {params.fixed_part_id}): "
            f"feasible=True, algorithm={d['algorithm']} "
            f"(valid={res.valid_count}, anchor_pairs={res.anchor_pairs_tested}, "
            f"dist_pruned={res.distance_pruned}, prop_rejected={res.propagation_rejected}, "
            f"evaluated={res.unique_assignments_evaluated})\n"
            f"  pivot_world_m={d['pivot_world_m']}, rotation_axis={d['rotation_axis']}, "
            f"yaw_angle_deg={d['yaw_angle_deg']}\n"
            f"  horizontal_translation_m={d['horizontal_translation_m']}, "
            f"horizontal_distance_m={d['horizontal_distance_m']}, "
            f"safety_lift_m={d['safety_lift_m']}, vertical_descent_m={d['vertical_descent_m']}\n"
            f"  mapping=[{', '.join(pair_summary)}], "
            f"centroid_rms_m={d.get('centroid_rms_m', sel.get('centroid_rms_m'))}, "
            f"radial_clearances_m={sel.get('radial_clearances_m')}, "
            f"tip_bottom_clearances_m={sel.get('tip_bottom_clearances_m')}, "
            f"min_radial_clr={d.get('min_radial_clearance_m')} m, "
            f"min_tip_bottom_clr={d.get('min_tip_bottom_clearance_m')} m, "
            f"docked_inter_vol={d.get('docked_intersection_vol_m3')} m^3"
        )
    else:
        content = (
            f"solve_rigid_registration({params.moving_part_id} -> {params.fixed_part_id}): "
            f"feasible=False, algorithm={d['algorithm']}, reason={res.failure_reason} "
            f"(pins={res.n_pins}, sockets={res.n_sockets}, "
            f"anchor_pairs={res.anchor_pairs_tested}, dist_pruned={res.distance_pruned}, "
            f"prop_rejected={res.propagation_rejected})"
        )
    return ToolOutput(content=content, details=d)


def _execute_sweep_collision(
    params: _SweepCollisionParams, session: UnifiedGeoSession
) -> ToolOutput:
    if params.branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {params.branch_id!r}")
    if params.apply_final_pose:
        _require_mutable_branch(session, params.branch_id)

    up = session.up_axis_vec
    movers = [session.resolve_part(params.branch_id, pid) for pid in params.moving_part_ids]
    obstacles = [session.resolve_part(params.branch_id, pid) for pid in params.obstacle_part_ids]

    if params.mode == "translate":
        if params.direction is None or params.distance_m is None:
            raise ValueError("mode='translate' requires direction and distance_m.")
        res = linear_sweep_collision(
            movers,
            obstacles,
            params.direction,
            params.distance_m,
            num_steps=params.num_steps,
            critical_distances_m=params.critical_distances_m or (),
        )
        res["branch_id"] = params.branch_id
        res["mode"] = "translate"
        res["applied_final_pose"] = False

        if params.apply_final_pose:
            delta = np.asarray(res["final_translation_world_m"], dtype=np.float64)
            inv_checks: list[dict[str, Any]] = []
            moved_parts: list[RawPart] = []
            for mp in movers:
                orig_m = mesh_volume_and_area(mp.vertices, mp.faces)
                moved = translate_part_world(mp, delta)
                session.branches.set_part(params.branch_id, moved)
                moved_parts.append(moved)
                new_m = mesh_volume_and_area(moved.vertices, moved.faces)
                inv_checks.append(
                    {
                        "part_id": mp.part_id,
                        "volume_diff_m3": round(
                            abs(float(new_m["volume_m3"]) - float(orig_m["volume_m3"])), 9
                        ),
                        "max_edge_len_diff_m": round(_max_edge_length_diff(mp, moved), 9),
                    }
                )

            bearing_gap: float | None = None
            if moved_parts and obstacles:
                mf = extract_protruding_features(moved_parts[0], up)
                ff = extract_recessed_features(obstacles[0], up)
                if mf is not None and ff is not None:
                    bearing_gap = round(abs(mf.bearing_h_m - ff.top_h_m), 6)

            res["applied_final_pose"] = True
            res["rigid_invariance"] = inv_checks
            res["bearing_contact_gap_m"] = bearing_gap

        content = (
            f"sweep_collision(translate, dist={res['distance_m']:.4f} m, "
            f"steps={res['steps_evaluated']}): "
            f"collision_free={res['collision_free']}, "
            f"max_inter_vol={res['max_intersection_vol_m3']:.9f} m^3, "
            f"min_surf_dist={res['min_surface_distance_m']} m, "
            f"applied={res['applied_final_pose']}"
        )
        if res.get("bearing_contact_gap_m") is not None:
            content += f", bearing_gap={res['bearing_contact_gap_m']:.6f} m"
        if res.get("rigid_invariance"):
            inv_str = ", ".join(
                f"{ic['part_id']}(vol_diff={ic['volume_diff_m3']},edge_diff={ic['max_edge_len_diff_m']})"
                for ic in res["rigid_invariance"]
            )
            content += f"\n  rigid_invariance: {inv_str}"
        return ToolOutput(content=content, details=res)

    # mode == "rotate"
    hinge_info: dict[str, Any] | None = None
    current_angle_deg = 0.0
    if params.pivot_world_m is None:
        if params.infer_hinge_slab_id is None:
            raise ValueError("mode='rotate' requires either pivot_world_m or infer_hinge_slab_id.")
        slab = session.resolve_part(params.branch_id, params.infer_hinge_slab_id)
        handle = (
            session.resolve_part(params.branch_id, params.infer_hinge_handle_id)
            if params.infer_hinge_handle_id is not None
            else None
        )
        wall = (
            session.resolve_part(params.branch_id, params.infer_hinge_wall_id)
            if params.infer_hinge_wall_id is not None
            else None
        )

        inward_dir: NDArray[np.float64] | None = None
        if session.frame is not None and wall is not None:
            fr = session.frame
            if wall.part_id == fr.left_wall_id:
                inward_dir = fr.u_axis
            elif wall.part_id == fr.right_wall_id:
                inward_dir = -fr.u_axis
            elif wall.part_id == fr.back_wall_id:
                inward_dir = -fr.v_axis
            elif wall.part_id == fr.front_wall_id:
                inward_dir = fr.v_axis

        hinge_info = infer_hinge_axis(slab, handle, up, wall, inward_dir=inward_dir)
        pivot = hinge_info["pivot_world"]
        axis = hinge_info["axis_world"]
        current_angle_deg = float(hinge_info["current_angle_deg"])
    else:
        pivot = list(params.pivot_world_m)
        axis = list(params.axis_world) if params.axis_world is not None else [float(x) for x in up]

    res = rotational_sweep_collision(
        movers,
        obstacles,
        pivot,
        axis,
        params.start_deg,
        params.end_deg,
        step_deg=params.step_deg,
        current_angle_deg=current_angle_deg,
    )
    res["branch_id"] = params.branch_id
    res["mode"] = "rotate"
    res["hinge_info"] = hinge_info

    content = (
        f"sweep_collision(rotate [{params.start_deg:.1f}, {params.end_deg:.1f}] deg): "
        f"collision_free={res['collision_free']}, min_clearance={res['min_clearance_m']} m, "
        f"first_contact={res['first_contact_angle_deg']} deg, "
        f"overlap=[{res['overlap_start_deg']}, {res['overlap_end_deg']}] deg, "
        f"overlap_intervals={res['overlap_intervals_deg']}"
    )
    if hinge_info is not None:
        content += (
            f"\n  hinge_axis: pivot={hinge_info['pivot_world']}, "
            f"axis={hinge_info['axis_world']}, "
            f"current_open_angle={hinge_info['current_angle_deg']} deg"
        )
    return ToolOutput(content=content, details=res)


def _execute_evaluate_constraints(
    params: _EvaluateConstraintsParams, session: UnifiedGeoSession
) -> ToolOutput:
    if params.branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {params.branch_id!r}")

    furniture = session.role_parts(params.branch_id, "chair")
    if not furniture and "furniture" in session.roles:
        furniture = session.role_parts(params.branch_id, "furniture")
    floors = session.role_parts(params.branch_id, "floor")
    floor = floors[0] if floors else None

    wall_ids = list(session.roles.get("wall", []))
    if not wall_ids and session.frame is not None:
        wall_ids = [
            wid
            for wid in (
                session.frame.left_wall_id,
                session.frame.right_wall_id,
                session.frame.back_wall_id,
                session.frame.front_wall_id,
            )
            if wid is not None
        ]
    walls = [session.resolve_part(params.branch_id, wid) for wid in wall_ids]
    doors = [o for o in session.openings if o.touches_floor]

    all_res = check_all_room_rules(
        furniture=furniture,
        floor=floor,
        walls=walls,
        door_openings=doors,
        frame=session.frame,
        min_furniture=params.min_furniture_count,
        min_door_clearance_m=params.min_door_clearance_m,
    )
    by_rule = {r.rule: r for r in all_res}
    selected = (
        [by_rule[r] for r in params.rules if r in by_rule]
        if params.rules is not None
        else list(all_res)
    )

    margins_reports: list[dict[str, Any]] = []
    if params.query_margins and session.frame is not None and floor is not None and furniture:
        for item in furniture:
            rep = query_feasible_margins(
                item,
                floor,
                walls,
                doors,
                session.frame,
                min_door_clearance_m=params.min_door_clearance_m,
            )
            margins_reports.append(rep.to_dict())

    all_pass = all(r.status == "pass" for r in selected)
    lines = [f"evaluate_constraints(branch={params.branch_id}, all_pass={all_pass}):"]
    for r in selected:
        lines.append(
            f"  - {r.rule}: status={r.status}, value={r.value}, "
            f"threshold={r.threshold} {r.unit} ({r.why})"
        )
    if margins_reports:
        for mr in margins_reports:
            best = mr["candidates"][0] if mr["candidates"] else None
            lines.append(
                f"  - margins({mr['part_id']}): status={mr['status']}, "
                f"feasible_area={mr['feasible_area_m2']} m^2, "
                f"best_repair={best}"
            )

    details: dict[str, Any] = {
        "branch_id": params.branch_id,
        "all_pass": all_pass,
        "min_furniture_count": params.min_furniture_count,
        "min_door_clearance_m": params.min_door_clearance_m,
        "results": [r.to_dict() for r in selected],
        "feasible_margins": margins_reports if params.query_margins else None,
    }
    return ToolOutput(content="\n".join(lines), details=details)


def _execute_render_view(params: _RenderViewParams, session: UnifiedGeoSession) -> ToolOutput:
    if params.branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {params.branch_id!r}")

    views_dir = session.out_dir / "views"
    views_dir.mkdir(parents=True, exist_ok=True)
    up = session.up_axis_vec

    if params.view_type == "room_v1":
        if session.frame is None:
            raise ValueError(
                "view_type='room_v1' requires RoomFrame; call build_scene_graph first."
            )
        if params.part_ids is not None:
            parts = [session.resolve_part(params.branch_id, pid) for pid in params.part_ids]
        else:
            # Render parts in the room's spatial group
            seed_ids = {
                pid
                for pid in (
                    session.frame.left_wall_id,
                    session.frame.right_wall_id,
                    session.frame.back_wall_id,
                    session.frame.front_wall_id,
                    *session.roles.get("floor", []),
                )
                if pid is not None
            }
            selected_group = next(
                (g for g in session.facts.groups if set(g.part_ids) & seed_ids), None
            )
            if selected_group is not None:
                gset = set(selected_group.part_ids)
                parts = [
                    p for p in session.branches.parts_of(params.branch_id) if p.part_id in gset
                ]
            else:
                parts = list(session.branches.parts_of(params.branch_id))
        paths = render_room_v1_views(
            parts, session.frame, views_dir, prefix=f"{params.branch_id}_v1"
        )
        rel_paths = {k: f"views/{Path(v).name}" for k, v in paths.items()}
        primary = rel_paths["perspective"]
        return ToolOutput(
            content=(
                f"Rendered room_v1 views: perspective={rel_paths['perspective']}, "
                f"topview={rel_paths['topview']}"
            ),
            details={
                "branch_id": params.branch_id,
                "view_type": "room_v1",
                "image_path": primary,
                "paths": rel_paths,
                "part_count": len(parts),
            },
        )

    if params.view_type == "room_v2":
        if session.frame is None:
            raise ValueError(
                "view_type='room_v2' requires RoomFrame; call build_scene_graph first."
            )
        out_path = _unique_view_path(views_dir, f"{params.branch_id}_room_v2")
        walls = session.role_parts(params.branch_id, "wall")
        doors = [o for o in session.openings if o.touches_floor]
        furniture = session.role_parts(params.branch_id, "chair")
        rendered = render_topview_evidence_png(
            session.frame,
            walls,
            doors,
            furniture,
            out_path,
            door_clearance_m=params.door_clearance_m,
            title=params.title or f"Evidence Top-View ({params.branch_id})",
        )
        rel_rendered = f"views/{Path(rendered).name}"
        return ToolOutput(
            content=f"Rendered room_v2 PNG: {rel_rendered}",
            details={
                "branch_id": params.branch_id,
                "view_type": "room_v2",
                "image_path": rel_rendered,
            },
        )

    parts = (
        [session.resolve_part(params.branch_id, pid) for pid in params.part_ids]
        if params.part_ids is not None
        else list(session.branches.parts_of(params.branch_id))
    )
    room_frame = None
    if params.view_type == "top" and session.frame is not None:
        floor_ids = {pid.split("#", 1)[0] for pid in session.roles.get("floor", [])}
        room_group = next(
            (g for g in session.facts.groups if floor_ids.intersection(g.part_ids)), None
        )
        if room_group is not None:
            group_ids = set(room_group.part_ids)
            if params.part_ids is None:
                parts = [part for part in parts if part.part_id in group_ids]
            if all(part.part_id.split("#", 1)[0] in group_ids for part in parts):
                room_frame = session.frame
    out_path = _unique_view_path(views_dir, f"{params.branch_id}_{params.view_type}")
    meta = render_scene_view(
        parts,
        up,
        params.view_type,
        out_path,
        slice_height_m=params.slice_height_m,
        highlight_ids=params.highlight_ids or (),
        title=params.title,
        room_frame=room_frame,
    )
    rel_view_path = f"views/{out_path.name}"
    details = {
        "branch_id": params.branch_id,
        "view_type": params.view_type,
        "image_path": rel_view_path,
        "part_count": meta["part_count"],
        "slice_height_m": meta["slice_height_m"],
        "size_px": meta["size_px"],
        "ghosted_part_ids": meta.get("ghosted_part_ids", []),
    }
    return ToolOutput(
        content=f"Rendered {params.view_type} view ({meta['part_count']} parts): {rel_view_path}",
        details=details,
    )


def _execute_visual_check(params: _VisualCheckParams, session: UnifiedGeoSession) -> ToolOutput:
    raw_img = Path(params.image_path)
    resolved_img = raw_img if raw_img.is_absolute() else (session.out_dir / raw_img)
    if session.replay_vision_outputs:
        result: dict[str, Any] = session.replay_vision_outputs.pop(0)
    elif not session.vision_enabled:
        result = {
            "status": "skipped",
            "reason": "vision_disabled",
            "image_path": params.image_path,
            "verdicts": [],
        }
    else:
        result = visual_check_claims(
            resolved_img,
            params.claims,
            model=session.vision_model,
            provider=session.vision_provider,
        )
        try:
            result = {
                **result,
                "image_path": resolved_img.relative_to(session.out_dir).as_posix(),
            }
        except ValueError:
            pass

    session.visual_checks_log.append(result)
    if result.get("status") == "skipped":
        return ToolOutput(
            content=f"visual_check skipped ({result.get('reason', 'unavailable')}).",
            details=result,
        )

    lines = [f"visual_check ({result.get('status')}, model={result.get('model')}):"]
    has_disagree = False
    for v in result.get("verdicts", []):
        if v.get("verdict") == "disagree":
            has_disagree = True
        lines.append(f"  - [{v.get('verdict')}] {v.get('claim')} ({v.get('reason', '')})")
    if has_disagree:
        lines.append("Note: visual disagreement detected; re-verify with geometry tools.")
    return ToolOutput(content="\n".join(lines), details=result)


def _execute_export_verify_glb(
    params: _ExportVerifyGlbParams, session: UnifiedGeoSession
) -> ToolOutput:
    if params.branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {params.branch_id!r}")

    clean_name = params.filename.strip()
    if ".." in Path(clean_name).parts or Path(clean_name).is_absolute():
        raise ValueError(f"filename must be a safe relative path under out_dir, got {clean_name!r}")

    parts = (
        [session.resolve_part(params.branch_id, pid) for pid in params.part_ids]
        if params.part_ids is not None
        else list(session.branches.parts_of(params.branch_id))
    )
    if not parts:
        raise ValueError("No parts selected for GLB export.")

    out_path = session.out_dir / clean_name
    out_path.parent.mkdir(parents=True, exist_ok=True)

    source_up = _unit_vec(session.scene.source_up_axis or session.facts.up_axis)
    rotation = export_parts_glb(parts, out_path, up_axis=source_up)

    expected_vol = 0.0
    expected_area = 0.0
    for p in parts:
        m = mesh_volume_and_area(p.vertices, p.faces)
        expected_vol += float(m["volume_m3"])
        expected_area += float(m["surface_area_m2"])

    reloaded = validate_glb_batch_in_subprocess(
        [{"glb_path": str(out_path), "up_axis": list(GLTF_UP_AXIS)}]
    )[0]
    projections = [p.vertices @ source_up for p in parts]
    expected_min = min(float(h.min()) for h in projections)
    expected_max = max(float(h.max()) for h in projections)
    up_ok = (
        abs(reloaded["h_min_m"] - expected_min) <= LEN_TOL
        and abs(reloaded["h_max_m"] - expected_max) <= LEN_TOL
    )

    vol_diff = abs(float(reloaded["volume_m3"]) - expected_vol)
    area_diff = abs(float(reloaded["surface_area_m2"]) - expected_area)
    vol_ok = vol_diff <= max(1e-4, 1e-4 * expected_vol)
    topo_ok = (
        bool(reloaded["watertight"])
        and int(reloaded["boundary_edges"]) == 0
        and int(reloaded["non_manifold_edges"]) == 0
        and int(reloaded["duplicate_faces"]) == 0
    )
    passed = topo_ok and vol_ok and up_ok

    reloaded_rel = dict(reloaded)
    reloaded_rel["glb_path"] = clean_name
    record: dict[str, Any] = {
        "branch_id": params.branch_id,
        "filename": clean_name,
        "glb_path": clean_name,
        "part_ids": [p.part_id for p in parts],
        "expected_volume_m3": round(expected_vol, 6),
        "expected_area_m2": round(expected_area, 6),
        "volume_diff_m3": round(vol_diff, 9),
        "area_diff_m2": round(area_diff, 9),
        "volume_invariance_ok": vol_ok,
        "topology_ok": topo_ok,
        "frame_mapping": {
            "source_up_axis": source_up.tolist(),
            "glb_up_axis": list(GLTF_UP_AXIS),
            "source_to_glb_rotation": rotation.tolist(),
            "elevation_invariance_ok": up_ok,
        },
        "passed_verification": passed,
        "reloaded": reloaded_rel,
    }
    session.exported_files.append(record)

    content = (
        f"export_verify_glb({clean_name}, branch={params.branch_id}, parts={len(parts)}): "
        f"passed={passed}, wt={reloaded['watertight']}, "
        f"boundary={reloaded['boundary_edges']}, non_manifold={reloaded['non_manifold_edges']}, "
        f"dup_faces={reloaded['duplicate_faces']}, "
        f"vol={reloaded['volume_m3']:.6f} m^3 (diff={vol_diff:.6f}), "
        f"GLB +Y-up, elevation_invariance_ok={up_ok}"
    )
    return ToolOutput(content=content, details=record)


# ---------------------------------------------------------------------------
# Public Builder
# ---------------------------------------------------------------------------


def build_unified_tools() -> list[AgentTool]:
    """Return the exact 21 general-purpose low-level 3D geometry AgentTools."""
    return [
        AgentTool(
            name="list_parts",
            label="List Parts",
            description=(
                "List anonymous parts on branch_id with OBB extents, elevation range, "
                "surface area, volume, watertightness, component count, and group id."
            ),
            params=_ListPartsParams,
            execute=_execute_list_parts,
            mutates=False,
        ),
        AgentTool(
            name="inspect_part",
            label="Inspect Part",
            description=(
                "Inspect one part/subregion (part_id) or batch of parts (part_ids): "
                "centroid, AABB, OBB, "
                "area, signed volume, watertightness, horizontal face clusters, local (u,v) "
                "footprint (if frame exists), analytic sphere check, and 5 nearest neighbors."
            ),
            params=_InspectPartParams,
            execute=_execute_inspect_part,
            mutates=False,
        ),
        AgentTool(
            name="split_components",
            label="Split Components",
            description=(
                "Split into disconnected subregions, or partition a supported welded orthogonal "
                "assembly with mode=connected_or_planar_slabs. Report geometric regions with "
                "anonymous IDs, dimensions, area, and volume."
            ),
            params=_SplitComponentsParams,
            execute=_execute_split_components,
            mutates=False,
        ),
        AgentTool(
            name="compare_shapes",
            label="Compare Shapes",
            description=(
                "Compare two 3D parts up to rigid motion, reflection, and uniform scale "
                "(congruent, mirror_congruent, similar_scaled, or different)."
            ),
            params=_CompareShapesParams,
            execute=_execute_compare_shapes,
            mutates=False,
        ),
        AgentTool(
            name="measure_relation",
            label="Measure Relation",
            description=(
                "Measure exact 3D contact topology (solid_overlap, face_contact, "
                "edge_or_point_contact, separated), surface distance, centroid distance, "
                "dominant planar dihedral angle (planar_angle_deg), intersection volume, "
                "contact area, planar footprint overlap, elevation bounds, and boundary distances."
            ),
            params=_MeasureRelationParams,
            execute=_execute_measure_relation,
            mutates=False,
        ),
        AgentTool(
            name="inspect_slab_features",
            label="Inspect Slab Features",
            description=(
                "Extract structural geometric features from a part: vertical slab "
                "through-openings, recessed interior sockets, or protruding downward pins."
            ),
            params=_InspectSlabFeaturesParams,
            execute=_execute_inspect_slab_features,
            mutates=False,
        ),
        AgentTool(
            name="query_slab_contact",
            label="Query Slab Contact",
            description=(
                "Analyze geometric contact between a target part and a vertical slab: "
                "surface distance, embedding depth, and overlap with through-openings."
            ),
            params=_QuerySlabContactParams,
            execute=_execute_query_slab_contact,
            mutates=False,
        ),
        AgentTool(
            name="slice_section",
            label="Slice Section",
            description=(
                "Horizontal cross-section tool: Mode A solves the exact elevation matching "
                "target_area_m2; Mode B slices one or two parts at height_m to report section "
                "area, polygons/holes, 2D containment, and minimum radial/edge clearance."
            ),
            params=_SliceSectionParams,
            execute=_execute_slice_section,
            mutates=False,
        ),
        AgentTool(
            name="annotate_part",
            label="Annotate Part",
            description=(
                "Record a semantic label, assembly, confidence, and geometric evidence for a "
                "part or subregion (supports 'unknown' when missing_info is provided)."
            ),
            params=_AnnotatePartParams,
            execute=_execute_annotate_part,
            mutates=True,
        ),
        AgentTool(
            name="build_scene_graph",
            label="Build Scene Graph",
            description=(
                "Derive local enclosure coordinate frame (u, v, up), detect wall through-openings, "
                "build hierarchical SceneGraph, and export spatial_map.json."
            ),
            params=_BuildSceneGraphParams,
            execute=_execute_build_scene_graph,
            mutates=True,
        ),
        AgentTool(
            name="fork_branch",
            label="Fork Branch",
            description=(
                "Create an isolated geometry branch from an existing branch (never mutates main)."
            ),
            params=_ForkBranchParams,
            execute=_execute_fork_branch,
            mutates=True,
        ),
        AgentTool(
            name="transform_parts",
            label="Transform Parts",
            description=(
                "Apply exact rigid rotation and/or translation (world or room-local u,v) to parts "
                "on a forked branch and report rigid-body volume/edge invariance."
            ),
            params=_TransformPartsParams,
            execute=_execute_transform_parts,
            mutates=True,
        ),
        AgentTool(
            name="edit_geometry",
            label="Edit Geometry",
            description=(
                "Perform watertight mesh edits on a forked branch: raise_top_face, "
                "cut_and_cap_horizontal, 3D boolean CSG, or parametric_resize."
            ),
            params=_EditGeometryParams,
            execute=_execute_edit_geometry,
            mutates=True,
        ),
        AgentTool(
            name="solve_rigid_registration",
            label="Solve Rigid Registration",
            description=(
                "Solve rigid N-pin to M-socket feature registration in polynomial time via "
                "anchor-pair distance pruning, 2D Kabsch refinement, and 3D collision verification."
            ),
            params=_SolveRigidRegistrationParams,
            execute=_execute_solve_rigid_registration,
            mutates=False,
        ),
        AgentTool(
            name="sweep_collision",
            label="Sweep Collision",
            description=(
                "Perform continuous linear translation or rotational hinge sweep collision checks "
                "against static obstacles, with optional hinge inference or final pose application."
            ),
            params=_SweepCollisionParams,
            execute=_execute_sweep_collision,
            mutates=True,
        ),
        AgentTool(
            name="evaluate_constraints",
            label="Evaluate Constraints",
            description=(
                "Evaluate spatial placement constraints on branch_id (object count, footprint "
                "containment, doorway clearance, wall penetration) and optional feasible margins."
            ),
            params=_EvaluateConstraintsParams,
            execute=_execute_evaluate_constraints,
            mutates=False,
        ),
        AgentTool(
            name="render_view",
            label="Render View",
            description=(
                "Render neutral-colored software PNG views (iso, top, front, side, slice, "
                "room_v1, or room_v2) with anonymous part_id callouts and metric scale."
            ),
            params=_RenderViewParams,
            execute=_execute_render_view,
            mutates=False,
        ),
        AgentTool(
            name="visual_check",
            label="Visual Check",
            description=(
                "Run an isolated one-shot multimodal verification of qualitative spatial claims "
                "against a rendered PNG (returns agree/disagree/unsure or skipped)."
            ),
            params=_VisualCheckParams,
            execute=_execute_visual_check,
            mutates=False,
        ),
        AgentTool(
            name="export_verify_glb",
            label="Export Verify GLB",
            description=(
                "Export one or more parts from branch_id to GLB and verify watertightness, "
                "manifold edges, zero duplicate faces, and volume invariance in a fresh subprocess."
            ),
            params=_ExportVerifyGlbParams,
            execute=_execute_export_verify_glb,
            mutates=False,
        ),
        make_read_kb_tool(),
        make_finish_tool(),
    ]


__all__ = ["UnifiedGeoSession", "build_unified_tools"]
