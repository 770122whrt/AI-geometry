"""Analytic ground-truth unit tests for kernel footprint and distance operators."""

from __future__ import annotations

import math

import numpy as np
import trimesh

from aigeo.kernel import (
    LEN_TOL,
    footprint_aabb_uv,
    footprint_center_uv,
    mesh_surface_distance,
    points_to_mesh_distance,
    polygon_to_segment_distance_2d,
    project_mesh_footprint,
)


def test_footprint_projection_and_segment_distance_analytic() -> None:
    # Box of size (0.46, 0.90, 0.50) placed so its (u, v) footprint is [0.47, 0.93] x [1.37, 1.87]
    box = trimesh.creation.box(extents=(0.46, 0.90, 0.50))
    box.apply_translation((0.70, 0.45, -1.62))

    origin = np.array([0.0, 0.0, 0.0], dtype=np.float64)
    u_axis = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    v_axis = np.array([0.0, 0.0, -1.0], dtype=np.float64)

    fp = project_mesh_footprint(
        np.asarray(box.vertices, dtype=np.float64),
        np.asarray(box.faces, dtype=np.int64),
        origin,
        u_axis,
        v_axis,
    )
    assert math.isclose(fp.area, 0.46 * 0.50, abs_tol=1e-6)
    u_min, v_min, u_max, v_max = footprint_aabb_uv(fp)
    assert math.isclose(u_min, 0.47, abs_tol=1e-6)
    assert math.isclose(u_max, 0.93, abs_tol=1e-6)
    assert math.isclose(v_min, 1.37, abs_tol=1e-6)
    assert math.isclose(v_max, 1.87, abs_tol=1e-6)

    uc, vc = footprint_center_uv(fp)
    assert math.isclose(uc, 0.70, abs_tol=1e-6)
    assert math.isclose(vc, 1.62, abs_tol=1e-6)

    # Door threshold segment at u=0, v in [0.45, 1.45] -> overlapping v, distance = 0.47
    d1 = polygon_to_segment_distance_2d(fp, (0.0, 0.45), (0.0, 1.45))
    assert math.isclose(d1, 0.47, abs_tol=1e-6)

    # Shift to position 3: center (1.20, 2.40) -> u in [0.97, 1.43], v in [2.15, 2.65]
    # Closest corner is (0.97, 2.15) to (0.0, 1.45): hypot(0.97, 0.70) = 1.196202...
    box3 = trimesh.creation.box(extents=(0.46, 0.90, 0.50))
    box3.apply_translation((1.20, 0.45, -2.40))
    fp3 = project_mesh_footprint(
        np.asarray(box3.vertices, dtype=np.float64),
        np.asarray(box3.faces, dtype=np.int64),
        origin,
        u_axis,
        v_axis,
    )
    d3 = polygon_to_segment_distance_2d(fp3, (0.0, 0.45), (0.0, 1.45))
    assert math.isclose(d3, math.hypot(0.97, 0.70), abs_tol=1e-6)


def test_mesh_surface_distance_analytic() -> None:
    # Two 1x1x1 cubes separated by exact gap 0.35 m along an oblique direction
    c1 = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    c2 = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    c2.apply_translation((1.35, 0.0, 0.0))

    d = mesh_surface_distance(
        np.asarray(c1.vertices, dtype=np.float64),
        np.asarray(c1.faces, dtype=np.int64),
        np.asarray(c2.vertices, dtype=np.float64),
        np.asarray(c2.faces, dtype=np.int64),
    )
    assert abs(d - 0.35) < LEN_TOL

    # Point above the center of a large quad face (vertices are far away, face distance is exact)
    pts = np.array([[0.0, 0.8, 0.0]], dtype=np.float64)
    d_pt = points_to_mesh_distance(
        pts,
        np.asarray(c1.vertices, dtype=np.float64),
        np.asarray(c1.faces, dtype=np.int64),
    )
    assert math.isclose(float(d_pt[0]), 0.3, abs_tol=1e-9)
