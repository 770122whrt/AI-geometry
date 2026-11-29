"""Unit tests for universal neutral 3D renderer and motion/parametric primitives."""

from __future__ import annotations

import ast
import json
import time
from pathlib import Path

import numpy as np
import pytest
import trimesh
from PIL import Image

from aigeo.facts import SceneFacts
from aigeo.io import RawPart, RawScene
from aigeo.kernel import LEN_TOL
from aigeo.spatial_map import BranchStore, place_part_at_uv
from aigeo.spatial_map.motion import (
    ParametricEnclosureModel,
    infer_hinge_axis,
    linear_sweep_collision,
    rotational_sweep_collision,
    translate_parts_along,
)
from aigeo.spatial_map.render import render_scene_view
from aigeo.tasks.t09 import identify_room_pure_geometry
from aigeo.tasks.t10 import extract_pad_sockets, find_model_b_parts

REPO_ROOT = Path(__file__).resolve().parents[2]


def _assert_valid_png(path: Path, expected_w: int, expected_h: int) -> None:
    assert path.exists(), f"Missing PNG: {path}"
    assert path.stat().st_size > 1024, f"PNG too small: {path}"
    with Image.open(path) as img:
        assert img.format == "PNG"
        assert img.width == expected_w
        assert img.height == expected_h
        arr = np.asarray(img.convert("RGB"), dtype=np.uint8)
        assert float(arr.std()) > 5.0, f"PNG appears blank/flat: {path}"


def _make_box_part(
    part_id: str,
    center: tuple[float, float, float],
    extents: tuple[float, float, float],
) -> RawPart:
    tm = trimesh.creation.box(extents=extents)
    verts = np.array(tm.vertices + np.asarray(center, dtype=np.float64)[None, :], dtype=np.float64)
    faces = np.array(tm.faces, dtype=np.int64)
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


