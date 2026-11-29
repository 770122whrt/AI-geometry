"""Generalization test suite (Brief #1): resized/narrow rooms, Z-up+yaw, Model A scaling."""

from __future__ import annotations

import math
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

from aigeo.agent import (
    AssistantMessage,
    Context,
    ScriptedProvider,
    ToolCall,
    UserMessage,
    agent_loop,
)
from aigeo.eval import build_narrow_room_scene, merge_parts_into_one
from aigeo.facts import extract_scene_facts
from aigeo.io import RawPart, RawScene
from aigeo.kernel import LEN_TOL
from aigeo.spatial_map import build_room_frame
from aigeo.tasks.t03a import run_t03a
from aigeo.tasks.t04 import run_t04_agent
from aigeo.tasks.t05 import run_t05_agent
from aigeo.tasks.t07 import run_t07
from aigeo.tasks.t09 import T09Session, _make_t09_tools, identify_room_pure_geometry, run_t09


def _box_part(
    part_id: str,
    extents: tuple[float, float, float],
    center: tuple[float, float, float],
) -> RawPart:
    mesh = trimesh.creation.box(extents=extents)
    mesh.apply_translation(center)
    v = np.array(mesh.vertices, dtype=np.float64, copy=True)
    f = np.array(mesh.faces, dtype=np.int64, copy=True)
    v.setflags(write=False)
    f.setflags(write=False)
    return RawPart(part_id=part_id, vertices=v, faces=f)


def _subtract_box(
    part_id: str,
    outer_ext: tuple[float, float, float],
    outer_ctr: tuple[float, float, float],
    hole_ext: tuple[float, float, float],
    hole_ctr: tuple[float, float, float],
) -> RawPart:
    b1 = trimesh.creation.box(extents=outer_ext)
    b1.apply_translation(outer_ctr)
    b2 = trimesh.creation.box(extents=hole_ext)
    b2.apply_translation(hole_ctr)
    m1 = m3.Manifold(
        m3.Mesh(
            vert_properties=np.asarray(b1.vertices, dtype=np.float32),
            tri_verts=np.asarray(b1.faces, dtype=np.uint32),
        )
    )
    m2 = m3.Manifold(
        m3.Mesh(
            vert_properties=np.asarray(b2.vertices, dtype=np.float32),
            tri_verts=np.asarray(b2.faces, dtype=np.uint32),
        )
    )
    tm = (m1 - m2).to_mesh()
    v = np.array(tm.vert_properties[:, :3], dtype=np.float64, copy=True)
    f = np.array(tm.tri_verts, dtype=np.int64, copy=True)
    v.setflags(write=False)
    f.setflags(write=False)
    return RawPart(part_id=part_id, vertices=v, faces=f)


def _build_resized_custom_room() -> RawScene:
    """Build a 6.20 x 5.10 x 3.40 m room (wall thick 0.25 m) with door, window, picture, chair."""
    w, d, h, t = 6.20, 5.10, 3.40, 0.25
    # Floor: x in [0, w], y in [-0.15, 0], z in [-d, 0] (u=+x, v=-z, up=+y)
    floor = _box_part("q01", (w, 0.15, d), (w / 2, -0.075, -d / 2))
    # Left wall with door cutout 1.10 x 2.20 m at v in [0.60, 1.70] -> z in [-1.70, -0.60]
    left = _subtract_box(
        "q02", (t, h, d), (-t / 2, h / 2, -d / 2), (t + 0.2, 2.20, 1.10), (-t / 2, 1.10, -1.15)
    )
    # Back wall with elevated window cutout 1.60 x 1.30 m at u in [2.30, 3.90], h in [1.00, 2.30]
    back = _subtract_box(
        "q03",
        (w + 2 * t, h, t),
        (w / 2, h / 2, -d - t / 2),
        (1.60, 1.30, t + 0.2),
        (3.10, 1.65, -d - t / 2),
    )
    # Solid right wall
    right = _box_part("q04", (t, h, d), (w + t / 2, h / 2, -d / 2))
    # Window frame embedded in back wall opening
    win_frame = _subtract_box(
        "q05",
        (1.60, 1.30, 0.28),
        (3.10, 1.65, -d - t / 2),
        (1.40, 1.10, 0.34),
        (3.10, 1.65, -d - t / 2),
    )
    # Picture frame mounted on solid right wall (no opening behind)
    pic_frame = _subtract_box(
        "q06",
        (0.08, 1.00, 1.30),
        (w - 0.04, 1.80, -2.50),
        (0.14, 0.80, 1.10),
        (w - 0.04, 1.80, -2.50),
    )
    # Chair resting on floor at u=0.80, v=1.20 (footprint u in [0.55, 1.05], door dist = 0.55 m)
    chair = _box_part("q07", (0.50, 0.92, 0.52), (0.80, 0.46, -1.20))
    return RawScene(parts=(floor, left, back, right, win_frame, pic_frame, chair))


