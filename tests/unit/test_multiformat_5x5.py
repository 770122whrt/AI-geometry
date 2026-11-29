"""Multi-format (GLB / USD / IFC) 5/5 feasibility & cross-format invariance test suite.

Proves that extracting pure geometry (zero metadata, preserving native Y-up on GLB and
native Z-up on USD/IFC) feeds seamlessly into the exact same 21-tool unified Agent pipeline
with identical physical answers across all three official formats (5/5 per format = 15/15).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from aigeo.agent import UnifiedGeoSession, build_unified_tools
from aigeo.facts import extract_scene_facts
from aigeo.io import ModelFormat, extract_official_model, load_scene
from aigeo.kernel import LEN_TOL
from aigeo.spatial_map import BranchStore

REPO_ROOT = Path(__file__).resolve().parents[2]
OFFICIAL_ZIP = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"
FORMATS: tuple[ModelFormat, ...] = ("glb", "usd", "ifc")


def _call(
    tools: dict[str, Any],
    session: UnifiedGeoSession,
    name: str,
    args: dict[str, Any],
) -> dict[str, Any]:
    tool = tools[name]
    parsed = tool.params.model_validate(args)
    out = tool.execute(parsed, session)
    return dict(out.details)


def _locate_model_a_and_b_parts(
    session: UnifiedGeoSession,
) -> dict[str, str]:
    """Identify sphere, cube, rocket, launchpad purely from geometry (zero names/axes)."""
    facts = session.facts
    two_part_groups = [g for g in facts.groups if len(g.part_ids) == 2]
    assert len(two_part_groups) == 2, f"Expected two 2-part groups, got {len(two_part_groups)}"

    part_map = {pf.part_id: pf for pf in facts.parts}
    sphere_id = cube_id = rocket_id = pad_id = ""
    for g in two_part_groups:
        pfacts = [part_map[pid] for pid in g.part_ids]
        vols = sorted(pf.volume_m3 for pf in pfacts)
        # Model A: cube (~15.625 m^3) + sphere (~4.185 m^3); Model B: rocket (~5.79) + pad (~6.41)
        if vols[1] > 12.0:
            for pf in pfacts:
                if pf.volume_m3 > 12.0:
                    cube_id = pf.part_id
                else:
                    sphere_id = pf.part_id
        else:
            # Rocket is taller along up_axis than launchpad
            p0, p1 = pfacts[0], pfacts[1]
            span0 = p0.elev_max_m - p0.elev_min_m
            span1 = p1.elev_max_m - p1.elev_min_m
            if span0 > span1:
                rocket_id, pad_id = p0.part_id, p1.part_id
            else:
                rocket_id, pad_id = p1.part_id, p0.part_id

    assert sphere_id and cube_id and rocket_id and pad_id
    return {
        "sphere_id": sphere_id,
        "cube_id": cube_id,
        "rocket_id": rocket_id,
        "pad_id": pad_id,
    }


def _run_5_checks_for_format(fmt: ModelFormat, tmp_path: Path) -> dict[str, Any]:
    """Run all 5 end-to-end unified-toolset checks on one official format (GLB, USD, or IFC)."""
    model_file = extract_official_model(OFFICIAL_ZIP, tmp_path / "models", fmt=fmt)
    scene = load_scene(model_file, seed=42)
    assert scene.source_format == fmt
    assert len(scene.parts) == 18, f"{fmt}: expected 18 physical parts, got {len(scene.parts)}"

    facts = extract_scene_facts(scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)

    # Native axis verification: GLB is Y-up, USD and IFC are Z-up!
    if fmt == "glb":
        assert abs(up[1]) > 0.99, f"Expected Y-up for GLB, got {up}"
    else:
        assert abs(up[2]) > 0.99, f"Expected Z-up for {fmt.upper()}, got {up}"

    session = UnifiedGeoSession(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        out_dir=tmp_path / f"out_{fmt}",
        vision_enabled=False,
    )
    tools = {t.name: t for t in build_unified_tools()}
    ab_ids = _locate_model_a_and_b_parts(session)

    # ---- Check 1/5: Model C SceneGraph & Room Dimensions (T09 + T03-C) ----
    sg = _call(tools, session, "build_scene_graph", {"branch_id": "main", "auto_infer_room": True})
    assert abs(sg["net_width_m"] - 4.8) <= LEN_TOL
    assert abs(sg["net_depth_m"] - 4.0) <= LEN_TOL
    assert abs(sg["wall_height_m"] - 3.0) <= LEN_TOL
    assert abs(sg["floor_area_m2"] - 19.2) <= 0.02
    assert abs(sg["remaining_floor_area_m2"] - 18.97) <= 0.02

    # ---- Check 2/5: Model C Placement Rules + Feasible-Margin Repair (T04 + T05) ----
    ev0 = _call(
        tools,
        session,
        "evaluate_constraints",
        {"branch_id": "main", "min_door_clearance_m": 1.0, "query_margins": True},
    )
    assert ev0["all_pass"] is False
    door_res = next(r for r in ev0["results"] if r["rule"] == "door_clearance")
    assert door_res["status"] == "fail"
    assert abs(door_res["value"] - 0.470) <= 0.01

    best_cand = ev0["feasible_margins"][0]["candidates"][0]
    chair_id = session.roles["chair"][0]
    _call(tools, session, "fork_branch", {"from_branch": "main", "new_branch": "t05_fix"})
    _call(
        tools,
        session,
        "transform_parts",
        {
            "branch_id": "t05_fix",
            "part_ids": [chair_id],
            "translation_uv_m": [best_cand["du_m"], best_cand["dv_m"]],
        },
    )
    ev1 = _call(
        tools,
        session,
        "evaluate_constraints",
        {"branch_id": "t05_fix", "min_door_clearance_m": 1.0},
    )
    assert ev1["all_pass"] is True

    # ---- Check 3/5: Model C Continuous 0->90 deg Door Sweep (T08) ----
    door_leaf = session.roles["door_leaf"][0]
    door_handle = session.roles["door_handle"][0]
    left_wall = session.frame.left_wall_id
    assert left_wall is not None

    sw1 = _call(
        tools,
        session,
        "sweep_collision",
        {
            "branch_id": "main",
            "moving_part_ids": [door_leaf, door_handle],
            "obstacle_part_ids": [chair_id],
            "mode": "rotate",
            "infer_hinge_slab_id": door_leaf,
            "infer_hinge_handle_id": door_handle,
            "infer_hinge_wall_id": left_wall,
            "start_deg": 0.0,
            "end_deg": 90.0,
        },
    )
    assert sw1["collision_free"] is True
    assert abs(sw1["min_clearance_m"] - 0.0835) <= 0.003

    _call(tools, session, "fork_branch", {"from_branch": "main", "new_branch": "t08_s2"})
    _call(
        tools,
        session,
        "transform_parts",
        {"branch_id": "t08_s2", "part_ids": [chair_id], "place_center_uv_m": [0.55, 0.95]},
    )
    sw2 = _call(
        tools,
        session,
        "sweep_collision",
        {
            "branch_id": "t08_s2",
            "moving_part_ids": [door_leaf, door_handle],
            "obstacle_part_ids": [chair_id],
            "mode": "rotate",
            "infer_hinge_slab_id": door_leaf,
            "infer_hinge_handle_id": door_handle,
            "infer_hinge_wall_id": left_wall,
            "start_deg": 0.0,
            "end_deg": 90.0,
        },
    )
    assert sw2["collision_free"] is False
    assert abs(sw2["first_contact_angle_deg"] - 20.9) <= 0.2
    assert abs(sw2["overlap_end_deg"] - 77.1) <= 0.2

    # ---- Check 4/5: Model A Volume, 1 m^2 Section, Raise + Cut (T03-A + T07) ----
    sp_info = _call(tools, session, "inspect_part", {"part_id": ab_ids["sphere_id"]})
    cb_info = _call(tools, session, "inspect_part", {"part_id": ab_ids["cube_id"]})
    assert abs(cb_info["volume_m3"] - 15.625) <= 0.01
    assert sp_info["sphere_check"]["is_nearly_spherical"] is True
    assert sp_info["sphere_check"]["volume_rel_err"] <= 0.003

    sec = _call(
        tools,
        session,
        "slice_section",
        {"part_ids": [ab_ids["sphere_id"]], "target_area_m2": 1.0, "prefer": "upper"},
    )
    expected_h = 1.0 - math.sqrt(1.0 - 1.0 / math.pi)
    assert abs(sec["h_from_bottom_m"] - expected_h) <= 0.005

    _call(tools, session, "fork_branch", {"from_branch": "main", "new_branch": "t07_edit"})
    cb_ed = _call(
        tools,
        session,
        "edit_geometry",
        {
            "branch_id": "t07_edit",
            "op": "raise_top_face",
            "target_id": ab_ids["cube_id"],
            "delta_m": 0.5,
        },
    )
    assert cb_ed["after"]["watertight"] is True
    assert abs(cb_ed["after"]["volume_m3"] - 18.75) <= 0.01

    sp_ed = _call(
        tools,
        session,
        "edit_geometry",
        {
            "branch_id": "t07_edit",
            "op": "cut_and_cap_horizontal",
            "target_id": ab_ids["sphere_id"],
            "cut_height_m": 0.5,
            "keep": "upper",
            "height_reference": "part_min",
        },
    )
    assert sp_ed["after"]["watertight"] is True
    assert sp_ed["analytic_sphere_cut_check"]["volume_rel_err"] <= 0.003

    # ---- Check 5/5: Model B Polynomial Registration & 2-Phase Docking (T10) ----
    reg = _call(
        tools,
        session,
        "solve_rigid_registration",
        {
            "moving_part_id": ab_ids["rocket_id"],
            "fixed_part_id": ab_ids["pad_id"],
            "branch_id": "main",
        },
    )
    assert reg["feasible"] is True
    assert reg["algorithm"] == "polynomial_anchor_pruning"
    assert reg["valid_count"] == 1
    assert abs(reg["yaw_angle_deg"] - 40.0) <= 0.1
    assert abs(reg["horizontal_distance_m"] - 0.696419) <= 0.002
    assert abs(reg["vertical_descent_m"] - 0.9) <= 0.002
    assert abs(reg["min_radial_clearance_m"] - 0.004) <= 0.001

    _call(tools, session, "fork_branch", {"from_branch": "main", "new_branch": "t10_dock"})
    _call(
        tools,
        session,
        "transform_parts",
        {
            "branch_id": "t10_dock",
            "part_ids": [ab_ids["rocket_id"]],
            "rotation_deg": reg["yaw_angle_deg"],
            "pivot_world_m": reg["pivot_world_m"],
            "axis_world": reg["rotation_axis"],
            "translation_world_m": reg["horizontal_translation_m"],
        },
    )
    dock_sw = _call(
        tools,
        session,
        "sweep_collision",
        {
            "branch_id": "t10_dock",
            "moving_part_ids": [ab_ids["rocket_id"]],
            "obstacle_part_ids": [ab_ids["pad_id"]],
            "mode": "translate",
            "direction": (-up).tolist(),
            "distance_m": reg["vertical_descent_m"],
            "num_steps": 40,
            "apply_final_pose": True,
        },
    )
    assert dock_sw["collision_free"] is True
    assert dock_sw["bearing_contact_gap_m"] <= LEN_TOL

    return {
        "format": fmt,
        "up_axis": [round(float(x), 4) for x in up],
        "room_net_width_m": sg["net_width_m"],
        "room_net_depth_m": sg["net_depth_m"],
        "floor_area_m2": sg["floor_area_m2"],
        "door_clearance_m": door_res["value"],
        "door_s1_min_clr_m": sw1["min_clearance_m"],
        "door_s2_first_contact_deg": sw2["first_contact_angle_deg"],
        "door_s2_overlap_end_deg": sw2["overlap_end_deg"],
        "cube_vol_m3": cb_info["volume_m3"],
        "sphere_vol_m3": sp_info["volume_m3"],
        "sphere_1m2_h_m": sec["h_from_bottom_m"],
        "rocket_yaw_deg": reg["yaw_angle_deg"],
        "rocket_horiz_dist_m": reg["horizontal_distance_m"],
        "rocket_descent_m": reg["vertical_descent_m"],
        "rocket_radial_clr_m": reg["min_radial_clearance_m"],
        "rocket_bearing_gap_m": dock_sw["bearing_contact_gap_m"],
    }


@pytest.mark.parametrize("fmt", FORMATS)
def test_format_5_of_5_feasibility(fmt: ModelFormat, tmp_path: Path) -> None:
    """Verify 5/5 core end-to-end tasks pass on GLB (Y-up), USD (Z-up), and IFC (Z-up)."""
    metrics = _run_5_checks_for_format(fmt, tmp_path)
    assert metrics["format"] == fmt


def test_cross_format_glb_usd_ifc_numerical_equivalence(tmp_path: Path) -> None:
    """Prove GLB (Y-up), USD (Z-up), and IFC (Z-up) yield identical physical answers."""
    results = {fmt: _run_5_checks_for_format(fmt, tmp_path / fmt) for fmt in FORMATS}
    ref = results["glb"]
    for fmt in ("usd", "ifc"):
        cur = results[fmt]
        assert abs(cur["room_net_width_m"] - ref["room_net_width_m"]) <= LEN_TOL
        assert abs(cur["room_net_depth_m"] - ref["room_net_depth_m"]) <= LEN_TOL
        assert abs(cur["floor_area_m2"] - ref["floor_area_m2"]) <= 0.01
        assert abs(cur["door_clearance_m"] - ref["door_clearance_m"]) <= LEN_TOL
        assert abs(cur["door_s1_min_clr_m"] - ref["door_s1_min_clr_m"]) <= 0.002
        assert abs(cur["door_s2_first_contact_deg"] - ref["door_s2_first_contact_deg"]) <= 0.1
        assert abs(cur["door_s2_overlap_end_deg"] - ref["door_s2_overlap_end_deg"]) <= 0.1
        assert abs(cur["cube_vol_m3"] - ref["cube_vol_m3"]) <= 0.005
        assert abs(cur["sphere_vol_m3"] - ref["sphere_vol_m3"]) <= 0.005
        assert abs(cur["sphere_1m2_h_m"] - ref["sphere_1m2_h_m"]) <= 0.002
        assert abs(cur["rocket_yaw_deg"] - ref["rocket_yaw_deg"]) <= 0.1
        assert abs(cur["rocket_horiz_dist_m"] - ref["rocket_horiz_dist_m"]) <= LEN_TOL
        assert abs(cur["rocket_descent_m"] - ref["rocket_descent_m"]) <= LEN_TOL
        assert abs(cur["rocket_radial_clr_m"] - ref["rocket_radial_clr_m"]) <= 0.001
