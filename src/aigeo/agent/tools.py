"""Core Pi-style AgentTool definitions with pydantic schemas and {content, details} outputs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field

from aigeo.agent.types import AgentTool, ToolOutput
from aigeo.facts import SceneFacts
from aigeo.io import RawScene
from aigeo.spatial_map import (
    BranchStore,
    RoomFrame,
    WallOpening,
    check_door_clearance,
    check_footprint_in_floor,
    check_furniture_count,
    check_wall_penetration,
)


@dataclass
class RoomSession:
    """Mutable session container holding scene branches, facts, roles, frame, and openings."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    roles: dict[str, list[str]] = field(default_factory=dict)
    frame: RoomFrame | None = None
    openings: tuple[WallOpening, ...] = ()

    def role_parts(self, branch_id: str, role: str) -> list:
        """Return RawPart objects currently assigned to role on branch_id."""
        ids = self.roles.get(role, [])
        return [self.branches.get_part(branch_id, pid) for pid in ids]


class FinishParams(BaseModel):
    """Parameters for the terminal finish tool (must be called alone in its turn)."""

    report: str = Field(..., min_length=1, description="Final Markdown report with [#call_id] refs")
    summary: str = Field(default="", description="Optional one-line conclusion summary")


class ListPartsParams(BaseModel):
    """Parameters for list_parts observation tool."""

    group_id: str | None = Field(default=None, description="Optional spatial group id filter")


class GetMapParams(BaseModel):
    """Parameters for get_map tool."""

    branch_id: str = Field(default="main", description="Branch identifier to inspect")


RuleName = Literal["furniture_count", "footprint_in_floor", "door_clearance", "wall_penetration"]


class CheckRulesParams(BaseModel):
    """Parameters for check_rules verification tool (SI units: meters)."""

    branch_id: str = Field(default="main", description="Branch to evaluate")
    rules: list[RuleName] = Field(
        default_factory=lambda: [
            "furniture_count",
            "footprint_in_floor",
            "door_clearance",
            "wall_penetration",
        ],
        min_length=1,
        description="List of placement rules to check",
    )
    min_furniture_count: int = Field(default=1, ge=0, description="Minimum furniture items in room")
    min_door_clearance_m: float = Field(
        default=1.0, gt=0.0, le=20.0, description="Minimum planar distance from door threshold (m)"
    )


def _execute_finish(params: FinishParams, _session: Any) -> ToolOutput:
    return ToolOutput(
        content="Task finished.",
        details={"report": params.report, "summary": params.summary},
    )


def _execute_list_parts(params: ListPartsParams, session: RoomSession) -> ToolOutput:
    summary = session.facts.list_parts_summary(group_id=params.group_id)
    selected = (
        session.facts.parts
        if params.group_id is None
        else session.facts.parts_in_group(params.group_id)
    )
    return ToolOutput(
        content=summary,
        details={
            "group_id": params.group_id,
            "part_count": len(selected),
            "part_ids": [p.part_id for p in selected],
            "parts": [
                {
                    "part_id": p.part_id,
                    "obb_extents_m": [round(x, 4) for x in p.obb_extents_m],
                    "elev_min_m": round(p.elev_min_m, 4),
                    "elev_max_m": round(p.elev_max_m, 4),
                    "surface_area_m2": round(p.surface_area_m2, 4),
                    "volume_m3": round(p.volume_m3, 6),
                }
                for p in selected
            ],
        },
    )


def _execute_get_map(params: GetMapParams, session: RoomSession) -> ToolOutput:
    if params.branch_id not in session.branches.branch_ids():
        raise KeyError(f"Unknown branch_id: {params.branch_id!r}")
    frame_d = session.frame.to_dict() if session.frame is not None else None
    openings_d = [o.to_dict() for o in session.openings]
    details = {
        "branch_id": params.branch_id,
        "roles": session.roles,
        "frame": frame_d,
        "openings": openings_d,
    }
    if session.frame is None:
        content = f"branch={params.branch_id}, frame=None, roles={session.roles}"
    else:
        f = session.frame
        content = (
            f"branch={params.branch_id}: net_width={f.net_width_m:.3f}m, "
            f"net_depth={f.net_depth_m:.3f}m, wall_height={f.wall_height_m:.3f}m, "
            f"openings={len(openings_d)}, roles={session.roles}"
        )
    return ToolOutput(content=content, details=details)


def _execute_check_rules(params: CheckRulesParams, session: RoomSession) -> ToolOutput:
    furniture = session.role_parts(params.branch_id, "chair")
    floors = session.role_parts(params.branch_id, "floor")
    floor = floors[0] if floors else None
    walls = session.role_parts(params.branch_id, "wall")
    doors = [o for o in session.openings if o.touches_floor]

    results = []
    for rule in params.rules:
        if rule == "furniture_count":
            results.append(check_furniture_count(furniture, min_count=params.min_furniture_count))
        elif rule == "footprint_in_floor":
            results.append(check_footprint_in_floor(furniture, floor, session.frame))
        elif rule == "door_clearance":
            results.append(
                check_door_clearance(
                    furniture,
                    doors,
                    session.frame,
                    min_clearance_m=params.min_door_clearance_m,
                )
            )
        elif rule == "wall_penetration":
            results.append(check_wall_penetration(furniture, walls, session.frame))

    lines = [f"branch={params.branch_id} rule check results:"]
    for r in results:
        lines.append(
            f"- {r.rule}: status={r.status}, value={r.value}, "
            f"threshold={r.threshold} {r.unit} ({r.why})"
        )
    all_pass = all(r.status == "pass" for r in results)
    details = {
        "branch_id": params.branch_id,
        "all_pass": all_pass,
        "min_furniture_count": params.min_furniture_count,
        "min_door_clearance_m": params.min_door_clearance_m,
        "results": [r.to_dict() for r in results],
    }
    return ToolOutput(content="\n".join(lines), details=details)


def make_finish_tool() -> AgentTool:
    """Create the terminal finish tool required to end agent_loop cleanly."""
    return AgentTool(
        name="finish",
        label="Finish",
        description=(
            "Submit the final report and terminate the run. "
            "MUST be called alone (no other tool calls in the same turn)."
        ),
        params=FinishParams,
        execute=_execute_finish,
        mutates=False,
    )


def make_room_rule_tools() -> list[AgentTool]:
    """Create the orthogonal Pi-style toolset for Task 04 room rule inspection."""
    return [
        AgentTool(
            name="list_parts",
            label="List Parts",
            description="List anonymous parts and geometric summaries from facts.",
            params=ListPartsParams,
            execute=_execute_list_parts,
            mutates=False,
        ),
        AgentTool(
            name="get_map",
            label="Get Map",
            description="Inspect confirmed room frame, openings, and labeled part roles.",
            params=GetMapParams,
            execute=_execute_get_map,
            mutates=False,
        ),
        AgentTool(
            name="check_rules",
            label="Check Rules",
            description=(
                "Evaluate room placement rules on branch_id: furniture_count, "
                "footprint_in_floor, door_clearance (min_door_clearance_m), wall_penetration."
            ),
            params=CheckRulesParams,
            execute=_execute_check_rules,
            mutates=False,
        ),
        make_finish_tool(),
    ]
