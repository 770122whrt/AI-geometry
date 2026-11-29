"""Tests for D1-S5: room frame derivation, wall openings, and chair-to-door distances."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation

from aigeo.facts import SceneFacts
from aigeo.io import RawPart, RawScene
from aigeo.kernel import LEN_TOL, footprint_center_uv, project_mesh_footprint
from aigeo.spatial_map import (
    build_room_frame,
    detect_wall_openings,
    door_distance_m,
    load_roles_file,
    place_part_at_uv,
    resolve_roles,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEV_ROLES_PATH = REPO_ROOT / "inputs" / "dev_roles.json"


def _transform_scene(
    scene: RawScene,
    rot: Rotation,
    translation: NDArray[np.float64],
) -> RawScene:
    r_mat = rot.as_matrix()
    out = []
    for p in scene.parts:
        verts = (p.vertices @ r_mat.T + translation[None, :]).astype(np.float64)
        verts.setflags(write=False)
        out.append(RawPart(part_id=p.part_id, vertices=verts, faces=p.faces))
    return RawScene(parts=tuple(out), source_format=scene.source_format)


def test_d1_s5_room_frame_openings_and_door_distances(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    roles_map = load_roles_file(DEV_ROLES_PATH)
    resolved = resolve_roles(official_scene, roles_map)
    up = np.asarray(official_facts.up_axis, dtype=np.float64)

    floor = official_scene.get(resolved["floor"][0])
    walls = [official_scene.get(pid) for pid in resolved["wall"]]
    chair = official_scene.get(resolved["chair"][0])

    frame = build_room_frame(floor, walls, up)
    assert frame.frame_ambiguity is None
    assert abs(frame.net_width_m - 4.800) <= LEN_TOL
    assert abs(frame.net_depth_m - 4.000) <= LEN_TOL
    assert abs(frame.wall_height_m - 3.000) <= LEN_TOL
    assert frame.left_wall_id is not None
    assert frame.back_wall_id is not None
    assert frame.right_wall_id is not None
    assert frame.front_wall_id is None

    left_openings = detect_wall_openings(official_scene.get(frame.left_wall_id), "left", frame)
    back_openings = detect_wall_openings(official_scene.get(frame.back_wall_id), "back", frame)
    right_openings = detect_wall_openings(official_scene.get(frame.right_wall_id), "right", frame)

    assert len(left_openings) == 1
    door = left_openings[0]
    assert door.touches_floor is True
    assert abs(door.width_m - 1.000) <= LEN_TOL
    assert abs(door.height_m - 2.100) <= LEN_TOL
    assert abs(door.threshold_p0_uv[0] - 0.0) <= LEN_TOL
    assert abs(door.threshold_p1_uv[0] - 0.0) <= LEN_TOL
    assert abs(door.threshold_p0_uv[1] - 0.450) <= LEN_TOL
    assert abs(door.threshold_p1_uv[1] - 1.450) <= LEN_TOL

    assert len(back_openings) == 1
    win = back_openings[0]
    assert win.touches_floor is False
    assert abs(win.width_m - 1.400) <= LEN_TOL
    assert abs(win.height_m - 1.400) <= LEN_TOL
    assert abs(win.sill_height_m - 0.900) <= LEN_TOL

    assert len(right_openings) == 0

    # Original chair should match Position 1 (0.70, 1.62) and door distance 0.4700 m
    orig_fp = project_mesh_footprint(
        chair.vertices, chair.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    orig_u, orig_v = footprint_center_uv(orig_fp)
    assert abs(orig_u - 0.700) <= LEN_TOL
    assert abs(orig_v - 1.620) <= LEN_TOL
    assert abs(door_distance_m(chair, door, frame) - 0.4700) <= LEN_TOL

    # Positions 1, 2, 3 reference values from Plan §7: 0.4700 / 1.3700 / 1.1962 (±1 mm)
    pos1 = place_part_at_uv(chair, frame, 0.70, 1.62)
    pos2 = place_part_at_uv(chair, frame, 1.60, 1.62)
    pos3 = place_part_at_uv(chair, frame, 1.20, 2.40)

    d1 = door_distance_m(pos1, door, frame)
    d2 = door_distance_m(pos2, door, frame)
    d3 = door_distance_m(pos3, door, frame)

    assert abs(d1 - 0.4700) <= LEN_TOL, f"pos1={d1:.6f}"
    assert abs(d2 - 1.3700) <= LEN_TOL, f"pos2={d2:.6f}"
    assert abs(d3 - 1.1962) <= LEN_TOL, f"pos3={d3:.6f}"

    # Verify rigid transform invariance: 33 deg yaw + translation
    rot = Rotation.from_euler("y", 33.0, degrees=True)
    shifted = _transform_scene(official_scene, rot, np.array([12.5, -3.2, 7.8], dtype=np.float64))
    # Map same part_ids (preserved across rigid transform)
    floor_r = shifted.get(resolved["floor"][0])
    walls_r = [shifted.get(pid) for pid in resolved["wall"]]
    chair_r = shifted.get(resolved["chair"][0])
    up_r = rot.apply(up)
    frame_r = build_room_frame(floor_r, walls_r, up_r)
    assert frame_r.left_wall_id is not None
    door_r = detect_wall_openings(shifted.get(frame_r.left_wall_id), "left", frame_r)[0]
    assert math.isclose(door_distance_m(chair_r, door_r, frame_r), d1, abs_tol=1e-6)
    pos3_r = place_part_at_uv(chair_r, frame_r, 1.20, 2.40)
    assert math.isclose(door_distance_m(pos3_r, door_r, frame_r), d3, abs_tol=1e-6)
