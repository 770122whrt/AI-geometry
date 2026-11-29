"""Analytic unit tests for D2-S1: wall penetration, footprint containment, tri-state rules."""

from __future__ import annotations

import math

import numpy as np
import trimesh

from aigeo.io import RawPart
from aigeo.kernel import VOL_EPS
from aigeo.spatial_map import (
    build_room_frame,
    check_door_clearance,
    check_footprint_in_floor,
    check_furniture_count,
    check_wall_penetration,
)


def _box_part(
    part_id: str, extents: tuple[float, float, float], center: tuple[float, float, float]
) -> RawPart:
    mesh = trimesh.creation.box(extents=extents)
    mesh.apply_translation(center)
    verts = np.array(mesh.vertices, dtype=np.float64, copy=True)
    faces = np.array(mesh.faces, dtype=np.int64, copy=True)
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


def _make_analytic_room() -> tuple[RawPart, list[RawPart]]:
    # Floor: x in [0, 4], y in [-0.1, 0], z in [-3, 0] (u=+x, v=-z, up=+y)
    floor = _box_part("p_floor", (4.0, 0.1, 3.0), (2.0, -0.05, -1.5))
    left_wall = _box_part("p_left", (0.2, 2.5, 3.0), (-0.1, 1.25, -1.5))
    back_wall = _box_part("p_back", (4.4, 2.5, 0.2), (2.0, 1.25, -3.1))
    right_wall = _box_part("p_right", (0.2, 2.5, 3.0), (4.1, 1.25, -1.5))
    return floor, [left_wall, back_wall, right_wall]


def test_d2_s1_footprint_inside_and_5mm_overshoot() -> None:
    floor, walls = _make_analytic_room()
    up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    frame = build_room_frame(floor, walls, up)

    # Box 0.5 x 0.8 x 0.5 fully inside: u in [1.0, 1.5], v in [1.0, 1.5]
    inside_box = _box_part("p_chair", (0.5, 0.8, 0.5), (1.25, 0.4, -1.25))
    res_in = check_footprint_in_floor([inside_box], floor, frame)
    assert res_in.status == "pass"
    assert res_in.value == 0.0

    # Box overhanging front edge (v=0) by exact 5 mm: v in [-0.005, 0.495] -> z in [-0.495, 0.005]
    out_box = _box_part("p_chair", (0.5, 0.8, 0.5), (1.25, 0.4, -0.245))
    res_out = check_footprint_in_floor([out_box], floor, frame)
    assert res_out.status == "fail"
    assert isinstance(res_out.value, float)
    assert math.isclose(res_out.value, 0.005, abs_tol=1e-6)
    assert len(res_out.offenders) == 1


def test_d2_s1_wall_penetration_2mm_exceeds_vol_eps() -> None:
    floor, walls = _make_analytic_room()
    up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    frame = build_room_frame(floor, walls, up)

    # Disjoint box -> pass
    clear_box = _box_part("p_chair", (0.5, 0.8, 0.5), (1.25, 0.4, -1.25))
    res_clear = check_wall_penetration([clear_box], walls, frame)
    assert res_clear.status == "pass"
    assert res_clear.value == 0.0

    # Box pushed 2 mm into left wall (x <= 0): x in [-0.002, 0.498], height 0.8, depth 0.5
    # Exact overlap volume = 0.002 * 0.8 * 0.5 = 0.0008 m^3 >> VOL_EPS (1e-7)
    pen_box = _box_part("p_chair", (0.5, 0.8, 0.5), (0.248, 0.4, -1.25))
    res_pen = check_wall_penetration([pen_box], walls, frame)
    assert res_pen.status == "fail"
    assert isinstance(res_pen.value, float)
    assert res_pen.value > VOL_EPS
    assert math.isclose(res_pen.value, 0.0008, abs_tol=1e-5)
    assert res_pen.method == "aabb_disjoint,manifold3d" or "manifold3d" in res_pen.method


def test_d2_s1_tri_state_insufficient_info_and_furniture_count() -> None:
    assert check_furniture_count([], min_count=1).status == "fail"
    assert check_footprint_in_floor([], None, None).status == "insufficient_info"
    assert check_door_clearance([], [], None).status == "insufficient_info"
    assert check_wall_penetration([], []).status == "insufficient_info"
