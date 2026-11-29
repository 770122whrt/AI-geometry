"""Scene perturbations and synthetic evaluation variants for Task 09 and Task 05 (D3-S4, D4-S4)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.spatial.transform import Rotation

from aigeo.io import RawPart, RawScene
from aigeo.spatial_map import RoomFrame, build_room_frame, place_part_at_uv


def _make_part(part_id: str, vertices: NDArray[np.float64], faces: NDArray[np.int64]) -> RawPart:
    """Create an immutable RawPart ensuring float64 vertices, int64 faces, and outward normals."""
    v = np.array(vertices, dtype=np.float64, copy=True)
    f = np.array(faces, dtype=np.int64, copy=True)
    part = RawPart(part_id=part_id, vertices=v, faces=f)
    if part.to_trimesh().volume < 0.0:
        f = f[:, [0, 2, 1]].copy()
    v.setflags(write=False)
    f.setflags(write=False)
    return RawPart(part_id=part_id, vertices=v, faces=f)


def _box_part_uvh(
    part_id: str,
    frame: RoomFrame,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    h0: float,
    h1: float,
) -> RawPart:
    """Build a watertight axis-aligned box in room local (u, v, h) coordinates (meters)."""
    local_v = np.array(
        [
            [u0, v0, h0],
            [u1, v0, h0],
            [u1, v1, h0],
            [u0, v1, h0],
            [u0, v0, h1],
            [u1, v0, h1],
            [u1, v1, h1],
            [u0, v1, h1],
        ],
        dtype=np.float64,
    )
    faces = np.array(
        [
            [0, 3, 2],
            [0, 2, 1],
            [4, 5, 6],
            [4, 6, 7],
            [0, 1, 5],
            [0, 5, 4],
            [2, 3, 7],
            [2, 7, 6],
            [3, 0, 4],
            [3, 4, 7],
            [1, 2, 6],
            [1, 6, 5],
        ],
        dtype=np.int64,
    )
    return _make_part(part_id, frame.local_to_world(local_v), faces)


def _hollow_frame_uvh(
    part_id: str,
    frame: RoomFrame,
    center_uvh: tuple[float, float, float],
    *,
    width_u_m: float = 0.90,
    height_h_m: float = 0.70,
    thickness_v_m: float = 0.04,
    border_m: float = 0.08,
) -> RawPart:
    """Build a watertight hollow rectangular frame centered at center_uvh in room local coords."""
    uc, vc, hc = center_uvh
    hw = 0.5 * width_u_m
    hh = 0.5 * height_h_m
    ht = 0.5 * thickness_v_m
    ihw = hw - border_m
    ihh = hh - border_m
    if ihw <= 0.0 or ihh <= 0.0:
        raise ValueError("Frame border_m must be strictly smaller than half width and half height.")

    ring_uh = [
        (uc - hw, hc - hh),
        (uc + hw, hc - hh),
        (uc + hw, hc + hh),
        (uc - hw, hc + hh),
        (uc - ihw, hc - ihh),
        (uc + ihw, hc - ihh),
        (uc + ihw, hc + ihh),
        (uc - ihw, hc + ihh),
    ]
    v_front = vc - ht
    v_back = vc + ht

    local_v = np.array(
        [[u, v_front, h] for (u, h) in ring_uh] + [[u, v_back, h] for (u, h) in ring_uh],
        dtype=np.float64,
    )

    faces_list: list[list[int]] = []
    for i in range(4):
        j = (i + 1) % 4
        # Front ring (-v)
        faces_list.append([i, j, 4 + j])
        faces_list.append([i, 4 + j, 4 + i])
        # Back ring (+v)
        faces_list.append([8 + i, 12 + j, 8 + j])
        faces_list.append([8 + i, 12 + i, 12 + j])
        # Outer rim
        faces_list.append([i, 8 + i, 8 + j])
        faces_list.append([i, 8 + j, j])
        # Inner rim (facing into opening)
        faces_list.append([4 + i, 4 + j, 12 + j])
        faces_list.append([4 + i, 12 + j, 12 + i])

    faces = np.array(faces_list, dtype=np.int64)
    return _make_part(part_id, frame.local_to_world(local_v), faces)


def _wall_with_door_cutout_uvh(
    part_id: str,
    frame: RoomFrame,
    *,
    u_outer: float,
    u_inner: float,
    depth_v_m: float,
    height_h_m: float,
    door_v0_m: float,
    door_v1_m: float,
    door_h_m: float,
) -> RawPart:
    """Build a watertight left wall with an exact floor-level rectangular door cutout (meters)."""
    profile_vh = [
        (0.0, 0.0),
        (door_v0_m, 0.0),
        (door_v0_m, door_h_m),
        (door_v1_m, door_h_m),
        (door_v1_m, 0.0),
        (depth_v_m, 0.0),
        (depth_v_m, height_h_m),
        (0.0, height_h_m),
    ]
    local_v = np.array(
        [[u_inner, v, h] for (v, h) in profile_vh] + [[u_outer, v, h] for (v, h) in profile_vh],
        dtype=np.float64,
    )

    inner_tris = [
        [0, 1, 2],
        [0, 2, 7],
        [2, 3, 6],
        [2, 6, 7],
        [4, 5, 6],
        [4, 6, 3],
    ]
    faces_list: list[list[int]] = []
    for a, b, c in inner_tris:
        faces_list.append([a, b, c])
        faces_list.append([8 + a, 8 + c, 8 + b])

    n_pts = len(profile_vh)
    for i in range(n_pts):
        j = (i + 1) % n_pts
        faces_list.append([i, 8 + i, 8 + j])
        faces_list.append([i, 8 + j, j])

    faces = np.array(faces_list, dtype=np.int64)
    return _make_part(part_id, frame.local_to_world(local_v), faces)


def merge_parts_into_one(
    scene: RawScene,
    part_ids: Sequence[str],
    merged_id: str = "p_merged",
) -> RawScene:
    """Combine vertices and faces of specified parts into one RawPart (offsetting face indices).

    Preserves disconnected topological components so region-splitting can recover each sub-region.
    """
    unique_ids = list(dict.fromkeys(part_ids))
    if len(unique_ids) < 2:
        raise ValueError("merge_parts_into_one requires at least 2 distinct part_ids.")

    target_set = set(unique_ids)
    part_map = {p.part_id: p for p in scene.parts}
    missing = [pid for pid in unique_ids if pid not in part_map]
    if missing:
        raise KeyError(f"Unknown part_ids for merge: {missing}")

    remaining_ids = {p.part_id for p in scene.parts if p.part_id not in target_set}
    if merged_id in remaining_ids:
        raise ValueError(f"merged_id {merged_id!r} collides with an existing part_id.")

    verts_list: list[NDArray[np.float64]] = []
    faces_list: list[NDArray[np.int64]] = []
    v_offset = 0
    for pid in unique_ids:
        p = part_map[pid]
        verts_list.append(p.vertices)
        faces_list.append(p.faces + v_offset)
        v_offset += int(p.vertices.shape[0])

    merged_v = np.vstack(verts_list).astype(np.float64, copy=True)
    merged_f = np.vstack(faces_list).astype(np.int64, copy=True)
    merged_v.setflags(write=False)
    merged_f.setflags(write=False)
    merged_part = RawPart(part_id=merged_id, vertices=merged_v, faces=merged_f)

    out_parts: list[RawPart] = []
    inserted = False
    for p in scene.parts:
        if p.part_id in target_set:
            if not inserted:
                out_parts.append(merged_part)
                inserted = True
            continue
        out_parts.append(p)
    return RawScene(parts=tuple(out_parts), source_format=scene.source_format)


def inject_floating_thin_frame(
    scene: RawScene,
    frame: RoomFrame,
    part_id: str = "p_float",
) -> RawScene:
    """Inject a 0.90x0.70x0.04 m hollow frame floating near room center (u=2.4, v=2.0, h=1.6 m).

    Stays > 1.0 m from every wall and floor in standard Room C to test Task 09 `unknown` handling.
    """
    if any(p.part_id == part_id for p in scene.parts):
        raise ValueError(f"part_id {part_id!r} already exists in scene.")
    floating = _hollow_frame_uvh(
        part_id=part_id,
        frame=frame,
        center_uvh=(2.4, 2.0, 1.6),
        width_u_m=0.90,
        height_h_m=0.70,
        thickness_v_m=0.04,
        border_m=0.08,
    )
    return RawScene(parts=(*scene.parts, floating), source_format=scene.source_format)


def build_narrow_room_scene(
    chair_part: RawPart,
    orig_frame: RoomFrame,
    *,
    net_width_m: float = 1.20,
) -> tuple[RawScene, dict[str, list[str]]]:
    """Construct a synthetic narrow room (D4-S4 / Plan §7) with chair at Position 1 (0.70, 1.62).

    Geometry (SI meters, local frame aligned with orig_frame):
      - net_width = net_width_m (default 1.20 m), net_depth = 4.00 m
      - wall_height = 3.00 m, wall_thickness = 0.20 m, floor_thickness = 0.12 m
      - left wall with 1.00 x 2.10 m floor-level door cutout at v in [0.45, 1.45]
      - solid back wall and right wall at u = net_width_m
    Returns (RawScene, roles_dict) with anonymous part_ids.
    """
    net_depth = 4.00
    wall_height = 3.00
    wall_thick = 0.20
    floor_thick = 0.12

    floor = _box_part_uvh("p01", orig_frame, 0.0, net_width_m, 0.0, net_depth, -floor_thick, 0.0)
    left_wall = _wall_with_door_cutout_uvh(
        "p02",
        orig_frame,
        u_outer=-wall_thick,
        u_inner=0.0,
        depth_v_m=net_depth,
        height_h_m=wall_height,
        door_v0_m=0.45,
        door_v1_m=1.45,
        door_h_m=2.10,
    )
    back_wall = _box_part_uvh(
        "p03",
        orig_frame,
        -wall_thick,
        net_width_m + wall_thick,
        net_depth,
        net_depth + wall_thick,
        0.0,
        wall_height,
    )
    right_wall = _box_part_uvh(
        "p04",
        orig_frame,
        net_width_m,
        net_width_m + wall_thick,
        0.0,
        net_depth,
        0.0,
        wall_height,
    )

    narrow_frame = build_room_frame(floor, [left_wall, back_wall, right_wall], orig_frame.up_axis)
    placed_chair = place_part_at_uv(chair_part, narrow_frame, 0.70, 1.62)
    chair_renamed = RawPart(
        part_id="p05",
        vertices=placed_chair.vertices,
        faces=placed_chair.faces,
    )

    scene = RawScene(
        parts=(floor, left_wall, back_wall, right_wall, chair_renamed),
        source_format="synthetic",
    )
    roles = {
        "floor": ["p01"],
        "wall": ["p02", "p03", "p04"],
        "chair": ["p05"],
    }
    return scene, roles


def rigid_transform_scene(
    scene: RawScene,
    yaw_deg: float,
    up_axis: ArrayLike,
    translation: ArrayLike = (0.0, 0.0, 0.0),
) -> RawScene:
    """Apply a rigid yaw rotation (degrees around up_axis) and 3D translation (meters) to scene."""
    up = np.asarray(up_axis, dtype=np.float64)
    up_norm = float(np.linalg.norm(up))
    if up_norm < 1e-12:
        raise ValueError("up_axis must be a non-zero 3D vector.")
    up = up / up_norm
    t_vec = np.asarray(translation, dtype=np.float64).reshape(3)
    rot_mat = Rotation.from_rotvec(np.deg2rad(float(yaw_deg)) * up).as_matrix()

    transformed: list[RawPart] = []
    for part in scene.parts:
        verts = np.array(part.vertices @ rot_mat.T + t_vec[None, :], dtype=np.float64)
        verts.setflags(write=False)
        transformed.append(RawPart(part_id=part.part_id, vertices=verts, faces=part.faces))
    return RawScene(parts=tuple(transformed), source_format=scene.source_format)
