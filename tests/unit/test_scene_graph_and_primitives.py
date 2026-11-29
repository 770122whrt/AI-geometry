"""Unit tests for Phase A: shape congruence, pairwise slab contact, multi-story/4-wall frame,
and Scene Graph + t09 -> t04/t05 spatial_map chaining."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import trimesh

from aigeo.facts import (
    SceneFacts,
    analyze_slab_contact,
    compare_mesh_shapes,
    extract_scene_facts,
)
from aigeo.io import RawPart, RawScene
from aigeo.spatial_map import (
    build_room_frame,
    build_scene_graph,
    detect_story_levels,
    load_spatial_map,
    rotate_part_around_axis,
)
from aigeo.tasks.t09 import identify_room_pure_geometry


def _make_box_part(
    part_id: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float
) -> RawPart:
    mesh = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0])
    verts = np.asarray(mesh.vertices, dtype=np.float64) + np.array(
        [0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)], dtype=np.float64
    )
    faces = np.asarray(mesh.faces, dtype=np.int64)
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


def _make_chiral_part(part_id: str) -> RawPart:
    """Create a chiral (non-mirror-symmetric) 3D step shape to test rotation vs reflection."""
    # Combine 3 non-coplanar boxes forming a right-handed 3D chiral bracket
    b1 = trimesh.creation.box(extents=[1.0, 0.2, 0.2])
    b2 = trimesh.creation.box(extents=[0.2, 0.6, 0.2])
    b2.apply_translation([0.4, 0.2, 0.0])
    b3 = trimesh.creation.box(extents=[0.2, 0.2, 0.4])
    b3.apply_translation([-0.4, 0.0, 0.2])
    comb = trimesh.util.concatenate([b1, b2, b3])
    verts = np.asarray(comb.vertices, dtype=np.float64)
    faces = np.asarray(comb.faces, dtype=np.int64)
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


def test_compare_mesh_shapes_congruent_mirror_scaled_and_official_jambs(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    """Pure geometric shape comparison distinguishes congruent, mirror, scaled, and different."""
    base = _make_chiral_part("a")
    up = np.array([0.0, 1.0, 0.0], dtype=np.float64)

    # 1. Rigidly rotated + translated copy -> congruent
    rot = rotate_part_around_axis(base, np.zeros(3), up, 53.0)
    v_rot = rot.vertices + np.array([3.0, -1.5, 2.2])
    v_rot.setflags(write=False)
    rot_moved = RawPart("b_rot", v_rot, rot.faces)
    res_rot = compare_mesh_shapes(base, rot_moved)
    assert res_rot.relation == "congruent"
    assert res_rot.is_mirror_only is False

    # 2. Mirrored chiral copy (flip X) -> mirror_congruent
    v_mir = base.vertices.copy()
    v_mir[:, 0] = -v_mir[:, 0]
    v_mir.setflags(write=False)
    f_mir = base.faces[:, ::-1].copy()
    f_mir.setflags(write=False)
    mir = RawPart("b_mir", v_mir, f_mir)
    res_mir = compare_mesh_shapes(base, mir)
    assert res_mir.relation == "mirror_congruent"
    assert res_mir.is_mirror_only is True

    # 3. Uniformly 2x scaled copy -> similar_scaled
    v_sc = base.vertices * 2.0
    v_sc.setflags(write=False)
    scaled = RawPart("b_scaled", v_sc, base.faces)
    res_sc = compare_mesh_shapes(base, scaled)
    assert res_sc.relation == "similar_scaled"
    assert abs(res_sc.scale_ratio_b_over_a - 2.0) < 0.02

    # 4. Different shape -> different
    cube = _make_box_part("cube", 0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
    assert compare_mesh_shapes(base, cube).relation == "different"

    # 5. Official GLB paired door jambs are geometrically congruent
    _frame, _ops, _idents, roles = identify_room_pure_geometry(official_scene, official_facts)
    jambs = roles["door_frame_jamb"]
    assert len(jambs) == 2
    jamb_cmp = compare_mesh_shapes(official_scene.get(jambs[0]), official_scene.get(jambs[1]))
    assert jamb_cmp.relation == "congruent"


def test_pairwise_slab_contact_and_multistory_and_closed_4wall_door_anchor(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    """Verify semantic-free slab contact, 2-story clustering, and 4-wall closed room door anchor."""
    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    frame, _ops, _idents, roles = identify_room_pure_geometry(official_scene, official_facts)

    # Pairwise slab contact: window frame vs back wall (overlaps elevated through-opening)
    assert frame.back_wall_id is not None
    assert frame.right_wall_id is not None
    win_part = official_scene.get(roles["window_frame"][0])
    pic_part = official_scene.get(roles["picture_frame"][0])
    back_w = official_scene.get(frame.back_wall_id)
    right_w = official_scene.get(frame.right_wall_id)

    c_win = analyze_slab_contact(win_part, back_w, up)
    assert c_win.is_attached is True
    assert c_win.overlaps_through_opening is True
    assert c_win.opening_touches_bottom is False

    c_pic = analyze_slab_contact(pic_part, right_w, up)
    assert c_pic.is_attached is True
    assert c_pic.overlaps_through_opening is False

    # 2-story synthetic building: 2 floor slabs (y=0..0.12, y=3.12..3.24), walls, and 2 chairs
    s0 = _make_box_part("fl_0", 0.0, 4.0, 0.0, 0.12, 0.0, 4.0)
    s1 = _make_box_part("fl_1", 0.0, 4.0, 3.12, 3.24, 0.0, 4.0)
    w_a = _make_box_part("w_a", -0.2, 0.0, 0.12, 3.12, 0.0, 4.0)
    w_b = _make_box_part("w_b", 4.0, 4.2, 0.12, 3.12, 0.0, 4.0)
    w_c = _make_box_part("w_c", 0.0, 4.0, 0.12, 3.12, 4.0, 4.2)
    ch0 = _make_box_part("ch0", 1.5, 2.0, 0.12, 0.92, 1.5, 2.0)
    ch1 = _make_box_part("ch1", 1.5, 2.0, 3.24, 4.04, 1.5, 2.0)
    bldg = RawScene(parts=(s0, s1, w_a, w_b, w_c, ch0, ch1))
    bldg_facts = extract_scene_facts(bldg)
    stories = detect_story_levels(bldg, bldg_facts)
    assert len(stories) == 2
    assert stories[0].level_index == 0 and stories[1].level_index == 1
    assert abs((stories[1].elevation_m - stories[0].elevation_m) - 3.12) <= 0.05

    # Closed 4-wall room: add a solid 4th wall closing the open front of official Room C
    # Now left_wall is the ONLY wall with a floor-level door opening -> frame anchors to it!
    fl_part = official_scene.get(roles["floor"][0])
    orig_walls = [official_scene.get(wid) for wid in roles["wall"]]
    front_wall_verts = (
        np.array(
            [
                [0.0, -0.2, 0.0],
                [frame.net_width_m, -0.2, 0.0],
                [frame.net_width_m, 0.0, 0.0],
                [0.0, 0.0, 0.0],
                [0.0, -0.2, frame.wall_height_m],
                [frame.net_width_m, -0.2, frame.wall_height_m],
                [frame.net_width_m, 0.0, frame.wall_height_m],
                [0.0, 0.0, frame.wall_height_m],
            ],
            dtype=np.float64,
        )
    )
    world_v = (
        frame.origin
        + np.outer(front_wall_verts[:, 0], frame.u_axis)
        + np.outer(front_wall_verts[:, 1], frame.v_axis)
        + np.outer(front_wall_verts[:, 2], frame.up_axis)
    )
    front_faces = np.array(
        [
            [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
            [0, 1, 5], [0, 5, 4], [2, 3, 7], [2, 7, 6],
            [1, 2, 6], [1, 6, 5], [3, 0, 4], [3, 4, 7],
        ],
        dtype=np.int64,
    )
    world_v.setflags(write=False)
    front_faces.setflags(write=False)
    front_wall = RawPart("w_front_close", world_v, front_faces)
    closed_frame = build_room_frame(fl_part, [*orig_walls, front_wall], up)
    assert closed_frame.frame_ambiguity == "four_walls_anchored_to_door_wall"
    assert closed_frame.front_wall_id == frame.left_wall_id


def test_scene_graph_build_and_spatial_map_roundtrip(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """build_scene_graph emits Building->Story->Room->Assembly->Part + round-trip loading."""
    frame, openings, idents, roles = identify_room_pure_geometry(official_scene, official_facts)
    idents_dicts = [
        {
            "target_id": i.target_id,
            "source_part_id": i.source_part_id,
            "is_subregion": i.is_subregion,
            "role": i.role,
            "assembly": i.assembly,
            "host_wall_side": i.host_wall_side,
            "evidence": i.evidence,
            "missing_info": i.missing_info,
        }
        for i in idents
    ]
    sg_obj = build_scene_graph(
        scene=official_scene,
        facts=official_facts,
        room_group_id=official_facts.groups[0].group_id,
        frame=frame,
        openings=openings,
        identifications=idents_dicts,
    )
    sg = sg_obj.to_dict()
    assert len(sg_obj.stories) == 1
    node_kinds = {n["kind"] for n in sg["nodes"]}
    assert {"building", "story", "room", "assembly", "part"}.issubset(node_kinds)
    edge_rels = {e["relation"] for e in sg["edges"]}
    assert {"contains", "rests_on", "congruent_to"}.issubset(edge_rels)

    smap_path = tmp_path / "spatial_map.json"
    smap_path.write_text(
        json.dumps(
            {
                "room_group_id": official_facts.groups[0].group_id,
                "frame": frame.to_dict(),
                "openings": [o.to_dict() for o in openings],
                "identifications": idents_dicts,
                "roles": roles,
                "scene_graph": sg,
            }
        ),
        encoding="utf-8",
    )
    loaded_frame, loaded_ops, loaded_roles, _ = load_spatial_map(smap_path)
    assert abs(loaded_frame.net_width_m - 4.8) < 1e-3
    assert len(loaded_ops) == 2
    assert loaded_roles["chair"] == roles["chair"]
