"""Unit tests for D4-S1 (BranchStore + placement) and D4-S2 (query_feasible_margins)."""

from __future__ import annotations

import math

import numpy as np
import trimesh

from aigeo.io import RawPart, RawScene
from aigeo.kernel import LEN_TOL, footprint_center_uv, project_mesh_footprint
from aigeo.spatial_map import (
    BranchStore,
    WallOpening,
    build_room_frame,
    place_part_at_uv,
    query_feasible_margins,
    translate_part_uv,
)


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


def test_d4_s1_branch_isolation_and_exact_placement() -> None:
    floor = _box_part("p_fl", (4.8, 0.12, 4.0), (2.4, -0.06, -2.0))
    left = _box_part("p_l", (0.2, 3.0, 4.0), (-0.1, 1.5, -2.0))
    back = _box_part("p_b", (5.2, 3.0, 0.2), (2.4, 1.5, -4.1))
    right = _box_part("p_r", (0.2, 3.0, 4.0), (4.9, 1.5, -2.0))
    chair = _box_part(
        "p_ch", (0.46, 0.90, 0.50), (0.70, 0.60, -1.62)
    )  # floating 0.15 m above floor
    scene = RawScene(parts=(floor, left, back, right, chair))

    store = BranchStore(scene)
    frame = build_room_frame(floor, [left, back, right], np.array([0.0, 1.0, 0.0]))
    orig_verts = store.get_part("main", "p_ch").vertices.copy()

    store.fork("main", "pos2")
    placed = place_part_at_uv(store.get_part("pos2", "p_ch"), frame, 1.60, 1.62)
    store.set_part("pos2", placed)

    # Check placed center ±1 mm and lowest point resting on floor ±1 mm
    fp = project_mesh_footprint(
        placed.vertices, placed.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    cu, cv = footprint_center_uv(fp)
    assert abs(cu - 1.60) <= LEN_TOL
    assert abs(cv - 1.62) <= LEN_TOL
    assert abs(float((placed.vertices @ frame.up_axis).min()) - 0.0) <= LEN_TOL

    # Original 'main' branch MUST be completely untouched
    assert np.array_equal(store.get_part("main", "p_ch").vertices, orig_verts)

    # translate_part_uv moves cleanly on forked branch
    store.fork("pos2", "pos2_shifted")
    shifted = translate_part_uv(store.get_part("pos2_shifted", "p_ch"), frame, 0.50, -0.30)
    store.set_part("pos2_shifted", shifted)
    fp2 = project_mesh_footprint(
        shifted.vertices, shifted.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    su, sv = footprint_center_uv(fp2)
    assert math.isclose(su, 2.10, abs_tol=1e-6)
    assert math.isclose(sv, 1.32, abs_tol=1e-6)


def test_d4_s2_feasible_margins_and_infeasible_room() -> None:
    # Standard room: Position 1 has feasible candidates including right (+u)
    floor = _box_part("p_fl", (4.8, 0.12, 4.0), (2.4, -0.06, -2.0))
    left = _box_part("p_l", (0.2, 3.0, 4.0), (-0.1, 1.5, -2.0))
    back = _box_part("p_b", (5.2, 3.0, 0.2), (2.4, 1.5, -4.1))
    right = _box_part("p_r", (0.2, 3.0, 4.0), (4.9, 1.5, -2.0))
    chair = _box_part("p_ch", (0.46, 0.90, 0.50), (0.70, 0.45, -1.62))
    frame = build_room_frame(floor, [left, back, right], np.array([0.0, 1.0, 0.0]))
    door = WallOpening(
        wall_part_id="p_l",
        wall_side="left",
        width_m=1.0,
        height_m=2.1,
        sill_height_m=0.0,
        head_height_m=2.1,
        touches_floor=True,
        span_min_m=0.45,
        span_max_m=1.45,
        threshold_p0_uv=(0.0, 0.45),
        threshold_p1_uv=(0.0, 1.45),
        area_m2=2.1,
    )

    rep = query_feasible_margins(
        chair, floor, [left, back, right], [door], frame, min_door_clearance_m=1.0
    )
    assert rep.status == "feasible"
    assert rep.has_solution is True
    assert len(rep.candidates) >= 1
    assert any(c.direction == "right (+u)" for c in rep.candidates)

    # Tiny 0.9 x 0.9 m room with 1.0 m door clearance -> infeasible!
    tiny_fl = _box_part("t_fl", (0.9, 0.12, 0.9), (0.45, -0.06, -0.45))
    tiny_l = _box_part("t_l", (0.2, 3.0, 0.9), (-0.1, 1.5, -0.45))
    tiny_b = _box_part("t_b", (1.3, 3.0, 0.2), (0.45, 1.5, -1.0))
    tiny_r = _box_part("t_r", (0.2, 3.0, 0.9), (1.0, 1.5, -0.45))
    tiny_ch = _box_part("t_ch", (0.46, 0.90, 0.50), (0.45, 0.45, -0.45))
    tiny_frame = build_room_frame(tiny_fl, [tiny_l, tiny_b, tiny_r], np.array([0.0, 1.0, 0.0]))
    tiny_door = WallOpening(
        wall_part_id="t_l",
        wall_side="left",
        width_m=0.5,
        height_m=2.1,
        sill_height_m=0.0,
        head_height_m=2.1,
        touches_floor=True,
        span_min_m=0.2,
        span_max_m=0.7,
        threshold_p0_uv=(0.0, 0.2),
        threshold_p1_uv=(0.0, 0.7),
        area_m2=1.05,
    )
    rep_inf = query_feasible_margins(
        tiny_ch,
        tiny_fl,
        [tiny_l, tiny_b, tiny_r],
        [tiny_door],
        tiny_frame,
        min_door_clearance_m=1.0,
    )
    assert rep_inf.status == "infeasible"
    assert rep_inf.has_solution is False
    assert len(rep_inf.candidates) == 0