def test_generalization_resized_room_end_to_end_no_roles(tmp_path: Path) -> None:
    """Custom 6.20 x 5.10 x 3.40 m room works across t09 -> t04 -> t05 with ZERO --roles file."""
    custom_scene = _build_resized_custom_room()

    rec09 = run_t09(
        scene=custom_scene,
        out_dir=tmp_path / "gen_t09",
        variant="resized_620x510",
        no_vision=True,
        expected_room_dims=(6.20, 5.10, 3.40, 0.25),
    )
    assert rec09["passed_acceptance"] is True
    assert "window_frame" in rec09["roles"]
    assert "picture_frame" in rec09["roles"]
    assert "chair" in rec09["roles"]

    rec04 = run_t04_agent(
        scene=custom_scene,
        roles_path=None,
        out_dir=tmp_path / "gen_t04",
        variant="resized_620x510",
    )
    assert rec04["passed_acceptance"] is True
    assert rec04["statuses"]["door_clearance"] == "fail"
    assert math.isclose(rec04["door_distance_m"], 0.5500, abs_tol=LEN_TOL)

    rec05 = run_t05_agent(
        scene=custom_scene,
        out_dir=tmp_path / "gen_t05",
        positions=(("pos1", 0.80, 1.20),),
        min_door_clearance_m=1.0,
        variant="resized_620x510",
        no_vision=True,
    )
    assert rec05["passed_acceptance"] is True
    assert rec05["branch_checks"]["pos1_fix"]["all_pass"] is True


def test_generalization_narrow_room_pure_geometry_without_roles(official_scene: RawScene) -> None:
    """Narrow 1.20 m room (back wall length 1.60 m) is identified purely from geometry."""
    facts = extract_scene_facts(official_scene)
    frame, _ops, _ids, roles = identify_room_pure_geometry(official_scene, facts)
    chair = official_scene.get(roles["chair"][0])
    narrow_scene, _ = build_narrow_room_scene(chair, frame, net_width_m=1.20)

    n_facts = extract_scene_facts(narrow_scene)
    n_frame, n_ops, _n_ids, n_roles = identify_room_pure_geometry(narrow_scene, n_facts)
    assert abs(n_frame.net_width_m - 1.20) <= LEN_TOL
    assert abs(n_frame.net_depth_m - 4.00) <= LEN_TOL
    assert len(n_roles["wall"]) == 3
    assert len(n_ops) == 1
    assert n_ops[0].touches_floor is True


