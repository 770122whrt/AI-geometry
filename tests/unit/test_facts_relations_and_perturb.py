"""Unit tests for D3-S0 fixtures, D3-S1 relations, KB loader, and scene perturbations."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pytest

from aigeo.agent.kb_loader import (
    build_system_prompt,
    list_playbooks,
    load_core_kb,
    make_read_kb_tool,
    read_playbook,
)
from aigeo.eval.perturb import (
    build_narrow_room_scene,
    inject_floating_thin_frame,
    merge_parts_into_one,
    rigid_transform_scene,
)
from aigeo.facts import SceneFacts
from aigeo.facts.relations import (
    analyze_wall_attachment,
    detect_slab_through_openings,
    split_part_into_components,
)
from aigeo.io import RawPart, RawScene, part_signature
from aigeo.kernel import LEN_TOL
from aigeo.spatial_map import (
    build_room_frame,
    check_all_room_rules,
    detect_wall_openings,
    door_distance_m,
    query_feasible_margins,
    translate_part_uv,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "c_labels.json"


def _make_box_world(
    part_id: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
) -> RawPart:
    """Create a watertight axis-aligned box in world (X, Y, Z) coordinates (Y-up)."""
    verts = np.array(
        [
            [x0, y0, z0],
            [x1, y0, z0],
            [x1, y0, z1],
            [x0, y0, z1],
            [x0, y1, z0],
            [x1, y1, z0],
            [x1, y1, z1],
            [x0, y1, z1],
        ],
        dtype=np.float64,
    )
    faces = np.array(
        [
            [0, 1, 2],
            [0, 2, 3],
            [4, 6, 5],
            [4, 7, 6],
            [0, 5, 1],
            [0, 4, 5],
            [2, 7, 3],
            [2, 6, 7],
            [3, 4, 0],
            [3, 7, 4],
            [1, 6, 2],
            [1, 5, 6],
        ],
        dtype=np.int64,
    )
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


def _make_holed_wall_z(
    part_id: str,
    *,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    hx0: float,
    hx1: float,
    hy0: float,
    hy1: float,
) -> RawPart:
    """Create a watertight vertical wall parallel to XY with an interior through-opening (Y-up)."""
    ring_xy = [
        (x0, y0),
        (x1, y0),
        (x1, y1),
        (x0, y1),
        (hx0, hy0),
        (hx1, hy0),
        (hx1, hy1),
        (hx0, hy1),
    ]
    verts = np.array(
        [[x, y, z0] for (x, y) in ring_xy] + [[x, y, z1] for (x, y) in ring_xy],
        dtype=np.float64,
    )
    faces_list: list[list[int]] = []
    for i in range(4):
        j = (i + 1) % 4
        # Back face z0 (-Z)
        faces_list.append([i, 4 + j, j])
        faces_list.append([i, 4 + i, 4 + j])
        # Front face z1 (+Z)
        faces_list.append([8 + i, 8 + j, 12 + j])
        faces_list.append([8 + i, 12 + j, 12 + i])
        # Outer rim
        faces_list.append([i, j, 8 + j])
        faces_list.append([i, 8 + j, 8 + i])
        # Inner hole rim
        faces_list.append([4 + i, 12 + j, 4 + j])
        faces_list.append([4 + i, 12 + i, 12 + j])
    faces = np.array(faces_list, dtype=np.int64)
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


def test_d3_s1_synthetic_opening_vs_solid_wall_and_floating_frame() -> None:
    """D3-S1: holed wall vs solid wall distinguishes window frame, picture frame, and floating."""
    up = np.array([0.0, 1.0, 0.0], dtype=np.float64)

    # Wall A: vertical slab along z in [-0.20, 0.00] with 1.20 x 1.20 m elevated hole (sill 0.90 m)
    holed_wall = _make_holed_wall_z(
        "w_holed",
        x0=0.0,
        x1=4.0,
        y0=0.0,
        y1=3.0,
        z0=-0.20,
        z1=0.00,
        hx0=1.40,
        hx1=2.60,
        hy0=0.90,
        hy1=2.10,
    )
    # Wall B: solid vertical slab along z in [4.00, 4.20] with NO opening
    solid_wall = _make_box_world("w_solid", 0.0, 4.0, 0.0, 3.0, 4.00, 4.20)

    assert holed_wall.to_trimesh().is_watertight
    assert solid_wall.to_trimesh().is_watertight

    holed_ops = detect_slab_through_openings(holed_wall, up)
    solid_ops = detect_slab_through_openings(solid_wall, up)
    assert len(holed_ops) == 1
    assert abs(holed_ops[0].width_m - 1.20) <= LEN_TOL
    assert abs(holed_ops[0].height_m - 1.20) <= LEN_TOL
    assert abs(holed_ops[0].sill_from_slab_bottom_m - 0.90) <= LEN_TOL
    assert holed_ops[0].touches_slab_bottom is False
    assert len(solid_ops) == 0

    # Thin frame mounted across the holed wall opening
    win_frame = _make_holed_wall_z(
        "f_win",
        x0=1.40,
        x1=2.60,
        y0=0.90,
        y1=2.10,
        z0=-0.22,
        z1=0.02,
        hx0=1.48,
        hx1=2.52,
        hy0=0.98,
        hy1=2.02,
    )
    # Thin frame surface-mounted on the solid wall (flush at z=4.00)
    pic_frame = _make_holed_wall_z(
        "f_pic",
        x0=1.50,
        x1=2.50,
        y0=1.10,
        y1=2.00,
        z0=3.94,
        z1=4.00,
        hx0=1.58,
        hx1=2.42,
        hy0=1.18,
        hy1=1.92,
    )
    # Floating thin frame in mid-air (> 1.5 m from both walls)
    float_frame = _make_holed_wall_z(
        "f_float",
        x0=1.55,
        x1=2.45,
        y0=1.25,
        y1=1.95,
        z0=1.98,
        z1=2.02,
        hx0=1.63,
        hx1=2.37,
        hy0=1.33,
        hy1=1.87,
    )

    slabs = [holed_wall, solid_wall]
    att_win = analyze_wall_attachment(win_frame, slabs, up)
    att_pic = analyze_wall_attachment(pic_frame, slabs, up)
    att_float = analyze_wall_attachment(float_frame, slabs, up)

    assert att_win.host_slab_id == "w_holed"
    assert att_win.behind_through_opening is True
    assert att_win.opening_touches_bottom is False

    assert att_pic.host_slab_id == "w_solid"
    assert att_pic.behind_through_opening is False

    assert att_float.host_slab_id is None
    assert att_float.behind_through_opening is False


def test_d3_s0_c_labels_fixture_and_merged_floating_perturbations(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    """Verify D3-S0 c_labels.json draft, merged-mesh splitting, and floating-frame injection."""
    raw_text = FIXTURES_PATH.read_text(encoding="utf-8")
    # Ensure zero original GLB node/mesh identifiers appear anywhere in c_labels.json
    assert re.search(r"\b[ABC]0\d\d\b", raw_text) is None
    assert "G_C" not in raw_text

    fixture = json.loads(raw_text)
    assert fixture["status"] == "draft_pending_user_blender_confirmation"
    by_sig: dict[str, dict] = fixture["parts_by_signature"]
    assert len(by_sig) == 14

    sig_to_part = {part_signature(p): p for p in official_scene.parts}
    assert set(by_sig.keys()).issubset(set(sig_to_part.keys()))

    role_to_part = {meta["role"]: sig_to_part[sig] for sig, meta in by_sig.items()}
    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    floor = role_to_part["floor"]
    walls = [role_to_part["left_wall"], role_to_part["back_wall"], role_to_part["right_wall"]]
    frame = build_room_frame(floor, walls, up)

    # Merge window_frame + picture_frame into one mesh and split back into 2 clean sub-regions
    win_id = role_to_part["window_frame"].part_id
    pic_id = role_to_part["picture_frame"].part_id
    merged_scene = merge_parts_into_one(official_scene, [win_id, pic_id], merged_id="p_merged")
    assert len(merged_scene.parts) == len(official_scene.parts) - 1

    merged_part = merged_scene.get("p_merged")
    regions = split_part_into_components(merged_part)
    assert len(regions) == 2

    attachments = [analyze_wall_attachment(reg, walls, up) for reg in regions]
    behind_flags = sorted(att.behind_through_opening for att in attachments)
    assert behind_flags == [False, True]
    host_ids = {att.host_slab_id for att in attachments}
    assert host_ids == {role_to_part["back_wall"].part_id, role_to_part["right_wall"].part_id}

    # Inject floating thin frame near room center and verify no host wall is attached
    float_scene = inject_floating_thin_frame(official_scene, frame, part_id="p_float")
    assert len(float_scene.parts) == len(official_scene.parts) + 1
    float_part = float_scene.get("p_float")
    assert float_part.to_trimesh().is_watertight
    local_pts = frame.world_to_local(float_part.vertices)
    ext = local_pts.max(axis=0) - local_pts.min(axis=0)
    assert abs(float(ext[0]) - 0.90) <= LEN_TOL
    assert abs(float(ext[1]) - 0.04) <= LEN_TOL
    assert abs(float(ext[2]) - 0.70) <= LEN_TOL

    att_float = analyze_wall_attachment(float_part, walls, up)
    assert att_float.host_slab_id is None
    assert att_float.behind_through_opening is False


def test_d4_s4_narrow_room_scene_margins_and_rigid_transform(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> None:
    """D4-S4: 1.20 m narrow room fails right-shift while inward (+v) shift passes (~1.033 m)."""
    fixture = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    sig_to_part = {part_signature(p): p for p in official_scene.parts}
    role_to_part = {
        meta["role"]: sig_to_part[sig] for sig, meta in fixture["parts_by_signature"].items()
    }

    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    orig_frame = build_room_frame(
        role_to_part["floor"],
        [role_to_part["left_wall"], role_to_part["back_wall"], role_to_part["right_wall"]],
        up,
    )
    chair = role_to_part["chair"]

    narrow_scene, roles = build_narrow_room_scene(chair, orig_frame, net_width_m=1.20)
    n_floor = narrow_scene.get(roles["floor"][0])
    n_walls = [narrow_scene.get(pid) for pid in roles["wall"]]
    n_chair = narrow_scene.get(roles["chair"][0])

    # Every synthetic shell mesh must be watertight with positive volume
    for part in (n_floor, *n_walls):
        tm = part.to_trimesh()
        assert tm.is_watertight
        assert tm.volume > 0.0

    n_frame = build_room_frame(n_floor, n_walls, up)
    assert n_frame.frame_ambiguity is None
    assert abs(n_frame.net_width_m - 1.200) <= LEN_TOL
    assert abs(n_frame.net_depth_m - 4.000) <= LEN_TOL
    assert abs(n_frame.wall_height_m - 3.000) <= LEN_TOL
    assert n_frame.left_wall_id is not None

    doors = detect_wall_openings(narrow_scene.get(n_frame.left_wall_id), "left", n_frame)
    assert len(doors) == 1
    door = doors[0]
    assert door.touches_floor is True
    assert abs(door.width_m - 1.000) <= LEN_TOL
    assert abs(door.height_m - 2.100) <= LEN_TOL

    # Initial Position 1 door distance is 0.4700 m (violation)
    assert abs(door_distance_m(n_chair, door, n_frame) - 0.4700) <= LEN_TOL

    # Fixed rightward shift (+0.60 m) fails floor containment & wall penetration
    shifted_right = translate_part_uv(n_chair, n_frame, 0.60, 0.0)
    right_rules = {
        r.rule: r
        for r in check_all_room_rules(
            furniture=[shifted_right],
            floor=n_floor,
            walls=n_walls,
            door_openings=doors,
            frame=n_frame,
        )
    }
    assert right_rules["footprint_in_floor"].status == "fail"
    assert right_rules["wall_penetration"].status == "fail"

    # Feasible-margin query shows right_u < 0.30 m and finds a verified inward (+v) candidate
    report = query_feasible_margins(n_chair, n_floor, n_walls, doors, n_frame)
    assert report.has_solution is True
    assert report.margins_m["right_u"] < 0.30
    assert not any(c.direction == "right (+u)" for c in report.candidates)
    inward_cands = [c for c in report.candidates if c.direction == "inward (+v)"]
    assert len(inward_cands) == 1
    assert inward_cands[0].verified_all_pass is True
    assert inward_cands[0].door_distance_m >= 1.0

    # Explicit Plan §7 check: inward +1.00 m shift yields door distance ~1.0331 m and all pass
    shifted_inward = translate_part_uv(n_chair, n_frame, 0.0, 1.00)
    inward_dist = door_distance_m(shifted_inward, door, n_frame)
    assert abs(inward_dist - 1.0331) <= LEN_TOL
    inward_rules = check_all_room_rules(
        furniture=[shifted_inward],
        floor=n_floor,
        walls=n_walls,
        door_openings=doors,
        frame=n_frame,
    )
    assert all(r.status == "pass" for r in inward_rules)

    # Rigid transform invariance check on the narrow room
    moved_scene = rigid_transform_scene(
        narrow_scene, yaw_deg=33.0, up_axis=up, translation=(5.0, -2.0, 3.0)
    )
    m_floor = moved_scene.get(roles["floor"][0])
    m_walls = [moved_scene.get(pid) for pid in roles["wall"]]
    m_chair = moved_scene.get(roles["chair"][0])
    m_frame = build_room_frame(m_floor, m_walls, up)
    assert m_frame.left_wall_id is not None
    m_doors = detect_wall_openings(moved_scene.get(m_frame.left_wall_id), "left", m_frame)
    assert abs(m_frame.net_width_m - 1.200) <= LEN_TOL
    assert abs(door_distance_m(m_chair, m_doors[0], m_frame) - 0.4700) <= LEN_TOL


def test_d3_s2_kb_loader_budget_and_on_demand_playbooks() -> None:
    """D3-S2: system prompt stays < 3500 chars (< 1k tokens) and playbooks load on demand."""
    core_text = load_core_kb()
    assert len(core_text.split()) < 400

    prompt = build_system_prompt()
    assert len(prompt) < 3500
    assert "read_kb" in prompt

    playbooks = dict(list_playbooks())
    assert {"identify", "rules_04_05", "repair_05"}.issubset(playbooks.keys())

    ident = read_playbook("identify")
    assert "behind_through_opening" in ident
    assert "unknown" in ident
    assert "split_part_regions" in ident

    rules_kb = read_playbook("rules_04_05")
    assert "cm -> m" in rules_kb
    repair_kb = read_playbook("repair_05")
    assert "query_feasible_margins" in repair_kb

    tool = make_read_kb_tool()
    assert tool.name == "read_kb"
    assert tool.mutates is False
    out = tool.execute(tool.params(name="identify"), None)
    assert out.content == ident
    assert out.details["name"] == "identify"

    with pytest.raises(FileNotFoundError):
        read_playbook("nonexistent_playbook")
    with pytest.raises(ValueError):
        read_playbook("../core")
