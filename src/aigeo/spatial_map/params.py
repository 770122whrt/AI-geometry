"""Room parameter table export (`room_params.json`, Plan D4)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from aigeo.io import RawScene
from aigeo.kernel import footprint_aabb_uv, footprint_center_uv, project_mesh_footprint
from aigeo.spatial_map.frame import RoomFrame
from aigeo.spatial_map.openings import WallOpening


def _wall_thickness_m(wall_verts: np.ndarray, axis: np.ndarray) -> float:
    proj = wall_verts @ axis
    return float(proj.max() - proj.min())


def export_room_params(
    scene: RawScene,
    frame: RoomFrame,
    openings: Sequence[WallOpening],
    roles: dict[str, list[str]],
) -> dict[str, Any]:
    """Export canonical room_params.json shared by Task 03, Task 06, perturbations, and reports."""
    # Wall thicknesses measured along wall normal axis
    thicknesses: list[float] = []
    if frame.left_wall_id:
        thicknesses.append(_wall_thickness_m(scene.get(frame.left_wall_id).vertices, frame.u_axis))
    if frame.right_wall_id:
        thicknesses.append(_wall_thickness_m(scene.get(frame.right_wall_id).vertices, frame.u_axis))
    if frame.back_wall_id:
        thicknesses.append(_wall_thickness_m(scene.get(frame.back_wall_id).vertices, frame.v_axis))
    wall_thickness = float(np.median(thicknesses)) if thicknesses else 0.2

    floor_ids = roles.get("floor", [])
    floor_area_m2: float | None = None
    floor_thickness_m: float | None = None
    if floor_ids:
        fl = scene.get(floor_ids[0])
        fp = project_mesh_footprint(fl.vertices, fl.faces, frame.origin, frame.u_axis, frame.v_axis)
        floor_area_m2 = float(fp.area)
        fh = fl.vertices @ frame.up_axis
        floor_thickness_m = float(fh.max() - fh.min())

    doors = [o.to_dict() for o in openings if o.touches_floor]
    windows = [o.to_dict() for o in openings if not o.touches_floor]

    # Furniture footprints
    furniture_entries: list[dict[str, Any]] = []
    for cid in roles.get("chair", []):
        ch = scene.get(cid)
        fp = project_mesh_footprint(ch.vertices, ch.faces, frame.origin, frame.u_axis, frame.v_axis)
        u0, v0, u1, v1 = footprint_aabb_uv(fp)
        uc, vc = footprint_center_uv(fp)
        furniture_entries.append(
            {
                "part_id": cid,
                "role": "chair",
                "center_uv_m": [round(uc, 6), round(vc, 6)],
                "aabb_uv_m": [round(u0, 6), round(v0, 6), round(u1, 6), round(v1, 6)],
                "width_u_m": round(u1 - u0, 6),
                "depth_v_m": round(v1 - v0, 6),
                "footprint_area_m2": round(float(fp.area), 6),
            }
        )

    # Door hinge axis estimate if door_leaf and door_handle are labeled
    door_hinge_uv: list[float] | None = None
    leaf_ids = roles.get("door_leaf", [])
    handle_ids = roles.get("door_handle", [])
    if leaf_ids:
        leaf = scene.get(leaf_ids[0])
        l_uv = frame.world_to_local(leaf.vertices)[:, :2]
        if handle_ids:
            h_uv = frame.world_to_local(scene.get(handle_ids[0]).vertices)[:, :2].mean(axis=0)
            # Hinge edge is the narrow vertical edge farthest from handle
            dists = np.linalg.norm(l_uv - h_uv[None, :], axis=1)
            far_pts = l_uv[dists >= np.percentile(dists, 75)]
            hinge_pt = far_pts.mean(axis=0)
            door_hinge_uv = [round(float(hinge_pt[0]), 6), round(float(hinge_pt[1]), 6)]

    return {
        "net_width_m": round(frame.net_width_m, 6),
        "net_depth_m": round(frame.net_depth_m, 6),
        "wall_height_m": round(frame.wall_height_m, 6),
        "wall_thickness_m": round(wall_thickness, 6),
        "floor_area_m2": None if floor_area_m2 is None else round(floor_area_m2, 6),
        "floor_thickness_m": None if floor_thickness_m is None else round(floor_thickness_m, 6),
        "frame": frame.to_dict(),
        "door_openings": doors,
        "window_openings": windows,
        "door_hinge_uv_m": door_hinge_uv,
        "furniture": furniture_entries,
    }
