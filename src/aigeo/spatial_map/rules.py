"""Tri-state room furniture placement rule checks (Task 04 / Task 05, FAQ #6-#8)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from aigeo.io import RawPart
from aigeo.kernel import (
    LEN_TOL,
    VOL_EPS,
    footprint_center_uv,
    footprint_containment,
    project_mesh_footprint,
    solid_intersection_volume_m3,
)
from aigeo.spatial_map.frame import RoomFrame
from aigeo.spatial_map.openings import WallOpening, door_distance_m

RuleStatus = Literal["pass", "fail", "insufficient_info"]


@dataclass(frozen=True)
class RuleCheckResult:
    """Single rule evaluation with tri-state status, measured value, and offending locations."""

    rule: str
    status: RuleStatus
    value: float | int | None
    threshold: float | int | None
    margin: float | None
    unit: str
    offenders: tuple[dict[str, Any], ...]
    why: str
    method: str = "deterministic_kernel"

    def to_dict(self) -> dict[str, Any]:
        """Serialize rule check result to JSON-compatible dict."""

        def _fmt_float(x: float | int | None) -> float | int | None:
            if not isinstance(x, float):
                return x
            if x == 0.0:
                return 0.0
            if abs(x) < 1e-4:
                return round(x, 9)
            return round(x, 6)

        val = _fmt_float(self.value)
        thr = _fmt_float(self.threshold)
        mar = _fmt_float(self.margin)
        return {
            "rule": self.rule,
            "status": self.status,
            "value": val,
            "threshold": thr,
            "margin": mar,
            "unit": self.unit,
            "offenders": list(self.offenders),
            "why": self.why,
            "method": self.method,
        }


def check_furniture_count(
    furniture: Sequence[RawPart],
    *,
    min_count: int = 1,
) -> RuleCheckResult:
    """Check whether room contains at least min_count furniture items (FAQ #8)."""
    count = len(furniture)
    passed = count >= min_count
    return RuleCheckResult(
        rule="furniture_count",
        status="pass" if passed else "fail",
        value=count,
        threshold=min_count,
        margin=float(count - min_count),
        unit="count",
        offenders=() if passed else ({"issue": "no_furniture_in_room"},),
        why=f"Found {count} furniture item(s); minimum required is {min_count}.",
    )


def check_footprint_in_floor(
    furniture: Sequence[RawPart],
    floor: RawPart | None,
    frame: RoomFrame | None,
) -> RuleCheckResult:
    """Check whether all furniture footprints lie inside floor boundary (FAQ #2, #6)."""
    if floor is None or frame is None:
        return RuleCheckResult(
            rule="footprint_in_floor",
            status="insufficient_info",
            value=None,
            threshold=0.0,
            margin=None,
            unit="m",
            offenders=(),
            why="Missing floor geometry or room frame.",
        )
    if not furniture:
        return RuleCheckResult(
            rule="footprint_in_floor",
            status="insufficient_info",
            value=None,
            threshold=0.0,
            margin=None,
            unit="m",
            offenders=(),
            why="No furniture parts supplied to check footprint containment.",
        )

    floor_fp = project_mesh_footprint(
        floor.vertices, floor.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    worst_overshoot = 0.0
    min_signed_margin = float("inf")
    offenders: list[dict[str, Any]] = []

    for item in furniture:
        fp = project_mesh_footprint(
            item.vertices, item.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        res = footprint_containment(fp, floor_fp)
        overshoot = float(res["max_overshoot_m"])
        signed_margin = float(res["signed_margin_m"])
        if overshoot > worst_overshoot:
            worst_overshoot = overshoot
        if signed_margin < min_signed_margin:
            min_signed_margin = signed_margin
        if not bool(res["inside"]):
            uc, vc = footprint_center_uv(fp)
            offenders.append(
                {
                    "part_id": item.part_id,
                    "center_uv_m": [round(uc, 4), round(vc, 4)],
                    "max_overshoot_m": round(overshoot, 6),
                    "outside_area_m2": round(float(res["outside_area_m2"]), 6),
                }
            )

    passed = len(offenders) == 0
    return RuleCheckResult(
        rule="footprint_in_floor",
        status="pass" if passed else "fail",
        value=worst_overshoot,
        threshold=LEN_TOL,
        margin=min_signed_margin,
        unit="m",
        offenders=tuple(offenders),
        why=(
            f"All furniture footprints lie within floor (min clearance {min_signed_margin:.4f} m)."
            if passed
            else f"{len(offenders)} item(s) protrude past floor by up to {worst_overshoot:.4f} m."
        ),
    )


def check_door_clearance(
    furniture: Sequence[RawPart],
    door_openings: Sequence[WallOpening],
    frame: RoomFrame | None,
    *,
    min_clearance_m: float = 1.0,
) -> RuleCheckResult:
    """Check furniture-to-door clearance >= min_clearance_m for all doors (FAQ #7-#8).

    Exact boundary inclusion: distance == min_clearance_m passes (guarded by 1e-9 float eps).
    """
    if frame is None or not door_openings:
        return RuleCheckResult(
            rule="door_clearance",
            status="insufficient_info",
            value=None,
            threshold=min_clearance_m,
            margin=None,
            unit="m",
            offenders=(),
            why="Missing room frame or door threshold opening.",
        )
    if not furniture:
        return RuleCheckResult(
            rule="door_clearance",
            status="insufficient_info",
            value=None,
            threshold=min_clearance_m,
            margin=None,
            unit="m",
            offenders=(),
            why="No furniture parts supplied to measure door clearance.",
        )

    min_dist = float("inf")
    offenders: list[dict[str, Any]] = []
    for item in furniture:
        fp = project_mesh_footprint(
            item.vertices, item.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        uc, vc = footprint_center_uv(fp)
        for opening in door_openings:
            d = door_distance_m(item, opening, frame)
            if d < min_dist:
                min_dist = d
            if d < min_clearance_m - 1e-9:
                offenders.append(
                    {
                        "part_id": item.part_id,
                        "center_uv_m": [round(uc, 4), round(vc, 4)],
                        "wall_side": opening.wall_side,
                        "distance_m": round(d, 6),
                        "shortfall_m": round(min_clearance_m - d, 6),
                    }
                )

    passed = len(offenders) == 0
    margin = min_dist - min_clearance_m
    return RuleCheckResult(
        rule="door_clearance",
        status="pass" if passed else "fail",
        value=min_dist,
        threshold=min_clearance_m,
        margin=margin,
        unit="m",
        offenders=tuple(offenders),
        why=(
            f"Min door distance is {min_dist:.4f} m (>= {min_clearance_m:.3f} m)."
            if passed
            else f"Min door distance is {min_dist:.4f} m (< {min_clearance_m:.3f} m)."
        ),
    )


def check_wall_penetration(
    furniture: Sequence[RawPart],
    walls: Sequence[RawPart],
    frame: RoomFrame | None = None,
) -> RuleCheckResult:
    """Check whether any furniture solid overlaps any wall solid (volume > VOL_EPS)."""
    if not walls:
        return RuleCheckResult(
            rule="wall_penetration",
            status="insufficient_info",
            value=None,
            threshold=VOL_EPS,
            margin=None,
            unit="m3",
            offenders=(),
            why="No wall geometry supplied to test wall penetration.",
        )
    if not furniture:
        return RuleCheckResult(
            rule="wall_penetration",
            status="insufficient_info",
            value=None,
            threshold=VOL_EPS,
            margin=None,
            unit="m3",
            offenders=(),
            why="No furniture parts supplied to test wall penetration.",
        )

    max_vol = 0.0
    methods_used: set[str] = set()
    offenders: list[dict[str, Any]] = []
    unresolved = False

    for item in furniture:
        for wall in walls:
            vol, method = solid_intersection_volume_m3(
                item.vertices, item.faces, wall.vertices, wall.faces
            )
            methods_used.add(method)
            unresolved |= method == "surface_contact_non_manifold"
            if vol > max_vol:
                max_vol = vol
            if vol > VOL_EPS:
                rec: dict[str, Any] = {
                    "part_id": item.part_id,
                    "wall_part_id": wall.part_id,
                    "intersection_volume_m3": round(vol, 9),
                    "method": method,
                }
                if frame is not None:
                    fp = project_mesh_footprint(
                        item.vertices, item.faces, frame.origin, frame.u_axis, frame.v_axis
                    )
                    uc, vc = footprint_center_uv(fp)
                    rec["center_uv_m"] = [round(uc, 4), round(vc, 4)]
                offenders.append(rec)

    if offenders:
        status = "fail"
        why = f"{len(offenders)} wall penetration(s) (max overlap {max_vol:.6f} m^3)."
    elif unresolved:
        status = "insufficient_info"
        why = "Open shell contacts a wall. Solid penetration is unknown."
    else:
        status, why = "pass", f"No wall penetration (max overlap {max_vol:.9f} m^3 <= {VOL_EPS:g})."
    method_str = ",".join(sorted(methods_used))
    return RuleCheckResult(
        rule="wall_penetration",
        status=status,
        value=None if status == "insufficient_info" else max_vol,
        threshold=VOL_EPS,
        margin=None if status == "insufficient_info" else VOL_EPS - max_vol,
        unit="m3",
        offenders=tuple(offenders),
        why=why,
        method=method_str,
    )


def check_all_room_rules(
    *,
    furniture: Sequence[RawPart],
    floor: RawPart | None,
    walls: Sequence[RawPart],
    door_openings: Sequence[WallOpening],
    frame: RoomFrame | None,
    min_furniture: int = 1,
    min_door_clearance_m: float = 1.0,
) -> tuple[RuleCheckResult, ...]:
    """Run all four standard Task 04 / Task 05 furniture placement rules."""
    return (
        check_furniture_count(furniture, min_count=min_furniture),
        check_footprint_in_floor(furniture, floor, frame),
        check_door_clearance(furniture, door_openings, frame, min_clearance_m=min_door_clearance_m),
        check_wall_penetration(furniture, walls, frame),
    )
