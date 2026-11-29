"""Task 01 (spatial relations & rotation invariance) and Task 03-C (room dims & areas) tests."""

from __future__ import annotations

import json
import math
from pathlib import Path

from aigeo.io import RawScene
from aigeo.kernel import ANG_RES_DEG, LEN_TOL
from aigeo.tasks.report import verify_report_provenance
from aigeo.tasks.t01 import run_t01
from aigeo.tasks.t03c import run_t03c


def test_t01_standard_90deg_replay_and_yaw33_translate(
    official_scene: RawScene, tmp_path: Path
) -> None:
    std_dir = tmp_path / "t01_std"
    rec = run_t01(
        scene=official_scene,
        out_dir=std_dir,
        angle_deg=90.0,
        variant="standard",
    )
    assert rec["passed_acceptance"] is True
    for fname in ("facts.json", "trace.jsonl", "report.md", "result.json"):
        assert (std_dir / fname).exists(), f"Missing artifact: {fname}"

    # Verify report provenance independently
    prov = verify_report_provenance(
        (std_dir / "report.md").read_text(encoding="utf-8"),
        std_dir / "trace.jsonl",
    )
    assert prov["checked_refs"] > 0
    assert prov["checked_numbers"] > 0

    before = rec["before"]
    assert math.isclose(before["door_center_uv_m"][0], 0.0, abs_tol=LEN_TOL)
    assert math.isclose(before["door_center_uv_m"][1], 0.950, abs_tol=LEN_TOL)
    assert math.isclose(before["chair_center_uv_m"][0], 0.700, abs_tol=LEN_TOL)
    assert math.isclose(before["chair_center_uv_m"][1], 1.620, abs_tol=LEN_TOL)
    assert math.isclose(before["delta_u_m"], 0.700, abs_tol=LEN_TOL)
    assert math.isclose(before["delta_v_m"], 0.670, abs_tol=LEN_TOL)
    assert before["lr_side"] == "right"
    assert before["fb_side"] == "back"
    assert math.isclose(before["distance_2d_m"], math.hypot(0.700, 0.670), abs_tol=LEN_TOL)

    # Shortest 3D surface distances sorted near-to-far + sampling+cKDTree cross-check <= 1 mm
    assert before["sorted_order"] == ["door_leaf", "window_frame", "picture_frame"]
    assert before["cross_check_passed"] is True
    assert before["cross_check_max_diff_m"] <= LEN_TOL

    # Door leaf vs left wall acute dihedral angle
    assert 0.0 <= before["door_wall_angle_deg"] <= 90.0
    assert math.isclose(before["door_wall_angle_deg"], 65.0, abs_tol=ANG_RES_DEG)

    # 90 deg rotation around vertical axis through floor front-left corner
    rot = rec["rotation"]
    assert rot["invariance_passed"] is True
    assert rot["max_world_coord_error_m"] <= LEN_TOL
    assert rot["max_relative_dist_diff_m"] <= LEN_TOL
    assert rot["angle_diff_deg"] <= ANG_RES_DEG
    assert rot["order_unchanged"] is True
    assert rot["sides_unchanged"] is True
    assert "y" in rot["unchanged_world_axes"]
    assert "x" in rot["changed_world_axes"] and "z" in rot["changed_world_axes"]

    # Replay verifies exact details_hash determinism without LLM
    rep_dir = tmp_path / "t01_rep"
    rep = run_t01(
        scene=official_scene,
        out_dir=rep_dir,
        angle_deg=90.0,
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True
    assert rep["mode"] == "replay"

    # Variant: 33 deg yaw + arbitrary translation [3.5, 0.0, -2.2]
    var_dir = tmp_path / "t01_yaw33"
    var = run_t01(
        scene=official_scene,
        out_dir=var_dir,
        angle_deg=33.0,
        translation_m=(3.5, 0.0, -2.2),
        variant="yaw33_translate",
    )
    assert var["passed_acceptance"] is True
    v_rot = var["rotation"]
    assert v_rot["invariance_passed"] is True
    assert v_rot["max_world_coord_error_m"] <= LEN_TOL
    assert v_rot["max_relative_dist_diff_m"] <= LEN_TOL
    assert v_rot["angle_diff_deg"] <= ANG_RES_DEG
    assert v_rot["order_unchanged"] is True
    assert v_rot["sides_unchanged"] is True


def test_t03c_standard_and_replay(official_scene: RawScene, tmp_path: Path) -> None:
    std_dir = tmp_path / "t03c_std"
    rec = run_t03c(scene=official_scene, out_dir=std_dir, variant="standard")
    assert rec["passed_acceptance"] is True
    for fname in ("facts.json", "room_params.json", "trace.jsonl", "report.md", "result.json"):
        assert (std_dir / fname).exists(), f"Missing artifact: {fname}"

    # Verify report provenance independently
    prov = verify_report_provenance(
        (std_dir / "report.md").read_text(encoding="utf-8"),
        std_dir / "trace.jsonl",
    )
    assert prov["checked_refs"] > 0
    assert prov["checked_numbers"] > 0

    dims = rec["dimensions"]
    rp = json.loads((std_dir / "room_params.json").read_text(encoding="utf-8"))
    assert dims["matches_room_params"] is True
    assert math.isclose(dims["net_width_m"], 4.800, abs_tol=LEN_TOL)
    assert math.isclose(dims["net_depth_m"], 4.000, abs_tol=LEN_TOL)
    assert math.isclose(dims["wall_height_m"], 3.000, abs_tol=LEN_TOL)
    assert math.isclose(dims["door_opening_width_m"], 1.000, abs_tol=LEN_TOL)
    assert math.isclose(dims["door_opening_height_m"], 2.100, abs_tol=LEN_TOL)
    assert math.isclose(dims["window_opening_width_m"], 1.400, abs_tol=LEN_TOL)
    assert math.isclose(dims["window_opening_height_m"], 1.400, abs_tol=LEN_TOL)
    assert math.isclose(dims["net_width_m"], rp["net_width_m"], abs_tol=LEN_TOL)
    assert math.isclose(dims["net_depth_m"], rp["net_depth_m"], abs_tol=LEN_TOL)

    areas = rec["areas"]
    assert math.isclose(areas["floor_top_area_m2"], 19.200, abs_tol=1e-3)
    assert areas["chair_footprint_area_m2"] > 0.0
    assert areas["chair_area_xcheck_passed"] is True
    assert areas["chair_area_rel_diff_pct"] <= 0.1
    assert areas["door_leaf_deducted"] is False
    expected_rem = areas["floor_top_area_m2"] - areas["chair_footprint_area_m2"]
    assert math.isclose(areas["remaining_floor_area_m2"], expected_rem, abs_tol=1e-5)

    # Replay verifies identical tool details hashes
    rep_dir = tmp_path / "t03c_rep"
    rep = run_t03c(
        scene=official_scene,
        out_dir=rep_dir,
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True
    assert rep["mode"] == "replay"
