"""Regression & invariance tests for Task 02 and Task 08."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import trimesh

from aigeo.facts import extract_scene_facts
from aigeo.io import RawPart, RawScene
from aigeo.spatial_map import rotate_part_around_axis
from aigeo.tasks.t02 import analyze_mesh_contact, run_t02
from aigeo.tasks.t08 import run_t08


def _make_box_mesh(
    min_xyz: tuple[float, float, float], max_xyz: tuple[float, float, float]
) -> tuple[np.ndarray, np.ndarray]:
    lo = np.asarray(min_xyz, dtype=np.float64)
    hi = np.asarray(max_xyz, dtype=np.float64)
    ext = hi - lo
    center = 0.5 * (lo + hi)
    tf = np.eye(4, dtype=np.float64)
    tf[:3, 3] = center
    mesh = trimesh.creation.box(extents=ext, transform=tf)
    return np.asarray(mesh.vertices, dtype=np.float64), np.asarray(mesh.faces, dtype=np.int64)


def _rigidly_transform_scene(
    scene: RawScene,
    axis: np.ndarray,
    angle_deg: float,
    translation_m: tuple[float, float, float],
) -> RawScene:
    pivot = np.zeros(3, dtype=np.float64)
    t_vec = np.asarray(translation_m, dtype=np.float64)
    out_parts: list[RawPart] = []
    for part in scene.parts:
        rp = rotate_part_around_axis(part, pivot, axis, angle_deg)
        verts = np.array(rp.vertices + t_vec[None, :], dtype=np.float64, copy=True)
        verts.setflags(write=False)
        out_parts.append(RawPart(part_id=part.part_id, vertices=verts, faces=rp.faces))
    return RawScene(parts=tuple(out_parts), source_format=scene.source_format)


def test_t02_standard_and_replay(official_scene: RawScene, tmp_path: Path) -> None:
    std_dir = tmp_path / "t02_std"
    rec = run_t02(scene=official_scene, out_dir=std_dir, variant="standard")
    assert rec["passed_acceptance"] is True
    assert (std_dir / "facts.json").exists()
    assert (std_dir / "trace.jsonl").exists()
    assert (std_dir / "report.md").exists()
    assert (std_dir / "result.json").exists()
    assert rec["provenance"]["checked_numbers"] > 0

    # Verify all 5 Model A positions
    positions = rec["model_a_positions"]
    assert len(positions) == 5
    expected_rels = ["inside", "tangent_inside", "intersecting", "tangent_outside", "outside"]
    assert [p["relation"] for p in positions] == expected_rels

    # d=0.00: inside, boundary clearance 0.25 m, V_out = 0
    assert math.isclose(positions[0]["boundary_distance_m"], 0.25, abs_tol=1e-3)
    assert positions[0]["outside_volume_m3"] <= 1e-6

    # d=0.25: tangent_inside, boundary clearance 0.00 m, V_out = 0
    assert positions[1]["boundary_distance_m"] <= 1e-3
    assert positions[1]["outside_volume_m3"] <= 1e-6

    # d=0.75: intersecting, both V_in > 0 and V_out > 0 matching analytic cap (<0.3%)
    assert positions[2]["inside_volume_m3"] > 3.5
    assert positions[2]["outside_volume_m3"] > 0.6
    assert positions[2]["inside_vol_diff_pct_of_sphere"] < 0.3
    assert positions[2]["outside_vol_diff_pct_of_sphere"] < 0.3

    # d=2.25: tangent_outside, gap = 0.00 m, V_in = 0
    assert positions[3]["boundary_distance_m"] <= 1e-3
    assert positions[3]["inside_volume_m3"] <= 1e-6

    # d=2.75: outside, gap = 0.50 m, V_in = 0
    assert math.isclose(positions[4]["boundary_distance_m"], 0.50, abs_tol=1e-3)
    assert positions[4]["inside_volume_m3"] <= 1e-6

    # Verify Model C chair contacts
    contacts = {c["target_label"]: c for c in rec["model_c_contacts"]}
    assert "floor" in contacts
    assert "door_leaf" in contacts
    floor_c = contacts["floor"]
    assert floor_c["face_contact"] is True
    assert floor_c["solid_overlap"] is False
    assert floor_c["face_contact_area_m2"] > 0.01
    for label, c in contacts.items():
        if label != "floor":
            assert c["face_contact"] is False
            assert c["solid_overlap"] is False
            assert c["edge_or_vertex_contact"] is False

    # Replay parity check
    rep_dir = tmp_path / "t02_rep"
    rep = run_t02(
        scene=official_scene,
        out_dir=rep_dir,
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True
    assert rep["mode"] == "replay"
    assert [p["relation"] for p in rep["model_a_positions"]] == expected_rels


def test_t02_synthetic_edge_vertex_face_and_overlap_contacts() -> None:
    va, fa = _make_box_mesh((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))

    # 1. Edge-only contact: two cubes sharing only the line segment x=1, y=1, z in [0, 1]
    vb_edge, fb_edge = _make_box_mesh((1.0, 1.0, 0.0), (2.0, 2.0, 1.0))
    res_edge = analyze_mesh_contact(va, fa, vb_edge, fb_edge)
    assert res_edge["solid_overlap"] is False
    assert res_edge["face_contact"] is False
    assert res_edge["edge_or_vertex_contact"] is True
    assert res_edge["contact_type"] == "edge_or_vertex_contact"
    assert res_edge["face_contact_area_m2"] == 0.0

    # 2. Vertex-only contact: two cubes sharing only corner (1, 1, 1)
    vb_vtx, fb_vtx = _make_box_mesh((1.0, 1.0, 1.0), (2.0, 2.0, 2.0))
    res_vtx = analyze_mesh_contact(va, fa, vb_vtx, fb_vtx)
    assert res_vtx["solid_overlap"] is False
    assert res_vtx["face_contact"] is False
    assert res_vtx["edge_or_vertex_contact"] is True
    assert res_vtx["contact_type"] == "edge_or_vertex_contact"

    # 3. True face contact: two cubes sharing face x=1 (1.0 m^2)
    vb_face, fb_face = _make_box_mesh((1.0, 0.0, 0.0), (2.0, 1.0, 1.0))
    res_face = analyze_mesh_contact(va, fa, vb_face, fb_face)
    assert res_face["solid_overlap"] is False
    assert res_face["face_contact"] is True
    assert res_face["edge_or_vertex_contact"] is False
    assert res_face["contact_type"] == "face_contact"
    assert math.isclose(res_face["face_contact_area_m2"], 1.0, abs_tol=1e-4)

    # 4. Solid overlap: penetrating half-unit (0.5 m^3)
    vb_ov, fb_ov = _make_box_mesh((0.5, 0.0, 0.0), (1.5, 1.0, 1.0))
    res_ov = analyze_mesh_contact(va, fa, vb_ov, fb_ov)
    assert res_ov["solid_overlap"] is True
    assert res_ov["face_contact"] is False
    assert res_ov["contact_type"] == "solid_overlap"
    assert math.isclose(res_ov["solid_overlap_volume_m3"], 0.5, abs_tol=1e-4)


def test_t08_standard_and_replay(official_scene: RawScene, tmp_path: Path) -> None:
    std_dir = tmp_path / "t08_std"
    rec = run_t08(scene=official_scene, out_dir=std_dir, variant="standard")
    assert rec["passed_acceptance"] is True
    assert (std_dir / "facts.json").exists()
    assert (std_dir / "trace.jsonl").exists()
    assert (std_dir / "report.md").exists()
    assert (std_dir / "result.json").exists()
    assert rec["provenance"]["checked_numbers"] > 0

    # Original GLB door leaf angle should match ~65 deg along 0->90 inward sweep
    assert math.isclose(rec["door_geometry"]["orig_angle_deg"], 65.0, abs_tol=0.1)

    # State 1 (original chair): no contact, no overlap
    s1 = rec["state1"]
    assert s1["first_contact_angle_deg"] is None
    assert s1["overlap_intervals_deg"] == []
    assert s1["has_contact"] is False
    assert s1["has_overlap"] is False
    assert s1["min_surface_gap_m"] > 0.05

    # State 2 (chair at u=0.55, v=0.95): door leaf contacts & overlaps chair, handle clears
    s2 = rec["state2"]
    assert s2["has_contact"] is True
    assert s2["has_overlap"] is True
    assert s2["contact_trigger"] == "door_leaf"
    assert s2["overlap_triggers"] == ["door_leaf"]
    assert math.isclose(s2["first_contact_angle_deg"], 20.91, abs_tol=0.1)
    assert len(s2["overlap_intervals_deg"]) == 1
    iv_start, iv_end = s2["overlap_intervals_deg"][0]
    assert math.isclose(iv_start, 20.99, abs_tol=0.1)
    assert math.isclose(iv_end, 77.12, abs_tol=0.1)
    assert s2["door_handle"]["has_contact"] is False
    assert s2["door_handle"]["has_overlap"] is False

    # Replay parity check
    rep_dir = tmp_path / "t08_rep"
    rep = run_t08(
        scene=official_scene,
        out_dir=rep_dir,
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True
    assert rep["mode"] == "replay"
    assert rep["state2"]["first_contact_angle_deg"] == s2["first_contact_angle_deg"]
    assert rep["state2"]["overlap_intervals_deg"] == s2["overlap_intervals_deg"]


def test_t08_rigid_rotation_and_translation_invariance(
    official_scene: RawScene, tmp_path: Path
) -> None:
    base_dir = tmp_path / "t08_base"
    base = run_t08(scene=official_scene, out_dir=base_dir, variant="base")
    assert base["passed_acceptance"] is True

    facts = extract_scene_facts(official_scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    rot_scene = _rigidly_transform_scene(
        official_scene, up, angle_deg=37.0, translation_m=(1.75, -0.80, 2.30)
    )

    rot_dir = tmp_path / "t08_rot37"
    rot = run_t08(scene=rot_scene, out_dir=rot_dir, variant="rot37")
    assert rot["passed_acceptance"] is True

    assert (
        abs(rot["door_geometry"]["orig_angle_deg"] - base["door_geometry"]["orig_angle_deg"]) <= 0.1
    )
    assert rot["state1"]["first_contact_angle_deg"] is None
    assert rot["state1"]["overlap_intervals_deg"] == []
    assert abs(rot["state1"]["min_surface_gap_m"] - base["state1"]["min_surface_gap_m"]) <= 1e-3

    assert rot["state2"]["first_contact_angle_deg"] is not None
    assert (
        abs(
            float(rot["state2"]["first_contact_angle_deg"])
            - float(base["state2"]["first_contact_angle_deg"])
        )
        <= 0.1
    )
    assert len(rot["state2"]["overlap_intervals_deg"]) == len(
        base["state2"]["overlap_intervals_deg"]
    )
    for (rs, re), (bs, be) in zip(
        rot["state2"]["overlap_intervals_deg"],
        base["state2"]["overlap_intervals_deg"],
        strict=True,
    ):
        assert abs(rs - bs) <= 0.1
        assert abs(re - be) <= 0.1
