"""Unit tests for polynomial-time rigid feature registration and contact topology classifier."""

from __future__ import annotations

import math
import time

import manifold3d as m3d
import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation

from aigeo.facts import SceneFacts
from aigeo.facts.registration import (
    classify_contact_topology,
    extract_protruding_features,
    extract_recessed_features,
    solve_feature_registration,
)
from aigeo.io import RawPart, RawScene
from aigeo.kernel import VOL_EPS

Z_UP: NDArray[np.float64] = np.array([0.0, 0.0, 1.0], dtype=np.float64)


# ---------------------------------------------------------------------------
# Synthetic Watertight CSG Builders (Z-up)
# ---------------------------------------------------------------------------


def _manifold_to_raw_part(manifold: m3d.Manifold, part_id: str) -> RawPart:
    mesh = manifold.to_mesh()
    verts = np.array(mesh.vert_properties[:, :3], dtype=np.float64, copy=True)
    faces = np.array(mesh.tri_verts, dtype=np.int64, copy=True)
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


def _make_box_part(
    part_id: str,
    lo: tuple[float, float, float],
    hi: tuple[float, float, float],
) -> RawPart:
    size = [hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]]
    box = m3d.Manifold.cube(size, center=False).translate(list(lo))
    return _manifold_to_raw_part(box, part_id)


def _build_recessed_host(
    part_id: str,
    sockets: list[tuple[float, float, float, float, float]],
    *,
    host_size: tuple[float, float, float] = (3.0, 3.0, 0.40),
) -> RawPart:
    """Create a watertight Z-up host block spanning z in [0, host_h] with recessed sockets.

    Each socket spec is (cx, cy, width_x, width_y, depth_m).
    """
    wx, wy, hz = host_size
    host = m3d.Manifold.cube([wx, wy, hz], center=False).translate([-0.5 * wx, -0.5 * wy, 0.0])
    for cx, cy, sx, sy, depth in sockets:
        cavity = m3d.Manifold.cube([sx, sy, depth + 0.05], center=False).translate(
            [cx - 0.5 * sx, cy - 0.5 * sy, hz - depth]
        )
        host = host - cavity
    return _manifold_to_raw_part(host, part_id)


def _build_protruding_part(
    part_id: str,
    pins: list[tuple[float, float, float, float, float]],
    *,
    bearing_z: float = 0.40,
    plate_size: tuple[float, float, float] = (2.4, 2.4, 0.25),
    applied_yaw_deg: float = 0.0,
    shift_xyz: tuple[float, float, float] = (0.0, 0.0, 0.50),
) -> RawPart:
    """Create a watertight Z-up moving plate with downward pins, then displace & yaw it.

    Starting from aligned docked pose (bearing face at z=bearing_z, pivot at (0, 0, bearing_z)),
    translates by shift_xyz and rotates around the shifted pivot by applied_yaw_deg.
    Therefore exact registration back to docked pose requires:
      yaw_angle_deg == -applied_yaw_deg (wrapped to (-180, 180]),
      horizontal_translation == (-shift_x, -shift_y, 0),
      vertical_descent == shift_z (when starting above host).
    """
    px, py, pz = plate_size
    body = m3d.Manifold.cube([px, py, pz], center=False).translate(
        [-0.5 * px, -0.5 * py, bearing_z]
    )
    for cx, cy, sx, sy, length in pins:
        pin = m3d.Manifold.cube([sx, sy, length + 0.01], center=False).translate(
            [cx - 0.5 * sx, cy - 0.5 * sy, bearing_z - length]
        )
        body = body + pin

    part = _manifold_to_raw_part(body, part_id)
    shift = np.asarray(shift_xyz, dtype=np.float64)
    shifted_verts = part.vertices + shift[None, :]
    pivot_start = np.array([shift[0], shift[1], bearing_z + shift[2]], dtype=np.float64)
    rot = Rotation.from_rotvec(np.deg2rad(applied_yaw_deg) * Z_UP).as_matrix()
    final_verts = np.array(
        (shifted_verts - pivot_start[None, :]) @ rot.T + pivot_start[None, :],
        dtype=np.float64,
    )
    final_verts.setflags(write=False)
    return RawPart(part_id=part_id, vertices=final_verts, faces=part.faces)


