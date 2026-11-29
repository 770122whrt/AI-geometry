"""D2-S2 boundary tests: door clearance at 0.995 / 1.000 / 1.005 m -> fail / pass / pass."""

from __future__ import annotations

import math

import numpy as np
import pytest
import trimesh

from aigeo.io import RawPart
from aigeo.spatial_map import (
    WallOpening,
    build_room_frame,
    check_door_clearance,
)


def _box_part(
    part_id: str,
    extents: tuple[float, float, float],
    center: tuple[float, float, float],
) -> RawPart:
    mesh = trimesh.creation.box(extents=extents)
    mesh.apply_translation(center)
    verts = np.array(mesh.vertices, dtype=np.float64, copy=True)
    faces = np.array(mesh.faces, dtype=np.int64, copy=True)
    verts.setflags(write=False)
    faces.setflags(write=False)
    return RawPart(part_id=part_id, vertices=verts, faces=faces)


@pytest.mark.parametrize(
    ("gap_m", "expected_status"),
    [
        (0.995, "fail"),
        (1.000, "pass"),
        (1.005, "pass"),
    ],
)
def test_t04_door_clearance_boundary(gap_m: float, expected_status: str) -> None:
    floor = _box_part("p_floor", (4.8, 0.12, 4.0), (2.4, -0.06, -2.0))
    left_wall = _box_part("p_left", (0.2, 3.0, 4.0), (-0.1, 1.5, -2.0))
    back_wall = _box_part("p_back", (5.2, 3.0, 0.2), (2.4, 1.5, -4.1))
    right_wall = _box_part("p_right", (0.2, 3.0, 4.0), (4.9, 1.5, -2.0))
    frame = build_room_frame(floor, [left_wall, back_wall, right_wall], np.array([0.0, 1.0, 0.0]))

    door = WallOpening(
        wall_part_id="p_left",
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

    # Chair footprint width = 0.50 m, placed so u_min = gap_m and v overlaps [0.45, 1.45]
    chair_w = 0.50
    chair = _box_part("p_chair", (chair_w, 0.9, 0.5), (gap_m + 0.5 * chair_w, 0.45, -1.0))

    res = check_door_clearance([chair], [door], frame, min_clearance_m=1.0)
    assert res.status == expected_status
    assert isinstance(res.value, float)
    assert math.isclose(res.value, gap_m, abs_tol=1e-6)