def _find_model_groups(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> tuple[list[RawPart], list[RawPart], list[RawPart], str, str]:
    """Identify Model A (sphere+cube), Model B (rocket+pad), and Model C (room) groups."""
    rocket_id, pad_id = find_model_b_parts(official_scene, official_facts)
    model_b_ids = {rocket_id, pad_id}

    room_group = max(official_facts.groups, key=lambda g: len(g.part_ids))
    model_c_parts = [official_scene.get(pid) for pid in room_group.part_ids]

    model_b_parts = [official_scene.get(rocket_id), official_scene.get(pad_id)]

    model_a_group = next(
        g
        for g in official_facts.groups
        if g.group_id != room_group.group_id and not (set(g.part_ids) & model_b_ids)
    )
    model_a_parts = [official_scene.get(pid) for pid in model_a_group.part_ids]
    return model_a_parts, model_b_parts, model_c_parts, rocket_id, pad_id


def test_spatial_map_one_way_dag_imports() -> None:
    """Verify render.py and motion.py strictly obey the one-way DAG (no agent/tasks/eval)."""
    forbidden = ("aigeo.agent", "aigeo.tasks", "aigeo.eval")
    for rel in ("src/aigeo/spatial_map/render.py", "src/aigeo/spatial_map/motion.py"):
        src = (REPO_ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden), (
                        f"Forbidden import {alias.name} in {rel}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden), (
                    f"Forbidden import {node.module} in {rel}"
                )


def test_render_scene_view_models_a_b_c(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """Test universal neutral renderer across Model A, Model B, and Model C views."""
    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    model_a, model_b, model_c, _rocket_id, pad_id = _find_model_groups(
        official_scene, official_facts
    )

    # Model A (sphere + cube, >16k tris): iso, front, slice — verify fast (< 0.5s) & valid
    for view in ("iso", "front", "slice"):
        out = tmp_path / f"model_a_{view}.png"
        t0 = time.perf_counter()
        meta = render_scene_view(
            model_a,
            up,
            view,
            out,
            highlight_ids=[model_a[0].part_id],
            title=f"Model A {view}",
            width=800,
            height=600,
        )
        elapsed = time.perf_counter() - t0
        assert elapsed < 0.5, f"Model A {view} render took {elapsed:.3f}s (>= 0.5s)"
        assert meta["path"] == str(out)
        assert meta["view_type"] == view
        assert meta["part_count"] == len(model_a)
        assert meta["size_px"] == [800, 600]
        if view == "slice":
            assert meta["slice_height_m"] is not None
        else:
            assert meta["slice_height_m"] is None
        _assert_valid_png(out, 800, 600)

    # Model B (rocket + launchpad): iso, side, top, and slice at pad_top - 0.15 m
    pad_part = official_scene.get(pad_id)
    pad_feat = extract_pad_sockets(pad_part, up)
    assert pad_feat is not None
    socket_slice_h = pad_feat.pad_top_h_m - 0.15

    for view in ("iso", "side", "top", "slice"):
        out = tmp_path / f"model_b_{view}.png"
        meta = render_scene_view(
            model_b,
            up,
            view,
            out,
            slice_height_m=socket_slice_h if view == "slice" else None,
            highlight_ids=[pad_id],
            title=f"Model B {view}",
            width=960,
            height=720,
        )
        assert meta["view_type"] == view
        assert meta["part_count"] == len(model_b)
        assert meta["size_px"] == [960, 720]
        if view == "slice":
            assert abs(meta["slice_height_m"] - socket_slice_h) < 1e-5
        _assert_valid_png(out, 960, 720)

    # Model C (room): iso, top
    for view in ("iso", "top"):
        out = tmp_path / f"model_c_{view}.png"
        meta = render_scene_view(
            model_c,
            up,
            view,
            out,
            title=f"Model C {view}",
            width=960,
            height=720,
        )
        assert meta["view_type"] == view
        assert meta["part_count"] == len(model_c)
        assert meta["size_px"] == [960, 720]
        _assert_valid_png(out, 960, 720)

    with pytest.raises(ValueError, match="Unsupported view_type"):
        render_scene_view(model_a, up, "invalid", tmp_path / "bad.png")  # type: ignore[arg-type]


def test_linear_sweep_collision_free_and_colliding() -> None:
    """Test linear_sweep_collision for both collision-free descent and colliding descent."""
    obstacle = _make_box_part("obs_01", center=(0.0, 0.5, 0.0), extents=(1.0, 1.0, 1.0))
    mover = _make_box_part("mov_01", center=(0.0, 2.5, 0.0), extents=(0.6, 0.6, 0.6))
    down = np.array([0.0, -1.0, 0.0], dtype=np.float64)

    # 1. Collision-free descent stopping 0.20 m above obstacle top (y=1.0 vs mover bottom y=1.2)
    res_free = linear_sweep_collision(
        [mover],
        [obstacle],
        down,
        distance_m=1.0,
        num_steps=20,
        critical_distances_m=[0.5, 0.99],
    )
    assert res_free["collision_free"] is True
    assert res_free["collision_step_count"] == 0
    assert res_free["first_collision_distance_m"] is None
    assert res_free["max_intersection_vol_m3"] == 0.0
    assert res_free["final_intersection_vol_m3"] == 0.0
    assert res_free["steps_evaluated"] >= 21
    assert abs(res_free["min_surface_distance_m"] - 0.20) < 1e-4
    # Must remain JSON-serializable
    json.dumps(res_free)

    moved_free = translate_parts_along([mover], down, 1.0)
    assert len(moved_free) == 1
    assert abs(float(moved_free[0].vertices[:, 1].min()) - 1.2) < 1e-6

    # 2. Colliding descent: mover starts at y in [2.2, 2.8], descends 1.6 m -> penetrates 0.4 m
    res_hit = linear_sweep_collision(
        [mover],
        [obstacle],
        down,
        distance_m=1.6,
        num_steps=32,
        critical_distances_m=[1.2, 1.25],
    )
    assert res_hit["collision_free"] is False
    assert res_hit["collision_step_count"] > 0
    assert res_hit["first_collision_distance_m"] is not None
    assert 1.19 <= res_hit["first_collision_distance_m"] <= 1.26
    expected_final_vol = 0.6 * 0.6 * 0.4
    assert abs(res_hit["final_intersection_vol_m3"] - expected_final_vol) < 1e-4
    assert res_hit["max_intersection_vol_m3"] >= res_hit["final_intersection_vol_m3"] - 1e-6
    assert res_hit["min_surface_distance_m"] == 0.0


def test_infer_hinge_and_rotational_sweep_official_model_c(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    """Verify hinge inference and rotational sweep on Model C door+handle against chair."""
    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    frame, _openings, _regs, roles = identify_room_pure_geometry(official_scene, official_facts)

    door_leaf = official_scene.get(roles["door_leaf"][0])
    door_handle = official_scene.get(roles["door_handle"][0])
    chair = official_scene.get(roles["chair"][0])
    assert frame.left_wall_id is not None
    left_wall = official_scene.get(frame.left_wall_id)

    hinge = infer_hinge_axis(door_leaf, door_handle, up, wall_part=left_wall)
    assert abs(hinge["current_angle_deg"] - 65.0) < 0.05
    assert abs(hinge["slab_width_m"] - 0.88) < 1e-3
    assert abs(hinge["slab_thickness_m"] - 0.04) < 1e-3
    json.dumps(hinge)

    # State 1 (original chair position): collision-free 0->90 deg with min clearance ~0.0835 m
    sweep_s1 = rotational_sweep_collision(
        [door_leaf, door_handle],
        [chair],
        hinge["pivot_world"],
        hinge["axis_world"],
        0.0,
        90.0,
        step_deg=0.5,
        refine_tol_deg=0.005,
        current_angle_deg=hinge["current_angle_deg"],
    )
    assert sweep_s1["collision_free"] is True
    assert sweep_s1["has_contact"] is False
    assert sweep_s1["has_overlap"] is False
    assert sweep_s1["first_contact_angle_deg"] is None
    assert sweep_s1["overlap_intervals_deg"] == []
    assert abs(sweep_s1["min_clearance_m"] - 0.083529) < 0.002
    json.dumps(sweep_s1)

    # State 2 (chair moved into swing arc at (0.55, 0.95)): detects contact + overlap interval
    chair_s2 = place_part_at_uv(chair, frame, 0.55, 0.95)
    sweep_s2 = rotational_sweep_collision(
        [door_leaf, door_handle],
        [chair_s2],
        hinge["pivot_world"],
        hinge["axis_world"],
        0.0,
        90.0,
        step_deg=0.5,
        refine_tol_deg=0.005,
        current_angle_deg=hinge["current_angle_deg"],
    )
    assert sweep_s2["collision_free"] is False
    assert sweep_s2["has_contact"] is True
    assert sweep_s2["has_overlap"] is True
    assert sweep_s2["first_contact_angle_deg"] is not None
    assert 0.0 < sweep_s2["first_contact_angle_deg"] < 90.0
    assert sweep_s2["overlap_start_deg"] is not None
    assert sweep_s2["overlap_end_deg"] is not None
    assert sweep_s2["overlap_start_deg"] < sweep_s2["overlap_end_deg"]
    assert sweep_s2["max_overlap_volume_m3"] > 0.0


def test_parametric_enclosure_model_continuous_sequence(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    """Test ParametricEnclosureModel 4.8 -> 6.0 rect -> 6.0 circle -> 5.4 circle on Model C."""
    frame, openings, _regs, roles = identify_room_pure_geometry(official_scene, official_facts)
    assert abs(frame.net_width_m - 4.8) < LEN_TOL

    branches = BranchStore(official_scene)
    branches.fork("main", "parametric_work", note="continuous parametric test")

    model = ParametricEnclosureModel.from_scene(official_scene, frame, roles, openings)
    assert abs(model.current_net_width_m - 4.8) < LEN_TOL
    assert model.current_window_shape == "rect"

    # Step 1: widen 4.8 -> 6.0 rect
    v1 = model.apply(
        branches,
        "parametric_work",
        target_net_width_m=6.0,
        window_shape="rect",
        step_label="widen_6_0_rect",
    )
    assert v1["all_checks_pass"] is True
    assert v1["all_watertight"] is True
    assert abs(v1["net_width_m"] - 6.0) <= LEN_TOL
    assert v1["window_shape"] == "rect"
    assert abs(v1["window_center_u_m"] - 3.0) <= LEN_TOL

    # Step 2: 6.0 rect -> 6.0 circle (equal-area circular window)
    v2 = model.apply(
        branches,
        "parametric_work",
        target_net_width_m=6.0,
        window_shape="circle",
        step_label="circle_6_0",
    )
    assert v2["all_checks_pass"] is True
    assert v2["all_watertight"] is True
    assert abs(v2["net_width_m"] - 6.0) <= LEN_TOL
    assert v2["window_shape"] == "circle"
    assert v2["window_circularity"] >= 0.995
    assert v2["area_rel_err_pct"] < 0.5
    assert abs(v2["window_center_u_m"] - 3.0) <= LEN_TOL

    # Step 3: 6.0 circle -> 5.4 circle (continuous narrowing preserving circle window)
    v3 = model.apply(
        branches,
        "parametric_work",
        target_net_width_m=5.4,
        window_shape="circle",
        step_label="circle_5_4",
    )
    assert v3["all_checks_pass"] is True
    assert v3["all_watertight"] is True
    assert abs(v3["net_width_m"] - 5.4) <= LEN_TOL
    assert v3["window_shape"] == "circle"
    assert v3["window_circularity"] >= 0.995
    assert abs(v3["window_center_u_m"] - 2.7) <= LEN_TOL

    # Verify 'main' branch was never mutated
    orig_floor = branches.get_part("main", model.spec.floor_id)
    orig_local = frame.world_to_local(orig_floor.vertices)
    assert abs(float(orig_local[:, 0].max() - orig_local[:, 0].min()) - 4.8) <= LEN_TOL

    # Verify history and spec serialization
    assert len(model.history) == 4
    json.dumps(model.to_spec_dict())