def _angle_diff_deg(a: float, b: float) -> float:
    return abs(((a - b + 180.0) % 360.0) - 180.0)


# ---------------------------------------------------------------------------
# 1. Official Model B Rocket + Launchpad
# ---------------------------------------------------------------------------


def test_official_model_b_registration(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    """Verify exact Model B rocket-to-launchpad registration via polynomial solver."""
    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    # Locate Model B rocket and launchpad purely from generalized feature extractors
    rocket_part: RawPart | None = None
    pad_part: RawPart | None = None
    for group in official_facts.groups:
        if len(group.part_ids) != 2:
            continue
        p0 = official_scene.get(group.part_ids[0])
        p1 = official_scene.get(group.part_ids[1])
        if extract_recessed_features(p0, up) and extract_protruding_features(p1, up):
            pad_part, rocket_part = p0, p1
            break
        if extract_recessed_features(p1, up) and extract_protruding_features(p0, up):
            pad_part, rocket_part = p1, p0
            break

    assert rocket_part is not None and pad_part is not None

    res = solve_feature_registration(rocket_part, pad_part, up, verify_3d=True)
    assert res.feasible is True
    assert res.failure_reason is None
    assert res.algorithm == "polynomial_anchor_pruning"
    assert res.n_pins == 3
    assert res.n_sockets == 3
    assert res.valid_count == 1
    assert res.selected is not None
    assert res.yaw_angle_deg is not None
    assert res.horizontal_distance_m is not None
    assert res.vertical_descent_m is not None
    assert res.selected.intersection_vol_m3 is not None

    assert abs(res.yaw_angle_deg - 40.0) < 0.05
    assert abs(res.horizontal_distance_m - 0.6964) < 0.002
    assert abs(res.vertical_descent_m - 0.9000) < 0.002
    for clr in res.selected.radial_clearances_m:
        assert abs(clr - 0.004) < 0.0005
    assert res.selected.intersection_vol_m3 <= VOL_EPS

    payload = res.to_dict()
    assert payload["feasible"] is True
    assert payload["valid_count"] == 1
    assert len(payload["pin_socket_pairs"]) == 3


# ---------------------------------------------------------------------------
# 2. Synthetic N=4 Asymmetric Pins + Sockets (+117 deg) & N=1 Single Pin
# ---------------------------------------------------------------------------


def test_synthetic_n4_asymmetric_registration() -> None:
    """Recover exact +117 deg yaw and horizontal shift for synthetic N=4 assembly in < 1s."""
    clr = 0.006
    pin_specs = [
        (-0.75, -0.55, 0.14, 0.08, 0.12),
        (0.65, -0.60, 0.11, 0.11, 0.14),
        (0.50, 0.70, 0.16, 0.09, 0.10),
        (-0.40, 0.35, 0.09, 0.07, 0.15),
    ]
    sock_specs = [
        (cx, cy, sx + 2.0 * clr, sy + 2.0 * clr, length + 0.03)
        for cx, cy, sx, sy, length in pin_specs
    ]

    host = _build_recessed_host("host_n4", sock_specs)
    # Apply -117 deg to moving part so registering it back recovers +117 deg
    shift = (0.45, -0.32, 0.65)
    moving = _build_protruding_part(
        "moving_n4",
        pin_specs,
        applied_yaw_deg=-117.0,
        shift_xyz=shift,
    )

    t0 = time.perf_counter()
    res = solve_feature_registration(moving, host, Z_UP, verify_3d=True)
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.0, f"N=4 registration took too long: {elapsed:.3f}s"
    assert res.feasible is True
    assert res.valid_count == 1
    assert res.n_pins == 4
    assert res.n_sockets == 4
    assert res.selected is not None
    assert res.yaw_angle_deg is not None
    assert res.horizontal_translation_m is not None
    assert res.horizontal_distance_m is not None
    assert res.vertical_descent_m is not None
    assert res.selected.intersection_vol_m3 is not None

    assert _angle_diff_deg(res.yaw_angle_deg, 117.0) < 0.05
    expected_horiz = np.array([-shift[0], -shift[1], 0.0], dtype=np.float64)
    assert float(np.linalg.norm(res.horizontal_translation_m - expected_horiz)) < 1e-3
    assert abs(res.horizontal_distance_m - math.hypot(shift[0], shift[1])) < 1e-3
    assert abs(res.vertical_descent_m - shift[2]) < 1e-3
    assert res.selected.intersection_vol_m3 <= VOL_EPS
    for rc in res.selected.radial_clearances_m:
        assert abs(rc - clr) < 1e-3


def test_synthetic_n1_single_pin_registration() -> None:
    """Verify N=1 special-case MRR orientation alignment."""
    clr = 0.005
    pin_specs = [(0.10, -0.15, 0.24, 0.10, 0.12)]
    sock_specs = [(0.10, -0.15, 0.24 + 2 * clr, 0.10 + 2 * clr, 0.15)]

    host = _build_recessed_host("host_n1", sock_specs, host_size=(1.5, 1.5, 0.30))
    moving = _build_protruding_part(
        "moving_n1",
        pin_specs,
        bearing_z=0.30,
        plate_size=(1.0, 1.0, 0.20),
        applied_yaw_deg=-52.0,
        shift_xyz=(0.25, 0.18, 0.40),
    )

    res = solve_feature_registration(moving, host, Z_UP, verify_3d=True)
    assert res.feasible is True
    assert res.n_pins == 1
    assert res.n_sockets == 1
    assert res.selected is not None
    assert res.yaw_angle_deg is not None
    # Rectangle has 180-deg rotational symmetry
    assert (
        _angle_diff_deg(res.yaw_angle_deg, 52.0) < 0.1
        or _angle_diff_deg(res.yaw_angle_deg, -128.0) < 0.1
    )
    assert res.selected.intersection_vol_m3 is not None
    assert res.selected.intersection_vol_m3 <= VOL_EPS


# ---------------------------------------------------------------------------
# 3. Synthetic N=8 Asymmetric Pins + Sockets (-63 deg) — Polynomial Speed
# ---------------------------------------------------------------------------


def test_synthetic_n8_asymmetric_polynomial_pruning() -> None:
    """Recover exact -63 deg yaw & shift for N=8 (8!=40,320) in < 1s with <= 10 evaluations."""
    clr = 0.005
    # 8 asymmetric pin positions with mixed sizes (several identical to test distance pruning)
    pin_specs = [
        (-1.10, -0.95, 0.14, 0.10, 0.12),
        (-0.45, -1.05, 0.10, 0.10, 0.12),
        (0.35, -0.85, 0.10, 0.10, 0.12),
        (1.05, -0.50, 0.12, 0.08, 0.12),
        (0.90, 0.30, 0.10, 0.10, 0.12),
        (0.60, 1.00, 0.15, 0.09, 0.12),
        (-0.20, 0.80, 0.10, 0.10, 0.12),
        (-0.95, 0.45, 0.11, 0.09, 0.12),
    ]
    sock_specs = [
        (cx, cy, sx + 2.0 * clr, sy + 2.0 * clr, length + 0.03)
        for cx, cy, sx, sy, length in pin_specs
    ]

    host = _build_recessed_host("host_n8", sock_specs, host_size=(3.2, 3.2, 0.40))
    shift = (-0.52, 0.38, 0.55)
    # Apply +63 deg to moving part so registering it back recovers -63 deg
    moving = _build_protruding_part(
        "moving_n8",
        pin_specs,
        bearing_z=0.40,
        plate_size=(2.8, 2.8, 0.25),
        applied_yaw_deg=63.0,
        shift_xyz=shift,
    )

    t0 = time.perf_counter()
    res = solve_feature_registration(moving, host, Z_UP, verify_3d=True)
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.0, f"N=8 registration took too long: {elapsed:.3f}s"
    assert res.feasible is True
    assert res.n_pins == 8
    assert res.n_sockets == 8
    assert res.valid_count == 1
    assert res.unique_assignments_evaluated <= 10, (
        f"Expected polynomial pruning (<= 10 assignments), got {res.unique_assignments_evaluated}"
    )
    assert res.selected is not None
    assert res.yaw_angle_deg is not None
    assert res.horizontal_translation_m is not None
    assert res.vertical_descent_m is not None
    assert res.selected.intersection_vol_m3 is not None

    assert _angle_diff_deg(res.yaw_angle_deg, -63.0) < 0.05
    expected_horiz = np.array([-shift[0], -shift[1], 0.0], dtype=np.float64)
    assert float(np.linalg.norm(res.horizontal_translation_m - expected_horiz)) < 1e-3
    assert abs(res.vertical_descent_m - shift[2]) < 1e-3
    assert res.selected.intersection_vol_m3 <= VOL_EPS


# ---------------------------------------------------------------------------
# 4. Synthetic Infeasible Cases (Early Pruning & Exact Diagnostics)
# ---------------------------------------------------------------------------


def test_infeasible_oversized_pin_immediate_rejection() -> None:
    """Oversized pin wider than every socket fails immediately in Stage 0."""
    sock_specs = [
        (-0.6, -0.5, 0.12, 0.12, 0.15),
        (0.6, -0.4, 0.12, 0.12, 0.15),
        (0.1, 0.6, 0.12, 0.12, 0.15),
    ]
    pin_specs = [
        (-0.6, -0.5, 0.22, 0.22, 0.12),  # Oversized!
        (0.6, -0.4, 0.10, 0.10, 0.12),
        (0.1, 0.6, 0.10, 0.10, 0.12),
    ]
    host = _build_recessed_host("host_over", sock_specs)
    moving = _build_protruding_part("moving_over", pin_specs, applied_yaw_deg=25.0)

    res = solve_feature_registration(moving, host, Z_UP, verify_3d=True)
    assert res.feasible is False
    assert res.failure_reason is not None
    assert "no_compatible_socket_for_" in res.failure_reason
    assert res.unique_assignments_evaluated == 0
    assert res.anchor_pairs_tested == 0
    assert "offending_pin" in res.diagnostics


def test_infeasible_shifted_socket_pruned_early() -> None:
    """Breaking rigid pairwise distance prunes infeasible layout in Stage 1/2."""
    pin_specs = [
        (-0.75, -0.55, 0.10, 0.10, 0.12),
        (0.65, -0.60, 0.10, 0.10, 0.12),
        (0.50, 0.70, 0.10, 0.10, 0.12),
        (-0.40, 0.35, 0.10, 0.10, 0.12),
    ]
    # Shift one socket by +0.35 m so no rigid 2D transform can match all 4
    sock_specs = [
        (-0.75, -0.55, 0.11, 0.11, 0.15),
        (0.65, -0.60, 0.11, 0.11, 0.15),
        (0.50, 0.70, 0.11, 0.11, 0.15),
        (-0.05, 0.35, 0.11, 0.11, 0.15),  # shifted +0.35 m in X
    ]
    host = _build_recessed_host("host_shifted", sock_specs)
    moving = _build_protruding_part("moving_shifted", pin_specs, applied_yaw_deg=41.0)

    res = solve_feature_registration(moving, host, Z_UP, verify_3d=True)
    assert res.feasible is False
    assert res.valid_count == 0
    assert (res.distance_pruned > 0) or (res.propagation_rejected > 0)


def test_infeasible_shallow_sockets_immediate_rejection() -> None:
    """Pin longer than every socket depth fails immediately in Stage 0."""
    pin_specs = [
        (-0.6, -0.5, 0.10, 0.10, 0.18),  # deeper than all 0.08 m sockets
        (0.6, -0.4, 0.10, 0.10, 0.06),
        (0.1, 0.6, 0.10, 0.10, 0.06),
    ]
    sock_specs = [
        (-0.6, -0.5, 0.12, 0.12, 0.08),
        (0.6, -0.4, 0.12, 0.12, 0.08),
        (0.1, 0.6, 0.12, 0.12, 0.08),
    ]
    host = _build_recessed_host("host_shallow", sock_specs)
    moving = _build_protruding_part("moving_shallow", pin_specs, applied_yaw_deg=-15.0)

    res = solve_feature_registration(moving, host, Z_UP, verify_3d=True)
    assert res.feasible is False
    assert res.failure_reason is not None
    assert "no_compatible_socket_for_" in res.failure_reason
    assert res.unique_assignments_evaluated == 0


def test_infeasible_fewer_sockets_than_pins() -> None:
    """N=4 pins with M=3 sockets fails immediately with insufficient_target_features."""
    pin_specs = [
        (-0.7, -0.5, 0.10, 0.10, 0.10),
        (0.6, -0.5, 0.10, 0.10, 0.10),
        (0.5, 0.6, 0.10, 0.10, 0.10),
        (-0.4, 0.5, 0.10, 0.10, 0.10),
    ]
    sock_specs = [
        (-0.7, -0.5, 0.12, 0.12, 0.15),
        (0.6, -0.5, 0.12, 0.12, 0.15),
        (0.5, 0.6, 0.12, 0.12, 0.15),
    ]
    host = _build_recessed_host("host_m3", sock_specs)
    moving = _build_protruding_part("moving_n4_short", pin_specs)

    res = solve_feature_registration(moving, host, Z_UP, verify_3d=True)
    assert res.feasible is False
    assert res.failure_reason == "insufficient_target_features"
    assert res.n_pins == 4
    assert res.n_sockets == 3
    assert res.unique_assignments_evaluated == 0


# ---------------------------------------------------------------------------
# 5. Contact Topology Classifier Unit Tests
# ---------------------------------------------------------------------------


def test_classify_contact_topology_all_four_regimes() -> None:
    """Verify solid_overlap, face_contact, edge_or_point_contact (edge & point), and separated."""
    cube_a = _make_box_part("cube_a", (0.0, 0.0, 0.0), (1.0, 1.0, 1.0))

    # 1. Solid overlap: half-overlapping cube (volume == 0.5 m^3)
    cube_overlap = _make_box_part("cube_overlap", (0.5, 0.0, 0.0), (1.5, 1.0, 1.0))
    f_ov = classify_contact_topology(cube_a, cube_overlap)
    assert f_ov.contact_type == "solid_overlap"
    assert f_ov.solid_overlap is True
    assert abs(f_ov.solid_overlap_volume_m3 - 0.5) < 1e-4
    assert f_ov.face_contact is False
    assert f_ov.edge_or_point_contact is False

    # 2. Face contact: flush coplanar opposing face (contact area == 1.0 m^2)
    cube_face = _make_box_part("cube_face", (1.0, 0.0, 0.0), (2.0, 1.0, 1.0))
    f_fc = classify_contact_topology(cube_a, cube_face)
    assert f_fc.contact_type == "face_contact"
    assert f_fc.solid_overlap is False
    assert f_fc.face_contact is True
    assert abs(f_fc.contact_area_m2 - 1.0) < 1e-4
    assert f_fc.coplanar_face_pair_count >= 1
    assert f_fc.edge_or_point_contact is False

    # 3a. Edge-only contact: cubes share line segment (x=1, y=1, z in [0, 1])
    cube_edge = _make_box_part("cube_edge", (1.0, 1.0, 0.0), (2.0, 2.0, 1.0))
    f_edge = classify_contact_topology(cube_a, cube_edge)
    assert f_edge.contact_type == "edge_or_point_contact"
    assert f_edge.solid_overlap is False
    assert f_edge.face_contact is False
    assert f_edge.contact_area_m2 == 0.0
    assert f_edge.edge_or_point_contact is True
    assert f_edge.surface_distance_m <= 1e-3

    # 3b. Point/vertex-only contact: cubes share single corner (1, 1, 1)
    cube_pt = _make_box_part("cube_pt", (1.0, 1.0, 1.0), (2.0, 2.0, 2.0))
    f_pt = classify_contact_topology(cube_a, cube_pt)
    assert f_pt.contact_type == "edge_or_point_contact"
    assert f_pt.solid_overlap is False
    assert f_pt.face_contact is False
    assert f_pt.contact_area_m2 == 0.0
    assert f_pt.edge_or_point_contact is True
    assert f_pt.surface_distance_m <= 1e-3

    # 4. Separated: 0.5 m clear gap
    cube_sep = _make_box_part("cube_sep", (1.5, 0.0, 0.0), (2.5, 1.0, 1.0))
    f_sep = classify_contact_topology(cube_a, cube_sep)
    assert f_sep.contact_type == "separated"
    assert f_sep.solid_overlap is False
    assert f_sep.face_contact is False
    assert f_sep.edge_or_point_contact is False
    assert abs(f_sep.surface_distance_m - 0.5) < 1e-4

    d = f_fc.to_dict()
    assert d["contact_type"] == "face_contact"
    assert abs(d["contact_area_m2"] - 1.0) < 1e-4
