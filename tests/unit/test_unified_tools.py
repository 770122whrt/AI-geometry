"""Unit tests for the 21-tool unified geometry Agent toolset (`aigeo.agent.unified`)."""

from __future__ import annotations

import ast
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from aigeo.agent.loop import _execute_single_tool
from aigeo.agent.unified import UnifiedGeoSession, build_unified_tools
from aigeo.facts import SceneFacts, extract_protruding_features, extract_recessed_features
from aigeo.io import RawScene
from aigeo.kernel import LEN_TOL
from aigeo.spatial_map import BranchStore

REPO_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_TOOL_NAMES = {
    "list_parts",
    "inspect_part",
    "split_components",
    "compare_shapes",
    "measure_relation",
    "inspect_slab_features",
    "query_slab_contact",
    "slice_section",
    "annotate_part",
    "build_scene_graph",
    "fork_branch",
    "transform_parts",
    "edit_geometry",
    "solve_rigid_registration",
    "sweep_collision",
    "evaluate_constraints",
    "render_view",
    "visual_check",
    "export_verify_glb",
    "read_kb",
    "finish",
}


def _make_session(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> UnifiedGeoSession:
    return UnifiedGeoSession(
        scene=official_scene,
        facts=official_facts,
        branches=BranchStore(official_scene),
        out_dir=tmp_path,
        vision_enabled=False,
    )


def _call_tool(
    tools_by_name: dict[str, Any],
    session: UnifiedGeoSession,
    name: str,
    arguments: dict[str, Any],
) -> tuple[bool, str, dict[str, Any]]:
    res = _execute_single_tool(
        tools_by_name,
        call_id=f"c_{name}",
        tool_name=name,
        arguments=arguments,
        session=session,
        finish_with_siblings=False,
    )
    return res.is_error, res.content, res.details


def _locate_official_models(
    scene: RawScene,
    facts: SceneFacts,
) -> dict[str, Any]:
    """Locate Model A, Model B, and Model C groups purely from geometry."""
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    room_group = max(facts.groups, key=lambda g: len(g.part_ids))
    rocket_id: str | None = None
    pad_id: str | None = None
    model_b_group_id: str | None = None

    for g in facts.groups:
        if g.group_id == room_group.group_id:
            continue
        for pid in g.part_ids:
            part = scene.get(pid)
            if extract_protruding_features(part, up) is not None:
                rocket_id = pid
                model_b_group_id = g.group_id
            if extract_recessed_features(part, up) is not None:
                pad_id = pid
                model_b_group_id = g.group_id

    assert rocket_id is not None and pad_id is not None and model_b_group_id is not None

    model_a_group = next(
        g for g in facts.groups if g.group_id not in (room_group.group_id, model_b_group_id)
    )
    sphere_id: str | None = None
    cube_id: str | None = None
    for pid in model_a_group.part_ids:
        pf = facts.get_part(pid)
        if pf.face_count > 100:
            sphere_id = pid
        else:
            cube_id = pid
    assert sphere_id is not None and cube_id is not None

    return {
        "model_a_group": model_a_group.group_id,
        "sphere_id": sphere_id,
        "cube_id": cube_id,
        "model_b_group": model_b_group_id,
        "rocket_id": rocket_id,
        "pad_id": pad_id,
        "model_c_group": room_group.group_id,
    }


def _assert_valid_png(path_str: str, base_dir: Path | None = None) -> None:
    p = Path(path_str)
    if not p.is_absolute() and base_dir is not None:
        p = base_dir / p
    assert p.exists(), f"Missing PNG: {p}"
    assert p.stat().st_size > 1024, f"PNG too small: {p}"
    with Image.open(p) as img:
        assert img.format == "PNG"
        arr = np.asarray(img.convert("RGB"), dtype=np.uint8)
        assert float(arr.std()) > 5.0


# ---------------------------------------------------------------------------
# 1. Architectural Compliance & Tool Registry
# ---------------------------------------------------------------------------


def test_unified_one_way_dag_imports() -> None:
    """Verify agent/unified.py strictly obeys the one-way DAG (zero imports from tasks or eval)."""
    rel = "src/aigeo/agent/unified.py"
    src = (REPO_ROOT / rel).read_text(encoding="utf-8")
    tree = ast.parse(src, filename=rel)
    forbidden = ("aigeo.tasks", "aigeo.eval")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(forbidden), (
                    f"Forbidden import {alias.name} in {rel}"
                )
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(forbidden), f"Forbidden import {node.module} in {rel}"


def test_build_unified_tools_exact_21_domain_agnostic() -> None:
    """Verify build_unified_tools() returns exactly 21 uniquely named general 3D geometry tools."""
    tools = build_unified_tools()
    assert len(tools) == 21
    names = [t.name for t in tools]
    assert len(set(names)) == 21
    assert set(names) == EXPECTED_TOOL_NAMES

    forbidden_substrings = ("rocket", "launchpad", "t04", "t05", "t06", "t07", "t08", "t09", "t10")
    for tool in tools:
        low_name = tool.name.lower()
        low_desc = tool.description.lower()
        for bad in forbidden_substrings:
            assert bad not in low_name, f"Task-specific tool name: {tool.name}"
            assert bad not in low_desc, f"Task-specific tool docstring in {tool.name}"
        schema = tool.to_openai_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == tool.name


def test_main_branch_mutation_is_blocked(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """Verify mutating 'main' directly via transform_parts, edit_geometry, or sweep is blocked."""
    session = _make_session(official_scene, official_facts, tmp_path)
    tools = {t.name: t for t in build_unified_tools()}
    any_pid = official_scene.parts[0].part_id
    other_pid = official_scene.parts[1].part_id

    is_err, content, _ = _call_tool(
        tools,
        session,
        "transform_parts",
        {
            "branch_id": "main",
            "part_ids": [any_pid],
            "translation_world_m": [0.1, 0.0, 0.0],
        },
    )
    assert is_err
    assert "fork_branch" in content

    is_err, content, _ = _call_tool(
        tools,
        session,
        "edit_geometry",
        {
            "branch_id": "main",
            "op": "raise_top_face",
            "target_id": any_pid,
            "delta_m": 0.5,
        },
    )
    assert is_err
    assert "fork_branch" in content

    is_err, content, _ = _call_tool(
        tools,
        session,
        "sweep_collision",
        {
            "branch_id": "main",
            "moving_part_ids": [any_pid],
            "obstacle_part_ids": [other_pid],
            "mode": "translate",
            "direction": [1.0, 0.0, 0.0],
            "distance_m": 0.1,
            "apply_final_pose": True,
        },
    )
    assert is_err
    assert "fork_branch" in content


# ---------------------------------------------------------------------------
# 2. Model A Workflow (Sphere + Cube)
# ---------------------------------------------------------------------------


def test_unified_tools_model_a(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """Exercise Model A tools: list, inspect, slice_section, fork, edit, render, export_verify."""
    session = _make_session(official_scene, official_facts, tmp_path)
    tools = {t.name: t for t in build_unified_tools()}
    ids = _locate_official_models(official_scene, official_facts)
    sphere_id = ids["sphere_id"]
    cube_id = ids["cube_id"]

    # list_parts filtered to Model A group
    is_err, _, det = _call_tool(
        tools, session, "list_parts", {"branch_id": "main", "group_id": ids["model_a_group"]}
    )
    assert not is_err
    assert set(det["part_ids"]) == {sphere_id, cube_id}

    # inspect_part on sphere -> analytic sphere match
    is_err, _, det_s = _call_tool(tools, session, "inspect_part", {"part_id": sphere_id})
    assert not is_err
    assert det_s["watertight"] is True
    assert det_s["sphere_check"]["is_nearly_spherical"] is True
    assert abs(det_s["sphere_check"]["radius_m"] - 1.0) < 0.01
    assert det_s["sphere_check"]["volume_rel_err"] < 0.01
    assert len(det_s["nearest_neighbors"]) >= 1

    # slice_section Mode A: solve cut height where horizontal cross-section area == 1.0 m^2
    is_err, _, det_sl = _call_tool(
        tools,
        session,
        "slice_section",
        {"part_ids": [sphere_id], "target_area_m2": 1.0, "prefer": "upper"},
    )
    assert not is_err
    cut_h = det_sl["h_from_bottom_m"]
    expected_h = 1.0 - math.sqrt(1.0 - 1.0 / math.pi)
    assert abs(cut_h - expected_h) < 0.005
    assert abs(det_sl["verified_area_m2"] - 1.0) < 1e-3

    # fork_branch -> edit cube (raise_top_face +1.0 m) and sphere (cut_and_cap_horizontal)
    is_err, _, _ = _call_tool(
        tools, session, "fork_branch", {"from_branch": "main", "new_branch": "mod_a"}
    )
    assert not is_err

    is_err, _, det_raise = _call_tool(
        tools,
        session,
        "edit_geometry",
        {"branch_id": "mod_a", "op": "raise_top_face", "target_id": cube_id, "delta_m": 1.0},
    )
    assert not is_err
    assert det_raise["after"]["watertight"] is True
    before_h = det_raise["before"]["height_span_m"]
    after_h = det_raise["after"]["height_span_m"]
    assert abs(after_h - (before_h + 1.0)) < 1e-4
    expected_vol = det_raise["before"]["volume_m3"] * (after_h / before_h)
    assert abs(det_raise["after"]["volume_m3"] - expected_vol) < 1e-3

    is_err, _, det_cut = _call_tool(
        tools,
        session,
        "edit_geometry",
        {
            "branch_id": "mod_a",
            "op": "cut_and_cap_horizontal",
            "target_id": sphere_id,
            "cut_height_m": cut_h,
            "keep": "upper",
            "height_reference": "part_min",
        },
    )
    assert not is_err
    assert det_cut["after"]["watertight"] is True
    assert abs(det_cut["cut_section_area_m2"] - 1.0) < 0.01
    assert det_cut["analytic_sphere_cut_check"] is not None
    assert det_cut["analytic_sphere_cut_check"]["volume_rel_err"] < 0.01

    # render_view (iso & slice) + visual_check (disabled -> skipped cleanly)
    is_err, _, rv_iso = _call_tool(
        tools,
        session,
        "render_view",
        {"branch_id": "mod_a", "view_type": "iso", "part_ids": [sphere_id, cube_id]},
    )
    assert not is_err
    _assert_valid_png(rv_iso["image_path"], session.out_dir)

    is_err, _, rv_slice = _call_tool(
        tools,
        session,
        "render_view",
        {
            "branch_id": "mod_a",
            "view_type": "slice",
            "part_ids": [sphere_id, cube_id],
            "slice_height_m": det_sl["h_world_m"] + 0.2,
        },
    )
    assert not is_err
    _assert_valid_png(rv_slice["image_path"], session.out_dir)

    is_err, _, vc = _call_tool(
        tools,
        session,
        "visual_check",
        {"image_path": rv_iso["image_path"], "claims": ["Sphere bottom is flat-capped."]},
    )
    assert not is_err
    assert vc["status"] == "skipped"
    assert len(session.visual_checks_log) == 1

    # export_verify_glb in fresh subprocess
    is_err, _, exp = _call_tool(
        tools,
        session,
        "export_verify_glb",
        {"branch_id": "mod_a", "filename": "model_a_cut_sphere.glb", "part_ids": [sphere_id]},
    )
    assert not is_err
    assert exp["passed_verification"] is True
    assert exp["topology_ok"] is True
    assert exp["volume_invariance_ok"] is True
    assert (session.out_dir / exp["glb_path"]).exists()


# ---------------------------------------------------------------------------
# 3. Model B Workflow (Precision Registration & Two-Phase Docking)
# ---------------------------------------------------------------------------


def test_unified_tools_model_b(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """Exercise Model B tools: slab features, registration, transform, sweep, slice, export."""
    session = _make_session(official_scene, official_facts, tmp_path)
    tools = {t.name: t for t in build_unified_tools()}
    ids = _locate_official_models(official_scene, official_facts)
    rocket_id = ids["rocket_id"]
    pad_id = ids["pad_id"]

    # inspect_slab_features: recessed_sockets on pad, protruding_pins on rocket
    is_err, _, det_pad = _call_tool(
        tools,
        session,
        "inspect_slab_features",
        {"part_id": pad_id, "mode": "recessed_sockets"},
    )
    assert not is_err
    assert det_pad["recessed_host"] is not None
    assert det_pad["recessed_host"]["socket_count"] == 3

    is_err, _, det_rkt = _call_tool(
        tools,
        session,
        "inspect_slab_features",
        {"part_id": rocket_id, "mode": "protruding_pins"},
    )
    assert not is_err
    assert det_rkt["protruding_part"] is not None
    assert det_rkt["protruding_part"]["pin_count"] == 3

    # solve_rigid_registration
    is_err, _, reg = _call_tool(
        tools,
        session,
        "solve_rigid_registration",
        {"moving_part_id": rocket_id, "fixed_part_id": pad_id},
    )
    assert not is_err
    assert reg["feasible"] is True
    assert reg["algorithm"] == "polynomial_anchor_pruning"
    assert reg["valid_count"] == 1
    assert reg["docked_intersection_vol_m3"] == 0.0

    # fork_branch + transform_parts (Phase 1 align above pad)
    is_err, _, _ = _call_tool(
        tools, session, "fork_branch", {"from_branch": "main", "new_branch": "docked"}
    )
    assert not is_err

    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    horiz_t = np.asarray(reg["horizontal_translation_m"], dtype=np.float64)
    lift_t = float(reg["safety_lift_m"]) * up
    phase1_t = (horiz_t + lift_t).tolist()

    is_err, _, tr = _call_tool(
        tools,
        session,
        "transform_parts",
        {
            "branch_id": "docked",
            "part_ids": [rocket_id],
            "rotation_deg": reg["yaw_angle_deg"],
            "pivot_world_m": reg["pivot_world_m"],
            "axis_world": reg["rotation_axis"],
            "translation_world_m": phase1_t,
        },
    )
    assert not is_err
    assert tr["rigid_invariance_ok"] is True

    # sweep_collision (Phase 2 vertical descent with apply_final_pose=True)
    descent_dir = (-up).tolist()
    is_err, _, sw = _call_tool(
        tools,
        session,
        "sweep_collision",
        {
            "branch_id": "docked",
            "moving_part_ids": [rocket_id],
            "obstacle_part_ids": [pad_id],
            "mode": "translate",
            "direction": descent_dir,
            "distance_m": reg["vertical_descent_m"],
            "num_steps": 30,
            "apply_final_pose": True,
        },
    )
    assert not is_err
    assert sw["collision_free"] is True
    assert sw["applied_final_pose"] is True
    assert sw["bearing_contact_gap_m"] is not None
    assert sw["bearing_contact_gap_m"] <= LEN_TOL

    # slice_section Mode B on docked assembly at mid-socket elevation
    mid_socket_h = float(det_pad["recessed_host"]["top_h_m"]) - 0.05
    is_err, _, sl2 = _call_tool(
        tools,
        session,
        "slice_section",
        {
            "branch_id": "docked",
            "part_ids": [rocket_id, pad_id],
            "height_m": mid_socket_h,
            "height_reference": "world",
        },
    )
    assert not is_err
    assert sl2["pair_check"]["all_contained"] is True
    assert sl2["pair_check"]["solid_overlap_area_m2"] == 0.0
    assert sl2["pair_check"]["min_edge_clearance_m"] > 0.0

    # render_view (side & slice) + export_verify_glb (combined assembly)
    is_err, _, rv_side = _call_tool(
        tools,
        session,
        "render_view",
        {"branch_id": "docked", "view_type": "side", "part_ids": [rocket_id, pad_id]},
    )
    assert not is_err
    _assert_valid_png(rv_side["image_path"], session.out_dir)

    is_err, _, rv_sl = _call_tool(
        tools,
        session,
        "render_view",
        {
            "branch_id": "docked",
            "view_type": "slice",
            "part_ids": [rocket_id, pad_id],
            "slice_height_m": mid_socket_h,
        },
    )
    assert not is_err
    _assert_valid_png(rv_sl["image_path"], session.out_dir)

    is_err, _, exp = _call_tool(
        tools,
        session,
        "export_verify_glb",
        {
            "branch_id": "docked",
            "filename": "model_b_docked.glb",
            "part_ids": [rocket_id, pad_id],
        },
    )
    assert not is_err
    assert exp["passed_verification"] is True
    assert exp["reloaded"]["watertight"] is True
    assert exp["reloaded"]["boundary_edges"] == 0
    assert exp["reloaded"]["non_manifold_edges"] == 0
    assert exp["reloaded"]["duplicate_faces"] == 0


# ---------------------------------------------------------------------------
# 4. Model C Workflow (Room Scene Graph, Constraints, Hinge Sweep, Parametric)
# ---------------------------------------------------------------------------


def test_unified_tools_model_c(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """Exercise Model C tools: build_scene_graph, evaluate_constraints, measure, rotate, resize."""
    session = _make_session(official_scene, official_facts, tmp_path)
    tools = {t.name: t for t in build_unified_tools()}

    # build_scene_graph(auto_infer_room=True)
    is_err, _, sg = _call_tool(
        tools, session, "build_scene_graph", {"branch_id": "main", "auto_infer_room": True}
    )
    assert not is_err
    assert abs(sg["net_width_m"] - 4.8) <= LEN_TOL
    assert abs(sg["net_depth_m"] - 4.0) <= LEN_TOL
    assert abs(sg["wall_height_m"] - 3.0) <= LEN_TOL
    sm_path = session.out_dir / sg["spatial_map_path"]
    assert sm_path.exists()

    # Verify load_pretrained_spatial_map reloads cleanly into a fresh session
    session2 = _make_session(official_scene, official_facts, tmp_path / "reload")
    session2.load_pretrained_spatial_map(sm_path)
    assert session2.frame is not None
    assert abs(session2.frame.net_width_m - sg["net_width_m"]) < 1e-4
    assert session2.scene_graph is not None
    assert len(session2.openings) == len(sg["openings"])

    chair_id = session.roles["chair"][0]
    floor_id = session.roles["floor"][0]
    door_leaf_id = session.roles["door_leaf"][0]
    door_handle_id = session.roles["door_handle"][0]
    left_wall_id = session.frame.left_wall_id
    assert left_wall_id is not None

    # evaluate_constraints(query_margins=True)
    is_err, _, ev = _call_tool(
        tools,
        session,
        "evaluate_constraints",
        {"branch_id": "main", "query_margins": True, "min_door_clearance_m": 1.0},
    )
    assert not is_err
    assert len(ev["results"]) == 4
    assert ev["feasible_margins"] is not None
    assert len(ev["feasible_margins"]) == 1

    # measure_relation: chair vs floor -> face_contact
    is_err, _, rel = _call_tool(
        tools,
        session,
        "measure_relation",
        {"part_a": chair_id, "part_b": floor_id, "branch_id": "main"},
    )
    assert not is_err
    assert rel["topology"] == "face_contact"
    assert rel["contact_area_m2"] > 0.0
    assert rel["intersection_volume_m3"] == 0.0

    # query_slab_contact + compare_shapes + split_components + annotate_part
    is_err, _, qsc = _call_tool(
        tools,
        session,
        "query_slab_contact",
        {"target_id": door_leaf_id, "slab_id": left_wall_id},
    )
    assert not is_err
    assert "surface_gap_m" in qsc

    is_err, _, cmp = _call_tool(
        tools, session, "compare_shapes", {"part_a": chair_id, "part_b": chair_id}
    )
    assert not is_err
    assert cmp["relation"] == "congruent"

    is_err, _, sc = _call_tool(tools, session, "split_components", {"part_id": chair_id})
    assert not is_err
    assert sc["component_count"] >= 1

    is_err, _, ann = _call_tool(
        tools,
        session,
        "annotate_part",
        {"target_id": chair_id, "label": "chair", "evidence": "resting on floor"},
    )
    assert not is_err
    assert ann["role"] == "chair"

    # sweep_collision(mode="rotate", infer_hinge)
    is_err, _, rot_sw = _call_tool(
        tools,
        session,
        "sweep_collision",
        {
            "branch_id": "main",
            "moving_part_ids": [door_leaf_id, door_handle_id],
            "obstacle_part_ids": [chair_id],
            "mode": "rotate",
            "infer_hinge_slab_id": door_leaf_id,
            "infer_hinge_handle_id": door_handle_id,
            "infer_hinge_wall_id": left_wall_id,
            "start_deg": 0.0,
            "end_deg": 90.0,
            "step_deg": 1.0,
        },
    )
    assert not is_err
    assert rot_sw["hinge_info"] is not None
    assert "collision_free" in rot_sw
    assert rot_sw["min_clearance_m"] is not None

    # fork_branch + edit_geometry(parametric_resize)
    is_err, _, _ = _call_tool(
        tools, session, "fork_branch", {"from_branch": "main", "new_branch": "resized"}
    )
    assert not is_err
    is_err, _, par = _call_tool(
        tools,
        session,
        "edit_geometry",
        {
            "branch_id": "resized",
            "op": "parametric_resize",
            "target_net_width_m": 6.0,
            "window_shape": "circle",
        },
    )
    assert not is_err
    assert abs(par["net_width_m"] - 6.0) < LEN_TOL
    assert par["window_shape"] == "circle"
    assert par["all_watertight"] is True
    assert par["all_checks_pass"] is True
    assert abs(session.frame.net_width_m - 6.0) < LEN_TOL

    # render_view(top) + read_kb + finish
    room_pids = list(official_facts.parts_in_group(sg["room_group_id"]))
    is_err, _, rv_top = _call_tool(
        tools,
        session,
        "render_view",
        {
            "branch_id": "resized",
            "view_type": "top",
            "part_ids": [pf.part_id for pf in room_pids],
        },
    )
    assert not is_err
    _assert_valid_png(rv_top["image_path"], session.out_dir)

    is_err, kb_text, _ = _call_tool(tools, session, "read_kb", {"name": "identify"})
    assert not is_err
    assert len(kb_text) > 20

    is_err, _, fin = _call_tool(
        tools, session, "finish", {"report": "# Done", "summary": "All verified"}
    )
    assert not is_err
    assert fin["summary"] == "All verified"
