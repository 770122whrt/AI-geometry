"""Task 06 regression, replay, generalization, and rigid-transform invariance tests."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from aigeo.facts import extract_scene_facts
from aigeo.io import RawPart, RawScene
from aigeo.spatial_map import BranchStore
from aigeo.tasks.t06 import ParametricRoomModel, run_t06
from aigeo.tasks.t09 import identify_room_pure_geometry


def test_t06_standard_continuous_branch_and_replay(
    official_scene: RawScene, tmp_path: Path
) -> None:
    std_dir = tmp_path / "t06_std"
    rec = run_t06(
        scene=official_scene,
        out_dir=std_dir,
        widths=(6.0, 5.4),
        variant="standard",
    )
    assert rec["passed_acceptance"] is True
    assert rec["provenance"]["checked_refs"] > 0
    assert rec["provenance"]["checked_numbers"] > 0

    # Required output artifacts & exported GLBs
    for fname in (
        "facts.json",
        "trace.jsonl",
        "report.md",
        "result.json",
        "parametric_spec.json",
        "room_step1_w6_0_square.glb",
        "room_step2_w6_0_round.glb",
        "room_step3_w5_4_round.glb",
        "back_wall_step2.glb",
        "window_frame_step2.glb",
        "window_glass_step2.glb",
        "back_wall_step3.glb",
    ):
        assert (std_dir / fname).exists(), f"Missing expected artifact: {fname}"

    spec = json.loads((std_dir / "parametric_spec.json").read_text(encoding="utf-8"))
    assert len(spec["continuous_branch_history"]) == 4
    assert spec["parameters"]["net_width_m"]["current"] == pytest.approx(5.4, abs=1e-6)
    assert spec["parameters"]["window_shape"]["current"] == "circle"

    # Step 1: 4.8 -> 6.0 m square window centered at u=3.0 m
    s1 = rec["steps"]["step1"]
    assert s1["all_checks_pass"] is True
    assert s1["net_width_m"] == pytest.approx(6.0, abs=1e-3)
    assert s1["net_depth_m"] == pytest.approx(4.0, abs=1e-3)
    assert s1["wall_height_m"] == pytest.approx(3.0, abs=1e-3)
    assert s1["wall_thickness_m"] == pytest.approx(0.2, abs=1e-3)
    assert s1["left_wall_inner_u_m"] == pytest.approx(0.0, abs=1e-3)
    assert s1["right_wall_inner_u_m"] == pytest.approx(6.0, abs=1e-3)
    assert s1["back_wall_outer_span_m"] == pytest.approx(6.4, abs=1e-3)
    assert s1["floor_area_m2"] == pytest.approx(24.0, abs=1e-3)
    assert s1["window_width_m"] == pytest.approx(1.4, abs=1e-3)
    assert s1["window_height_m"] == pytest.approx(1.4, abs=1e-3)
    assert s1["window_center_u_m"] == pytest.approx(3.0, abs=1e-3)
    assert s1["window_centering_err_m"] <= 1e-3
    assert s1["window_margin_diff_m"] <= 1e-3
    assert s1["picture_wall_gap_m"] <= 1e-3
    assert s1["max_static_part_disp_m"] <= 1e-6
    assert s1["chair_center_u_m"] == pytest.approx(0.7, abs=1e-3)
    assert s1["chair_door_dist_m"] == pytest.approx(0.47, abs=1e-3)

    # Step 2: 6.0 m square -> equal-area circular window (A = 1.96 m^2, R ≈ 0.789865 m)
    expected_r = math.sqrt(1.96 / math.pi)
    s2 = rec["steps"]["step2"]
    assert s2["all_checks_pass"] is True
    assert s2["window_shape"] == "circle"
    assert s2["net_width_m"] == pytest.approx(6.0, abs=1e-3)
    assert s2["ideal_circle_radius_m"] == pytest.approx(expected_r, abs=1e-5)
    assert s2["window_width_m"] == pytest.approx(2.0 * expected_r, abs=1e-3)
    assert s2["window_height_m"] == pytest.approx(2.0 * expected_r, abs=1e-3)
    assert s2["area_rel_err_pct"] < 0.15
    assert s2["window_circularity"] > 0.995
    assert s2["window_center_u_m"] == pytest.approx(3.0, abs=1e-3)
    assert s2["window_center_h_m"] == pytest.approx(1.6, abs=1e-3)
    assert s2["window_frame_center_err_m"] <= 1e-3
    assert s2["window_glass_center_err_m"] <= 1e-3
    assert s2["max_static_part_disp_m"] <= 1e-6

    # Step 3: continuous re-widening to 5.4 m (circular window auto-centered at u=2.7 m)
    s3 = rec["steps"]["step3"]
    assert s3["all_checks_pass"] is True
    assert s3["window_shape"] == "circle"
    assert s3["net_width_m"] == pytest.approx(5.4, abs=1e-3)
    assert s3["net_depth_m"] == pytest.approx(4.0, abs=1e-3)
    assert s3["wall_height_m"] == pytest.approx(3.0, abs=1e-3)
    assert s3["wall_thickness_m"] == pytest.approx(0.2, abs=1e-3)
    assert s3["right_wall_inner_u_m"] == pytest.approx(5.4, abs=1e-3)
    assert s3["floor_area_m2"] == pytest.approx(21.6, abs=1e-3)
    assert s3["window_center_u_m"] == pytest.approx(2.7, abs=1e-3)
    assert s3["window_left_margin_m"] == pytest.approx(2.7 - expected_r, abs=1e-3)
    assert s3["window_right_margin_m"] == pytest.approx(2.7 - expected_r, abs=1e-3)
    assert s3["window_centering_err_m"] <= 1e-3
    assert s3["window_margin_diff_m"] <= 1e-3
    assert s3["area_rel_err_pct"] < 0.3
    assert s3["window_frame_center_err_m"] <= 1e-3
    assert s3["window_glass_center_err_m"] <= 1e-3
    assert s3["picture_wall_gap_m"] <= 1e-3
    assert s3["chair_center_u_m"] == pytest.approx(0.7, abs=1e-3)
    assert s3["chair_door_dist_m"] == pytest.approx(0.47, abs=1e-3)
    assert s3["max_static_part_disp_m"] <= 1e-6

    # Subprocess independent reload topology checks
    val = rec["subprocess_validation"]
    assert val["all_edited_parts_watertight"] is True
    assert val["all_room_glbs_valid"] is True
    for pname, prep in val["part_reports"].items():
        assert prep["watertight"] is True, f"{pname} not watertight"
        assert prep["boundary_edges"] == 0, f"{pname} has boundary edges"
        assert prep["non_manifold_edges"] == 0, f"{pname} has non-manifold edges"
        assert prep["duplicate_faces"] == 0, f"{pname} has duplicate faces"

    # Replay parity check (independent out_dir verifies identical details_hash!)
    rep_dir = tmp_path / "t06_rep"
    rep = run_t06(
        scene=official_scene,
        out_dir=rep_dir,
        widths=(6.0, 5.4),
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True
    assert rep["mode"] == "replay"
    assert rep["steps"]["step3"]["window_center_u_m"] == s3["window_center_u_m"]
    assert rep["steps"]["step3"]["window_area_m2"] == s3["window_area_m2"]


def test_t06_generalization_arbitrary_widths(official_scene: RawScene, tmp_path: Path) -> None:
    var_dir = tmp_path / "t06_w7_2_5_0"
    rec = run_t06(
        scene=official_scene,
        out_dir=var_dir,
        widths=(7.2, 5.0),
        variant="widths_7_2_to_5_0",
    )
    assert rec["passed_acceptance"] is True
    assert (var_dir / "room_step1_w7_2_square.glb").exists()
    assert (var_dir / "room_step2_w7_2_round.glb").exists()
    assert (var_dir / "room_step3_w5_0_round.glb").exists()

    s1 = rec["steps"]["step1"]
    s2 = rec["steps"]["step2"]
    s3 = rec["steps"]["step3"]
    assert s1["net_width_m"] == pytest.approx(7.2, abs=1e-3)
    assert s1["window_center_u_m"] == pytest.approx(3.6, abs=1e-3)
    assert s2["window_center_u_m"] == pytest.approx(3.6, abs=1e-3)
    assert s2["area_rel_err_pct"] < 0.15
    assert s3["net_width_m"] == pytest.approx(5.0, abs=1e-3)
    assert s3["window_center_u_m"] == pytest.approx(2.5, abs=1e-3)
    assert s3["window_centering_err_m"] <= 1e-3
    assert s3["window_margin_diff_m"] <= 1e-3
    assert s3["picture_wall_gap_m"] <= 1e-3
    assert s3["chair_center_u_m"] == pytest.approx(0.7, abs=1e-3)
    assert s3["chair_door_dist_m"] == pytest.approx(0.47, abs=1e-3)
    assert rec["subprocess_validation"]["all_edited_parts_watertight"] is True


def test_parametric_room_model_rigid_transform_invariance_and_bounds(
    official_scene: RawScene,
) -> None:
    # Apply arbitrary 3D rotation (including Z-up conversion) + translation to entire scene
    rot = Rotation.from_euler("xyz", [90.0, 0.0, 37.0], degrees=True).as_matrix()
    shift = np.array([12.5, -7.3, 4.1], dtype=np.float64)
    transformed_parts: list[RawPart] = []
    for p in official_scene.parts:
        v = np.array(p.vertices @ rot.T + shift[None, :], dtype=np.float64)
        v.setflags(write=False)
        transformed_parts.append(RawPart(part_id=p.part_id, vertices=v, faces=p.faces))
    rot_scene = RawScene(parts=tuple(transformed_parts), source_format="glb")

    facts = extract_scene_facts(rot_scene)
    frame, openings, _idents, roles = identify_room_pure_geometry(rot_scene, facts)
    model = ParametricRoomModel.from_scene(rot_scene, frame, openings, roles)

    # Rejects infeasible narrow room width
    with pytest.raises(ValueError, match="too narrow"):
        model.validate_parameters(1.0, "circle")

    branches = BranchStore(rot_scene)
    branches.fork("main", "rot_edit")
    state = model.update(net_width_m=5.8, window_shape="circle", step_label="rot_w5_8")
    model.apply_to_branch(branches, "rot_edit", state)
    metrics = model.verify_branch_state(
        branches, "rot_edit", expected_width_m=5.8, expected_shape="circle"
    )
    assert metrics["all_checks_pass"] is True
    assert metrics["net_width_m"] == pytest.approx(5.8, abs=1e-3)
    assert metrics["window_center_u_m"] == pytest.approx(2.9, abs=1e-3)
    assert metrics["area_rel_err_pct"] < 0.15
    assert metrics["picture_wall_gap_m"] <= 1e-3
    assert metrics["max_static_part_disp_m"] <= 1e-6