def test_generalization_z_up_47deg_yaw_and_translation(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """Full Z-up (Rx 90 deg) + 47 deg yaw + translation preserves t09, t04, and t03a values."""
    rot = (
        Rotation.from_euler("z", 47.0, degrees=True) * Rotation.from_euler("x", 90.0, degrees=True)
    ).as_matrix()
    shift = np.array([15.3, -8.4, 22.1], dtype=np.float64)
    xformed = []
    for p in official_scene.parts:
        v = (p.vertices @ rot.T + shift[None, :]).astype(np.float64)
        v.setflags(write=False)
        xformed.append(RawPart(part_id=p.part_id, vertices=v, faces=p.faces))
    zup_scene = RawScene(parts=tuple(xformed), source_format="usd_zup_sim")

    rec09 = run_t09(scene=zup_scene, out_dir=tmp_path / "zup_t09", no_vision=True)
    assert rec09["passed_acceptance"] is True
    assert abs(rec09["room_params_summary"]["net_width_m"] - 4.800) <= LEN_TOL
    assert abs(rec09["room_params_summary"]["net_depth_m"] - 4.000) <= LEN_TOL

    rec04 = run_t04_agent(scene=zup_scene, roles_path=None, out_dir=tmp_path / "zup_t04")
    assert rec04["passed_acceptance"] is True
    assert abs(rec04["door_distance_m"] - 0.4700) <= LEN_TOL

    rec03a = run_t03a(scene=zup_scene, out_dir=tmp_path / "zup_t03a", target_area_m2=1.0)
    assert rec03a["passed_acceptance"] is True
    assert abs(rec03a["cube_volume_m3"] - 15.625) <= 1e-3


def test_generalization_resized_model_a_z_up(tmp_path: Path) -> None:
    """Resized Model A (R=1.50 m sphere, 3.60 m cube, Z-up) works in t03a and t07."""
    # Sphere R=1.50 m (diam 3.00 m) and cube 3.60 m both resting on z=0 (unique support plane +Z)
    fine_sph = trimesh.creation.uv_sphere(radius=1.50, count=[48, 48])
    fine_sph.merge_vertices()
    fine_sph.apply_translation((-3.0, 0.0, 1.50))
    cube_mesh = trimesh.creation.box(extents=(3.60, 3.60, 3.60))
    cube_mesh.apply_translation((1.5, 0.0, 1.80))

    parts = []
    for pid, mesh in (("m1", fine_sph), ("m2", cube_mesh)):
        v = np.array(mesh.vertices, dtype=np.float64, copy=True)
        f = np.array(mesh.faces, dtype=np.int64, copy=True)
        v.setflags(write=False)
        f.setflags(write=False)
        parts.append(RawPart(part_id=pid, vertices=v, faces=f))
    scene_fine = RawScene(parts=tuple(parts))

    facts = extract_scene_facts(scene_fine)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    assert abs(float(up[2]) - 1.0) < 1e-3  # uniquely inferred +Z up!

    r3 = run_t03a(scene=scene_fine, out_dir=tmp_path / "res_t03a", target_area_m2=2.0)
    assert r3["passed_acceptance"] is True
    assert math.isclose(r3["cube_volume_m3"], 3.60**3, abs_tol=1e-2)
    expected_h = 1.50 - math.sqrt(1.50**2 - 2.0 / math.pi)
    assert abs(r3["section_ideal_height_m"] - expected_h) <= LEN_TOL

    r7 = run_t07(scene=scene_fine, out_dir=tmp_path / "res_t07", cut_height_m=0.60, delta_h_m=0.80)
    assert r7["passed_acceptance"] is True
    assert math.isclose(r7["cube_reloaded"]["volume_m3"], 3.60 * 3.60 * 4.40, abs_tol=1e-2)
    assert math.isclose(r7["cube_reloaded"]["height_span_m"], 4.400, abs_tol=LEN_TOL)


def test_generalization_four_wall_ambiguity_and_t09_live_tools(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """Verify Plan D11 four-wall frame_ambiguity branch and all live t09 observation tools."""
    # 1. Four-wall closed room triggers frame_ambiguity cleanly
    floor = _box_part("f", (4.0, 0.12, 3.0), (2.0, -0.06, -1.5))
    w_l = _box_part("wl", (0.2, 3.0, 3.0), (-0.1, 1.5, -1.5))
    w_r = _box_part("wr", (0.2, 3.0, 3.0), (4.1, 1.5, -1.5))
    w_b = _box_part("wb", (4.4, 3.0, 0.2), (2.0, 1.5, -3.1))
    w_f = _box_part("wf", (4.4, 3.0, 0.2), (2.0, 1.5, 0.1))
    fr4 = build_room_frame(floor, [w_l, w_r, w_b, w_f], np.array([0.0, 1.0, 0.0]))
    assert fr4.frame_ambiguity == "four_walls_no_open_side"

    # 2. Exercise full live t09 observation toolset on merged-mesh scene
    facts = extract_scene_facts(official_scene)
    _fr, _ops, _ids, roles = identify_room_pure_geometry(official_scene, facts)
    merged = merge_parts_into_one(
        official_scene, [roles["window_frame"][0], roles["picture_frame"][0]], merged_id="p_merged"
    )
    m_facts = extract_scene_facts(merged)
    sess = T09Session(
        scene=merged,
        facts=m_facts,
        room_group_id=m_facts.groups[0].group_id,
        up_axis=np.asarray(m_facts.up_axis, dtype=np.float64),
        out_dir=tmp_path / "live_tools_test",
    )
    tools = _make_t09_tools(no_vision=True)
    provider = ScriptedProvider(
        [
            AssistantMessage(
                tool_calls=(
                    ToolCall(call_id="t1", name="read_kb", arguments={"name": "identify"}),
                    ToolCall(call_id="t2", name="list_parts", arguments={}),
                    ToolCall(
                        call_id="t3", name="describe_part", arguments={"target_id": "p_merged"}
                    ),
                    ToolCall(
                        call_id="t4", name="split_part_regions", arguments={"target_id": "p_merged"}
                    ),
                ),
                model="test-live-tools",
            ),
            AssistantMessage(
                tool_calls=(
                    ToolCall(
                        call_id="t5",
                        name="query_wall_attachment",
                        arguments={"target_id": "p_merged#r0"},
                    ),
                    ToolCall(
                        call_id="t6",
                        name="query_wall_attachment",
                        arguments={"target_id": "p_merged#r1"},
                    ),
                    ToolCall(
                        call_id="t7",
                        name="query_relation",
                        arguments={"target_a": roles["chair"][0], "target_b": roles["floor"][0]},
                    ),
                ),
                model="test-live-tools",
            ),
            AssistantMessage(
                tool_calls=(
                    ToolCall(
                        call_id="t8",
                        name="finish",
                        arguments={"report": "ok"},
                    ),
                ),
                model="test-live-tools",
            ),
        ]
    )
    ctx = Context(system_prompt="test", messages=[UserMessage.from_text("test")], tools=tools)
    res = agent_loop(ctx, provider, sess, model="test-live-tools")
    assert res.finished is True
    # One of the two split regions backs onto an elevated opening, the other onto a solid wall!
    att0 = res.tool_details_by_call_id["t5"]
    att1 = res.tool_details_by_call_id["t6"]
    assert {att0["behind_through_opening"], att1["behind_through_opening"]} == {True, False}
    assert res.tool_details_by_call_id["t7"]["a_resting_on_b"] is True

    # 3. Verify Task 09 SceneGraph spatial_map.json chains directly into t04 (no heuristics!)
    t09_dir = tmp_path / "t09_chain"
    rec09 = run_t09(scene=official_scene, out_dir=t09_dir, variant="standard", no_vision=True)
    assert rec09["passed_acceptance"] is True
    smap_p = t09_dir / "spatial_map.json"
    rec04 = run_t04_agent(
        scene=official_scene,
        spatial_map_path=smap_p,
        out_dir=tmp_path / "t04_chain",
        variant="chained",
    )
    assert rec04["passed_acceptance"] is True
