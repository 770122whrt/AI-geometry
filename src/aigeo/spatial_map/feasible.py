"""Feasible placement region and cardinal repair margin solver (D4-S2, Plan D9)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from shapely.geometry import LineString, Point, box
from shapely.ops import nearest_points

from aigeo.io import RawPart
from aigeo.kernel import (
    LEN_TOL,
    footprint_aabb_uv,
    footprint_center_uv,
    project_mesh_footprint,
)
from aigeo.spatial_map.frame import RoomFrame, translate_part_uv
from aigeo.spatial_map.openings import WallOpening
from aigeo.spatial_map.rules import check_all_room_rules


@dataclass(frozen=True)
class RepairCandidate:
    """Single candidate horizontal translation for repairing a violating furniture placement."""

    direction: str
    du_m: float
    dv_m: float
    target_u_m: float
    target_v_m: float
    move_distance_m: float
    door_distance_m: float
    verified_all_pass: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "direction": self.direction,
            "du_m": round(self.du_m, 4),
            "dv_m": round(self.dv_m, 4),
            "target_u_m": round(self.target_u_m, 4),
            "target_v_m": round(self.target_v_m, 4),
            "move_distance_m": round(self.move_distance_m, 4),
            "door_distance_m": round(self.door_distance_m, 4),
            "verified_all_pass": self.verified_all_pass,
        }


@dataclass(frozen=True)
class FeasibleMarginsReport:
    """Room placement margins, feasible region availability, and verified repair candidates."""

    part_id: str
    current_center_uv_m: tuple[float, float]
    footprint_size_uv_m: tuple[float, float]
    margins_m: dict[str, float]
    feasible_area_m2: float
    has_solution: bool
    status: str  # "feasible" | "infeasible"
    candidates: tuple[RepairCandidate, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_id": self.part_id,
            "current_center_uv_m": [round(x, 4) for x in self.current_center_uv_m],
            "footprint_size_uv_m": [round(x, 4) for x in self.footprint_size_uv_m],
            "margins_m": {k: round(v, 4) for k, v in self.margins_m.items()},
            "feasible_area_m2": round(self.feasible_area_m2, 4),
            "has_solution": self.has_solution,
            "status": self.status,
            "candidates": [c.to_dict() for c in self.candidates],
        }


def query_feasible_margins(
    furniture: RawPart,
    floor: RawPart,
    walls: Sequence[RawPart],
    door_openings: Sequence[WallOpening],
    frame: RoomFrame,
    *,
    min_door_clearance_m: float = 1.0,
    safety_buffer_m: float = 0.02,
) -> FeasibleMarginsReport:
    """Compute available translation margins in 4 cardinal directions and verified repair moves.

    Returns status='infeasible' with empty candidates if no valid placement exists inside the room.
    """
    fp = project_mesh_footprint(
        furniture.vertices, furniture.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    u0, v0, u1, v1 = footprint_aabb_uv(fp)
    uc, vc = footprint_center_uv(fp)
    half_u = 0.5 * (u1 - u0)
    half_v = 0.5 * (v1 - v0)

    # Available margin before furniture AABB hits room boundaries [0, W] x [0, D]
    margins = {
        "right_u": frame.net_width_m - u1,
        "left_u": u0,
        "inward_v": frame.net_depth_m - v1,
        "front_v": v0,
    }

    # Feasible center box keeping footprint inside floor [0, W] x [0, D]
    c_u_min = half_u + LEN_TOL
    c_u_max = frame.net_width_m - half_u - LEN_TOL
    c_v_min = half_v + LEN_TOL
    c_v_max = frame.net_depth_m - half_v - LEN_TOL

    if c_u_max < c_u_min or c_v_max < c_v_min:
        return FeasibleMarginsReport(
            part_id=furniture.part_id,
            current_center_uv_m=(uc, vc),
            footprint_size_uv_m=(u1 - u0, v1 - v0),
            margins_m=margins,
            feasible_area_m2=0.0,
            has_solution=False,
            status="infeasible",
            candidates=(),
        )

    feasible_centers = box(c_u_min, c_v_min, c_u_max, c_v_max)
    # Subtract forbidden zone around each door threshold (expanded by footprint half-extents)
    for op in door_openings:
        p0, p1 = op.threshold_p0_uv, op.threshold_p1_uv
        if abs(p0[0] - p1[0]) < 1e-6:
            # Segment along v (left/right wall)
            s_u = p0[0]
            s_v0, s_v1 = min(p0[1], p1[1]), max(p0[1], p1[1])
            exp_seg = LineString([(s_u, s_v0 - half_v), (s_u, s_v1 + half_v)])
            forbid = exp_seg.buffer(min_door_clearance_m + half_u, quad_segs=32)
        else:
            # Segment along u (back/front wall)
            s_v = p0[1]
            s_u0, s_u1 = min(p0[0], p1[0]), max(p0[0], p1[0])
            exp_seg = LineString([(s_u0 - half_u, s_v), (s_u1 + half_u, s_v)])
            forbid = exp_seg.buffer(min_door_clearance_m + half_v, quad_segs=32)
        feasible_centers = feasible_centers.difference(forbid)

    # Also test cardinal rays & nearest feasible center with exact full rule verification
    candidates: list[RepairCandidate] = []

    def _try_shift(label: str, du: float, dv: float) -> RepairCandidate | None:
        moved = translate_part_uv(furniture, frame, du, dv, keep_on_floor=True)
        rules = check_all_room_rules(
            furniture=[moved],
            floor=floor,
            walls=walls,
            door_openings=door_openings,
            frame=frame,
            min_furniture=1,
            min_door_clearance_m=min_door_clearance_m,
        )
        if not all(r.status == "pass" for r in rules):
            return None
        door_r = next(r for r in rules if r.rule == "door_clearance")
        return RepairCandidate(
            direction=label,
            du_m=du,
            dv_m=dv,
            target_u_m=uc + du,
            target_v_m=vc + dv,
            move_distance_m=math.hypot(du, dv),
            door_distance_m=float(door_r.value or 0.0),
            verified_all_pass=True,
        )

    # Search minimal clean cardinal shift (0.05 m grid + safety buffer) in each of the 4 directions
    cardinal_dirs = [
        ("right (+u)", 1.0, 0.0, max(0.0, margins["right_u"])),
        ("inward (+v)", 0.0, 1.0, max(0.0, margins["inward_v"])),
        ("left (-u)", -1.0, 0.0, max(0.0, margins["left_u"])),
        ("front (-v)", 0.0, -1.0, max(0.0, margins["front_v"])),
    ]
    for label, dx, dy, max_travel in cardinal_dirs:
        if max_travel < 0.01:
            continue
        # Scan in 0.05 m steps (rounded clean repair steps) up to max_travel
        n_steps = int(math.floor(max_travel / 0.05))
        steps = [round(0.05 * k, 4) for k in range(1, n_steps + 1)]
        if max_travel - (steps[-1] if steps else 0.0) > 0.005:
            steps.append(round(max_travel - 0.002, 4))
        for step in steps:
            if step <= 0.0:
                continue
            cand = _try_shift(label, dx * step, dy * step)
            if cand is not None:
                # Add clean safety margin if room allows (e.g. +0.05 m) unless tight
                if step + safety_buffer_m <= max_travel - 0.002:
                    nice = round(step + 0.05, 2)
                    if nice <= max_travel - 0.002:
                        cand_nice = _try_shift(label, dx * nice, dy * nice)
                        if cand_nice is not None:
                            cand = cand_nice
                candidates.append(cand)
                break

    # If no cardinal move succeeded but feasible_centers is non-empty, add nearest 2D feasible point
    if not candidates and not feasible_centers.is_empty:
        _, nearest_pt = nearest_points(Point(uc, vc), feasible_centers)
        du = float(nearest_pt.x) - uc
        dv = float(nearest_pt.y) - vc
        # Push slightly inward along (du, dv) if needed so boundary float noise doesn't fail
        norm = math.hypot(du, dv)
        if norm > 1e-6:
            cand_diag = _try_shift("diagonal", du, dv)
            if cand_diag is None:
                cand_diag = _try_shift("diagonal", du + 0.02 * du / norm, dv + 0.02 * dv / norm)
            if cand_diag is not None and not any(
                abs(c.du_m - cand_diag.du_m) < 0.01 and abs(c.dv_m - cand_diag.dv_m) < 0.01
                for c in candidates
            ):
                candidates.append(cand_diag)

    candidates.sort(key=lambda c: c.move_distance_m)
    feasible_area = 0.0 if feasible_centers.is_empty else float(feasible_centers.area)
    has_solution = len(candidates) > 0

    return FeasibleMarginsReport(
        part_id=furniture.part_id,
        current_center_uv_m=(uc, vc),
        footprint_size_uv_m=(u1 - u0, v1 - v0),
        margins_m=margins,
        feasible_area_m2=feasible_area,
        has_solution=has_solution,
        status="feasible" if has_solution else "infeasible",
        candidates=tuple(candidates),
    )
