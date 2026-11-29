"""Task 10 tests: Model B asymmetric 3-pin docking, replay parity, and pose/axis generalization."""

from __future__ import annotations

import ast
import inspect
import math
from pathlib import Path

import numpy as np

from aigeo.facts import extract_scene_facts
from aigeo.io import RawPart, RawScene
from aigeo.kernel import LEN_TOL, VOL_EPS
from aigeo.spatial_map import rotate_part_around_axis
from aigeo.tasks import t10 as t10_mod
from aigeo.tasks.t10 import (
    extract_pad_sockets,
    extract_rocket_pins,
    find_model_b_parts,
    run_t10,
    solve_pin_socket_registration,
)


def test_t10_standard_and_replay(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """Standard Model B docking: unique 3-pin match, 0-collision descent, reload, and replay."""
    std_dir = tmp_path / "t10_std"
    rec = run_t10(
        scene=official_scene,
        out_dir=std_dir,
        variant="standard",
        seed=42,
    )
    assert rec["passed_acceptance"] is True
    assert rec["failure_reason"] == ""
    assert (std_dir / "facts.json").exists()
    assert (std_dir / "trace.jsonl").exists()
    assert (std_dir / "report.md").exists()
    assert (std_dir / "result.json").exists()
    assert (std_dir / "rocket_docked.glb").exists()
    assert (std_dir / "rocket_launchpad_docked.glb").exists()

    reg = rec["registration"]
    assert rec["feasible"] is True
    assert reg["feasible"] is True
    assert reg["algorithm"] == "polynomial_anchor_pruning"
    assert 1 <= reg["unique_assignments_evaluated"] < 6
    assert reg["total_bijections_evaluated"] == reg["unique_assignments_evaluated"]
    assert reg["anchor_pairs_tested"] >= 1
    assert reg["valid_bijection_count"] == 1
    assert reg["valid_count"] == 1
    assert math.isclose(reg["yaw_angle_deg"], 40.0, abs_tol=0.05)
    assert math.isclose(reg["horizontal_distance_m"], math.hypot(0.65, 0.25), abs_tol=2e-3)
    assert math.isclose(reg["vertical_descent_m"], 0.900, abs_tol=LEN_TOL)
    assert reg["centroid_rms_m"] <= 1e-4
    assert len(reg["selected_mapping"]) == 3
    for pair in reg["selected_mapping"]:
        assert pair["radial_clearance_m"] >= 0.003
        assert pair["tip_bottom_clearance_m"] >= 0.025

    p1 = rec["phase1"]
    assert p1["collision_free"] is True
    assert p1["strictly_above_pad"] is True
    assert p1["clearance_above_pad_m"] > 0.40

    p2 = rec["phase2"]
    assert p2["steps_checked"] >= 41
    assert p2["collision_steps"] == 0
    assert p2["max_intersection_vol_m3"] <= VOL_EPS
    assert p2["full_descent_collision_free"] is True
    assert p2["bearing_gap_m"] <= LEN_TOL
    assert p2["bearing_contact_ok"] is True
    assert p2["all_docked_pins_inside"] is True
    assert p2["min_radial_clearance_m"] >= 0.003
    assert p2["min_tip_bottom_clearance_m"] >= 0.025
    assert p2["rigid_invariance_ok"] is True
    assert p2["pad_max_vertex_disp_m"] == 0.0

    exp = rec["exports"]
    assert exp["rocket_reload_ok"] is True
    assert exp["assembly_reload_ok"] is True
    assert exp["rocket_reloaded"]["watertight"] is True
    assert exp["rocket_reloaded"]["boundary_edges"] == 0
    assert exp["rocket_reloaded"]["duplicate_faces"] == 0
    assert exp["assembly_reloaded"]["watertight"] is True
    assert exp["assembly_reloaded"]["boundary_edges"] == 0
    assert exp["assembly_reloaded"]["duplicate_faces"] == 0

    assert rec["provenance"]["checked_refs"] > 0
    assert rec["provenance"]["checked_numbers"] > 0

    # Replay parity check
    rep = run_t10(
        scene=official_scene,
        out_dir=tmp_path / "t10_replay",
        variant="standard",
        seed=42,
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True
    assert rep["mode"] == "replay"
    assert rep["registration"]["yaw_angle_deg"] == reg["yaw_angle_deg"]
    assert rep["phase2"]["bearing_gap_m"] == p2["bearing_gap_m"]


def test_t10_generalization_arbitrary_yaw_and_offset(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """Perturb rocket by +73 deg yaw and (+2.5, +1.0, -1.8) offset; solver must still dock."""
    facts = extract_scene_facts(official_scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    rocket_id, pad_id = find_model_b_parts(official_scene, facts)

    orig_rocket = official_scene.get(rocket_id)
    pivot = orig_rocket.vertices.mean(axis=0)
    extra_yaw_deg = 73.0
    extra_offset = np.array([2.5, 1.0, -1.8], dtype=np.float64)

    rot_rkt = rotate_part_around_axis(orig_rocket, pivot, up, extra_yaw_deg)
    moved_verts = np.array(rot_rkt.vertices + extra_offset[None, :], dtype=np.float64, copy=True)
    moved_verts.setflags(write=False)
    perturbed_rocket = RawPart(part_id=rocket_id, vertices=moved_verts, faces=orig_rocket.faces)

    perturbed_parts = tuple(
        perturbed_rocket if p.part_id == rocket_id else p for p in official_scene.parts
    )
    perturbed_scene = RawScene(parts=perturbed_parts, source_format=official_scene.source_format)

    rec = run_t10(
        scene=perturbed_scene,
        out_dir=tmp_path / "t10_perturbed",
        variant="perturbed_yaw73_offset",
        seed=42,
    )
    assert rec["passed_acceptance"] is True
    assert rec["rocket_id"] == rocket_id
    assert rec["pad_id"] == pad_id

    reg = rec["registration"]
    assert reg["valid_bijection_count"] == 1
    # Original required yaw (+40 deg) minus extra +73 deg yaw -> -33 deg
    assert math.isclose(reg["yaw_angle_deg"], 40.0 - extra_yaw_deg, abs_tol=0.1)
    # Original descent (0.9 m) + vertical offset (+1.0 m along +up) -> 1.9 m
    expected_descent = 0.9 + float(extra_offset @ up)
    assert math.isclose(reg["vertical_descent_m"], expected_descent, abs_tol=LEN_TOL)

    p2 = rec["phase2"]
    assert p2["collision_steps"] == 0
    assert p2["full_descent_collision_free"] is True
    assert p2["bearing_gap_m"] <= LEN_TOL
    assert p2["all_docked_pins_inside"] is True
    assert p2["min_radial_clearance_m"] >= 0.003
    assert p2["rigid_invariance_ok"] is True
    assert rec["exports"]["rocket_reload_ok"] is True
    assert rec["exports"]["assembly_reload_ok"] is True


def test_t10_generalization_z_up_frame(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """Rotate isolated Model B into Z-up orientation + extra rocket yaw/offset and verify."""
    facts = extract_scene_facts(official_scene)
    rocket_id, pad_id = find_model_b_parts(official_scene, facts)
    orig_rocket = official_scene.get(rocket_id)
    orig_pad = official_scene.get(pad_id)

    # Rotate whole Model B +90 deg around X so Y-up becomes Z-up: (x, y, z) -> (x, -z, y)
    r_zup = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    z_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)

    pad_v = np.array(orig_pad.vertices @ r_zup.T, dtype=np.float64, copy=True)
    pad_v.setflags(write=False)
    pad_z = RawPart(part_id="m_pad", vertices=pad_v, faces=orig_pad.faces)

    rkt_v0 = np.array(orig_rocket.vertices @ r_zup.T, dtype=np.float64, copy=True)
    rkt_v0.setflags(write=False)
    rkt_z0 = RawPart(part_id="m_rkt", vertices=rkt_v0, faces=orig_rocket.faces)

    # Also apply extra -115 deg yaw around Z-up and 3D offset (-1.4, +2.2, +0.6)
    rkt_rot = rotate_part_around_axis(rkt_z0, rkt_z0.vertices.mean(axis=0), z_up, -115.0)
    rkt_v = np.array(
        rkt_rot.vertices + np.array([-1.4, 2.2, 0.6])[None, :], dtype=np.float64, copy=True
    )
    rkt_v.setflags(write=False)
    rkt_z = RawPart(part_id="m_rkt", vertices=rkt_v, faces=orig_rocket.faces)

    z_scene = RawScene(parts=(rkt_z, pad_z), source_format="glb")
    rec = run_t10(
        scene=z_scene,
        out_dir=tmp_path / "t10_zup",
        variant="z_up_rotated",
        seed=42,
    )
    assert rec["passed_acceptance"] is True
    assert rec["rocket_id"] == "m_rkt"
    assert rec["pad_id"] == "m_pad"
    # +40 deg minus (-115 deg) = +155 deg
    assert math.isclose(rec["registration"]["yaw_angle_deg"], 155.0, abs_tol=0.1)
    assert math.isclose(rec["registration"]["vertical_descent_m"], 1.500, abs_tol=LEN_TOL)
    assert rec["phase2"]["collision_steps"] == 0
    assert rec["phase2"]["all_docked_pins_inside"] is True
    assert rec["phase2"]["bearing_gap_m"] <= LEN_TOL
    assert rec["exports"]["rocket_reload_ok"] is True
    assert rec["exports"]["assembly_reload_ok"] is True


def test_t10_no_permutations_and_infeasible_docking_returns_cleanly(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """Confirm itertools.permutations is removed from t10 and infeasible docking returns cleanly."""
    src = inspect.getsource(t10_mod)
    assert "itertools.permutations" not in src
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name != "itertools", "t10.py must not import itertools"
        elif isinstance(node, ast.ImportFrom):
            assert node.module != "itertools", "t10.py must not import from itertools"
        elif isinstance(node, ast.Attribute):
            assert node.attr != "permutations", "t10.py must not call permutations"

    # Build an infeasible Model B pair by uniformly scaling the rocket 1.35x so its pins exceed
    # every socket and pairwise distances no longer match any rigid transform.
    facts = extract_scene_facts(official_scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    rocket_id, pad_id = find_model_b_parts(official_scene, facts)
    orig_rocket = official_scene.get(rocket_id)
    orig_pad = official_scene.get(pad_id)

    centroid = orig_rocket.vertices.mean(axis=0)
    scaled_verts = np.array(
        (orig_rocket.vertices - centroid[None, :]) * 1.35 + centroid[None, :],
        dtype=np.float64,
        copy=True,
    )
    scaled_verts.setflags(write=False)
    oversized_rocket = RawPart(part_id="m_rkt_over", vertices=scaled_verts, faces=orig_rocket.faces)
    pad_copy = RawPart(part_id="m_pad_fixed", vertices=orig_pad.vertices, faces=orig_pad.faces)

    rkt_feat = extract_rocket_pins(oversized_rocket, up)
    pad_feat = extract_pad_sockets(pad_copy, up)
    assert rkt_feat is not None and pad_feat is not None

    sol = solve_pin_socket_registration(oversized_rocket, pad_copy, rkt_feat, pad_feat, up)
    assert sol.feasible is False
    assert sol.algorithm == "polynomial_anchor_pruning"
    assert sol.failure_reason is not None and len(sol.failure_reason) > 0
    assert sol.selected is None
    assert sol.valid_count == 0

    infeasible_scene = RawScene(parts=(oversized_rocket, pad_copy), source_format="glb")
    out_dir = tmp_path / "t10_infeasible"
    rec = run_t10(
        scene=infeasible_scene,
        out_dir=out_dir,
        variant="infeasible_oversized",
        seed=42,
    )
    assert rec["feasible"] is False
    assert rec["passed_acceptance"] is False
    assert rec["failure_reason"] != ""
    assert rec["registration"]["feasible"] is False
    assert rec["registration"]["algorithm"] == "polynomial_anchor_pruning"
    assert rec["registration"]["valid_count"] == 0
    assert rec["phase1"] is None
    assert rec["phase2"] is None
    assert rec["exports"] is None
    assert rec["provenance"]["checked_refs"] > 0
    assert (out_dir / "report.md").exists()
    assert (out_dir / "result.json").exists()
    assert (out_dir / "trace.jsonl").exists()
