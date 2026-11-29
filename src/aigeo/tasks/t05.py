"""Task 05 driver: 3-position comparison, optimal choice, and branch-verified repair (D4)."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    DeepSeekProvider,
    ReplayProvider,
    ScriptedProvider,
    ToolCall,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    build_system_prompt,
    make_finish_tool,
    make_read_kb_tool,
    visual_check_claims,
)
from aigeo.facts import SceneFacts, extract_scene_facts
from aigeo.io import RawScene, extract_official_glb, load_glb
from aigeo.kernel import footprint_center_uv, project_mesh_footprint
from aigeo.spatial_map import (
    BranchStore,
    RoomFrame,
    WallOpening,
    build_room_frame,
    check_all_room_rules,
    detect_wall_openings,
    load_spatial_map,
    place_part_at_uv,
    query_feasible_margins,
    render_topview_evidence_png,
    translate_part_uv,
)
from aigeo.tasks.report import make_finish_provenance_validator, verify_report_provenance
from aigeo.tasks.svg import DisplacementArrow, render_topview_svg
from aigeo.tasks.t09 import identify_room_pure_geometry

STANDARD_POSITIONS: tuple[tuple[str, float, float], ...] = (
    ("pos1", 0.70, 1.62),
    ("pos2", 1.60, 1.62),
    ("pos3", 1.20, 2.40),
)


@dataclass
class T05Session:
    """Mutable session container managing independent branches for Task 05."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    frame: RoomFrame
    openings: tuple[WallOpening, ...]
    floor_id: str
    wall_ids: tuple[str, ...]
    chair_id: str
    orig_center_uv: tuple[float, float]


class _ForkAndPlaceParams(BaseModel):
    src: str = Field(default="main")
    dst: str = Field(..., min_length=1)
    target_u_m: float
    target_v_m: float


class _CheckBranchParams(BaseModel):
    branch_id: str
    min_door_clearance_m: float = Field(default=1.0, gt=0.0)


class _QueryMarginsParams(BaseModel):
    branch_id: str
    min_door_clearance_m: float = Field(default=1.0, gt=0.0)


class _ForkAndTranslateParams(BaseModel):
    src: str
    dst: str = Field(..., min_length=1)
    du_m: float
    dv_m: float


def _make_t05_tools() -> list[AgentTool]:
    def _exec_fork_place(params: _ForkAndPlaceParams, sess: T05Session) -> ToolOutput:
        sess.branches.fork(
            params.src, params.dst, note=f"place@{params.target_u_m},{params.target_v_m}"
        )
        chair = sess.branches.get_part(params.dst, sess.chair_id)
        placed = place_part_at_uv(chair, sess.frame, params.target_u_m, params.target_v_m)
        sess.branches.set_part(params.dst, placed)

        fp = project_mesh_footprint(
            placed.vertices, placed.faces, sess.frame.origin, sess.frame.u_axis, sess.frame.v_axis
        )
        cu, cv = footprint_center_uv(fp)
        move_dist = math.hypot(cu - sess.orig_center_uv[0], cv - sess.orig_center_uv[1])
        details = {
            "branch_id": params.dst,
            "parent": params.src,
            "center_u_m": round(cu, 6),
            "center_v_m": round(cv, 6),
            "move_from_orig_m": round(move_dist, 6),
        }
        return ToolOutput(
            content=(
                f"Branch '{params.dst}': chair placed at ({cu:.3f}, {cv:.3f}) m "
                f"(move from orig={move_dist:.4f} m)."
            ),
            details=details,
        )

    def _exec_check(params: _CheckBranchParams, sess: T05Session) -> ToolOutput:
        chair = sess.branches.get_part(params.branch_id, sess.chair_id)
        floor = sess.branches.get_part(params.branch_id, sess.floor_id)
        walls = [sess.branches.get_part(params.branch_id, wid) for wid in sess.wall_ids]
        doors = [o for o in sess.openings if o.touches_floor]
        rules = check_all_room_rules(
            furniture=[chair],
            floor=floor,
            walls=walls,
            door_openings=doors,
            frame=sess.frame,
            min_furniture=1,
            min_door_clearance_m=params.min_door_clearance_m,
        )
        door_r = next(r for r in rules if r.rule == "door_clearance")
        all_pass = all(r.status == "pass" for r in rules)
        details = {
            "branch_id": params.branch_id,
            "all_pass": all_pass,
            "min_door_clearance_m": params.min_door_clearance_m,
            "door_distance_m": round(float(door_r.value or 0.0), 6),
            "results": [r.to_dict() for r in rules],
        }
        return ToolOutput(
            content=(
                f"Branch '{params.branch_id}': all_pass={all_pass}, "
                f"door_distance={details['door_distance_m']:.4f} m "
                f"(threshold {params.min_door_clearance_m:.2f} m)."
            ),
            details=details,
        )

    def _exec_margins(params: _QueryMarginsParams, sess: T05Session) -> ToolOutput:
        chair = sess.branches.get_part(params.branch_id, sess.chair_id)
        floor = sess.branches.get_part(params.branch_id, sess.floor_id)
        walls = [sess.branches.get_part(params.branch_id, wid) for wid in sess.wall_ids]
        doors = [o for o in sess.openings if o.touches_floor]
        rep = query_feasible_margins(
            chair,
            floor,
            walls,
            doors,
            sess.frame,
            min_door_clearance_m=params.min_door_clearance_m,
        )
        return ToolOutput(
            content=(
                f"Branch '{params.branch_id}' feasible status={rep.status}, "
                f"margins={rep.margins_m}, candidates={len(rep.candidates)}"
            ),
            details=rep.to_dict(),
        )

    def _exec_translate(params: _ForkAndTranslateParams, sess: T05Session) -> ToolOutput:
        sess.branches.fork(params.src, params.dst, note=f"repair({params.du_m},{params.dv_m})")
        chair = sess.branches.get_part(params.dst, sess.chair_id)
        moved = translate_part_uv(chair, sess.frame, params.du_m, params.dv_m, keep_on_floor=True)
        sess.branches.set_part(params.dst, moved)
        fp = project_mesh_footprint(
            moved.vertices, moved.faces, sess.frame.origin, sess.frame.u_axis, sess.frame.v_axis
        )
        cu, cv = footprint_center_uv(fp)
        details = {
            "branch_id": params.dst,
            "parent": params.src,
            "du_m": round(params.du_m, 4),
            "dv_m": round(params.dv_m, 4),
            "new_center_u_m": round(cu, 4),
            "new_center_v_m": round(cv, 4),
            "shift_distance_m": round(math.hypot(params.du_m, params.dv_m), 4),
        }
        return ToolOutput(
            content=(
                f"Repair branch '{params.dst}' from '{params.src}': "
                f"shift=({params.du_m:+.2f},{params.dv_m:+.2f})m -> center ({cu:.3f},{cv:.3f})m."
            ),
            details=details,
        )

    return [
        make_read_kb_tool(),
        AgentTool(
            name="fork_and_place",
            label="Fork and Place Chair",
            description="Fork a branch and place chair center at (target_u_m, target_v_m).",
            params=_ForkAndPlaceParams,
            execute=_exec_fork_place,
            mutates=True,
        ),
        AgentTool(
            name="check_branch_rules",
            label="Check Branch Rules",
            description="Run all 4 placement rules on a branch.",
            params=_CheckBranchParams,
            execute=_exec_check,
            mutates=False,
        ),
        AgentTool(
            name="query_feasible_margins",
            label="Query Feasible Margins",
            description="Query 4-direction room margins and feasible repair translations.",
            params=_QueryMarginsParams,
            execute=_exec_margins,
            mutates=False,
        ),
        AgentTool(
            name="fork_and_translate",
            label="Fork and Translate Chair",
            description="Fork a repair branch from src and shift chair by (du_m, dv_m).",
            params=_ForkAndTranslateParams,
            execute=_exec_translate,
            mutates=True,
        ),
        make_finish_tool(),
    ]


def run_t05_agent(
    *,
    scene: RawScene | None = None,
    roles_override: dict[str, list[str]] | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    positions: tuple[tuple[str, float, float], ...] = STANDARD_POSITIONS,
    min_door_clearance_m: float = 1.0,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
    no_vision: bool = False,
    use_live_llm: bool = False,
    model: str = "deepseek-chat",
    thinking: bool = False,
    spatial_map_path: Path | None = None,
) -> dict[str, Any]:
    """Run Task 05 comparison, optimal selection, and branch-verified repair."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)

    facts = extract_scene_facts(scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)

    if spatial_map_path is not None:
        frame, openings, sm_roles, _raw = load_spatial_map(spatial_map_path)
        floor_id = sm_roles["floor"][0]
        wall_ids = tuple(sm_roles["wall"])
        chair_id = sm_roles["chair"][0]
    elif roles_override is not None:
        floor_id = roles_override["floor"][0]
        wall_ids = tuple(roles_override["wall"])
        chair_id = roles_override["chair"][0]
        frame = build_room_frame(scene.get(floor_id), [scene.get(w) for w in wall_ids], up)
        ops: list[WallOpening] = []
        for side, wid in (
            ("left", frame.left_wall_id),
            ("right", frame.right_wall_id),
            ("back", frame.back_wall_id),
            ("front", frame.front_wall_id),
        ):
            if wid is not None:
                ops.extend(detect_wall_openings(scene.get(wid), side, frame))
        openings = tuple(ops)
    else:
        frame, openings, _idents, roles = identify_room_pure_geometry(scene, facts)
        floor_id = roles["floor"][0]
        wall_ids = tuple(roles["wall"])
        chair_id = roles["chair"][0]

    orig_chair = scene.get(chair_id)
    orig_fp = project_mesh_footprint(
        orig_chair.vertices, orig_chair.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    orig_uv = footprint_center_uv(orig_fp)

    session = T05Session(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        frame=frame,
        openings=openings,
        floor_id=floor_id,
        wall_ids=wall_ids,
        chair_id=chair_id,
        orig_center_uv=orig_uv,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t05_tools()

    # Pre-plan clean scripted trajectory using the deterministic feasible-margin tool logic
    # (when live Key arrives, DeepSeekProvider drives the exact same toolset!)
    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    elif use_live_llm:
        provider = DeepSeekProvider(thinking=thinking)
        mode_label = "agent"
    else:
        doors = [o for o in openings if o.touches_floor]
        walls_list = [scene.get(wid) for wid in wall_ids]
        floor_part = scene.get(floor_id)

        turn1_calls: list[ToolCall] = []
        turn2_calls: list[ToolCall] = []
        turn3_calls: list[ToolCall] = []
        turn4_calls: list[ToolCall] = []
        turn5_calls: list[ToolCall] = []

        pos_eval_info: list[dict[str, Any]] = []
        repair_info: list[dict[str, Any]] = []

        for idx, (pname, tu, tv) in enumerate(positions, start=1):
            turn1_calls.append(
                ToolCall(
                    call_id=f"place_{idx}",
                    name="fork_and_place",
                    arguments={"src": "main", "dst": pname, "target_u_m": tu, "target_v_m": tv},
                )
            )
            turn2_calls.append(
                ToolCall(
                    call_id=f"chk_{idx}",
                    name="check_branch_rules",
                    arguments={"branch_id": pname, "min_door_clearance_m": min_door_clearance_m},
                )
            )
            placed = place_part_at_uv(orig_chair, frame, tu, tv)
            rules = check_all_room_rules(
                furniture=[placed],
                floor=floor_part,
                walls=walls_list,
                door_openings=doors,
                frame=frame,
                min_furniture=1,
                min_door_clearance_m=min_door_clearance_m,
            )
            all_pass = all(r.status == "pass" for r in rules)
            d_val = float(next(r for r in rules if r.rule == "door_clearance").value or 0.0)
            move_d = math.hypot(tu - orig_uv[0], tv - orig_uv[1])
            pos_eval_info.append(
                {
                    "name": pname,
                    "idx": idx,
                    "u": tu,
                    "v": tv,
                    "door_m": d_val,
                    "move_m": move_d,
                    "all_pass": all_pass,
                }
            )
            if not all_pass:
                turn3_calls.append(
                    ToolCall(
                        call_id=f"marg_{idx}",
                        name="query_feasible_margins",
                        arguments={
                            "branch_id": pname,
                            "min_door_clearance_m": min_door_clearance_m,
                        },
                    )
                )
                marg = query_feasible_margins(
                    placed,
                    floor_part,
                    walls_list,
                    doors,
                    frame,
                    min_door_clearance_m=min_door_clearance_m,
                )
                if marg.has_solution:
                    chosen = marg.candidates[0]
                    fix_branch = f"{pname}_fix"
                    turn4_calls.append(
                        ToolCall(
                            call_id=f"fix_{idx}",
                            name="fork_and_translate",
                            arguments={
                                "src": pname,
                                "dst": fix_branch,
                                "du_m": round(chosen.du_m, 4),
                                "dv_m": round(chosen.dv_m, 4),
                            },
                        )
                    )
                    turn5_calls.append(
                        ToolCall(
                            call_id=f"vfy_{idx}",
                            name="check_branch_rules",
                            arguments={
                                "branch_id": fix_branch,
                                "min_door_clearance_m": min_door_clearance_m,
                            },
                        )
                    )
                    repair_info.append(
                        {
                            "src": pname,
                            "dst": fix_branch,
                            "idx": idx,
                            "direction": chosen.direction,
                            "du_m": chosen.du_m,
                            "dv_m": chosen.dv_m,
                            "door_m": chosen.door_distance_m,
                        }
                    )

        passing = [p for p in pos_eval_info if p["all_pass"]]
        best_pos = min(passing, key=lambda p: p["move_m"]) if passing else None

        table_rows = []
        for p in pos_eval_info:
            verdict = "通过" if p["all_pass"] else "不通过"
            table_rows.append(
                f"| `{p['name']}` | ({p['u']:.2f}, {p['v']:.2f}) m [#place_{p['idx']}] | "
                f"{p['move_m']:.4f} m [#place_{p['idx']}] | "
                f"{p['door_m']:.4f} m [#chk_{p['idx']}] | {verdict} |"
            )
        repair_lines = []
        for rep in repair_info:
            repair_lines.append(
                f"- `{rep['src']}` → 新分支 `{rep['dst']}`：方向 {rep['direction']}，"
                f"平移 (du={rep['du_m']:+.2f} m, dv={rep['dv_m']:+.2f} m) [#fix_{rep['idx']}]；"
                f"复验距门 {rep['door_m']:.4f} m，全部规则通过 [#vfy_{rep['idx']}]"
            )
        best_str = (
            f"最优通过位置：**{best_pos['name']}**（移动距离 {best_pos['move_m']:.4f} m） "
            f"[#place_{best_pos['idx']}] [#chk_{best_pos['idx']}]"
            if best_pos is not None
            else "所有初始候选位置均未通过检查，需执行平移修复。"
        )
        report_md = (
            f"# Task 05 椅子摆放对比与修复验证报告（{variant}）\n\n"
            f"- 距门阈值：{min_door_clearance_m:.2f} m [#chk_1]\n"
            f"- {best_str}\n\n"
            "## 1. 初始位置对比\n"
            "| 位置分支 | 占地中心 (u, v) | 相对原位移动 | 距门距离 | 结论 |\n"
            "|---|---|---:|---:|---|\n"
            + "\n".join(table_rows)
            + "\n\n## 2. 违规位置修复与新分支复验\n"
            + ("\n".join(repair_lines) if repair_lines else "- 无违规位置需要修复。")
            + "\n"
        )

        turns: list[AssistantMessage] = [
            AssistantMessage(
                text="Forking branches and placing positions.",
                tool_calls=tuple(turn1_calls),
                model="scripted-t05",
            ),
            AssistantMessage(
                text="Checking placement rules on each branch.",
                tool_calls=tuple(turn2_calls),
                model="scripted-t05",
            ),
        ]
        if turn3_calls:
            turns.append(
                AssistantMessage(
                    text="Querying feasible margins for violating branches.",
                    tool_calls=tuple(turn3_calls),
                    model="scripted-t05",
                )
            )
        if turn4_calls:
            turns.append(
                AssistantMessage(
                    text="Forking repair branches and applying translations.",
                    tool_calls=tuple(turn4_calls),
                    model="scripted-t05",
                )
            )
        if turn5_calls:
            turns.append(
                AssistantMessage(
                    text="Re-verifying repaired branches.",
                    tool_calls=tuple(turn5_calls),
                    model="scripted-t05",
                )
            )
        turns.append(
            AssistantMessage(
                text="Submitting Task 05 report.",
                tool_calls=(
                    ToolCall(
                        call_id="fin_1",
                        name="finish",
                        arguments={
                            "summary": (
                                f"t05 ({variant}): "
                                f"best={best_pos['name'] if best_pos else 'none'}, "
                                f"repairs={len(repair_info)}"
                            ),
                            "report": report_md,
                        },
                    ),
                ),
                model="scripted-t05",
            )
        )
        provider = ScriptedProvider(turns)
        mode_label = "scripted"

    sys_prompt = build_system_prompt(
        "Task 05: Read playbook 'repair_05' first. Compare all candidate positions on forked "
        "branches, repair each failing position using query_feasible_margins + fork_and_translate, "
        "and verify with check_branch_rules. Once each failing position has a verified all-pass "
        "repair branch, stop exploring and call finish alone citing exact [#call_id] prefixes."
    )
    ctx = Context(
        system_prompt=sys_prompt,
        messages=[
            UserMessage.from_text(
                f"Compare positions {positions} and repair violations "
                f"(min_door_clearance_m={min_door_clearance_m})."
            )
        ],
        tools=tools,
    )
    active_model = model if mode_label == "agent" else mode_label
    res = agent_loop(
        ctx,
        provider,
        session,
        model=active_model,
        max_turns=25,
        emit=writer.emit,
        verify_replay_hashes=verify_hashes,
        validate_finish=(
            make_finish_provenance_validator() if mode_label in ("agent", "replay") else None
        ),
    )
    report_text = res.finish_report or ""
    if report_text:
        (out_dir / "report.md").write_text(report_text, encoding="utf-8")

    provenance: dict[str, Any] = {"checked_refs": 0, "checked_numbers": 0}
    provenance_error = ""
    if not res.finished or not report_text:
        if mode_label != "agent":
            raise RuntimeError(f"Task 05 failed: {res.stop_reason}")
        provenance_error = f"not_finished:{res.stop_reason}"
    else:
        try:
            provenance = verify_report_provenance(report_text, trace_path)
        except ValueError as exc:
            if mode_label != "agent":
                raise
            provenance_error = str(exc)

    # Identify initial vs repair branches via parent lineage (not hardcoded names or call_ids)
    branch_checks: dict[str, dict[str, Any]] = {}
    move_dists: dict[str, float] = {}
    repair_pairs: list[tuple[str, str]] = []  # (source_branch, repair_branch)
    repair_attempts = 0
    for cid, det in res.tool_details_by_call_id.items():
        tname = res.tool_names_by_call_id.get(cid, "")
        if tname == "fork_and_place" or ("move_from_orig_m" in det and "branch_id" in det):
            move_dists[str(det["branch_id"])] = float(det["move_from_orig_m"])
        elif tname == "check_branch_rules" or ("all_pass" in det and "branch_id" in det):
            branch_checks[str(det["branch_id"])] = det
        elif tname == "fork_and_translate" or (
            "shift_distance_m" in det and ("branch_id" in det or "new_branch" in det)
        ):
            repair_attempts += 1
            src_b = str(det.get("parent", det.get("source_branch", "")))
            new_b = str(det.get("branch_id", det.get("new_branch", "")))
            if src_b and new_b:
                repair_pairs.append((src_b, new_b))

    # Also detect repair branches from BranchStore lineage (parent != "main")
    repair_branch_set: set[str] = {new_b for _, new_b in repair_pairs}
    for bid in session.branches.branch_ids():
        if bid == "main":
            continue
        meta = session.branches.meta(bid)
        if meta.parent and meta.parent != "main":
            repair_branch_set.add(bid)
            if not any(nb == bid for _, nb in repair_pairs):
                repair_pairs.append((meta.parent, bid))

    # Render topview.svg & V2 PNG showing the first PASSING repaired branch pair (else any pair)
    arrows: list[DisplacementArrow] = []
    extra_furn = []
    existing_ids = set(session.branches.branch_ids())
    render_pair = next(
        (
            (sb, nb)
            for sb, nb in repair_pairs
            if sb in existing_ids
            and nb in existing_ids
            and branch_checks.get(nb, {}).get("all_pass")
        ),
        None,
    )
    if render_pair is None:
        render_pair = next(
            ((sb, nb) for sb, nb in repair_pairs if sb in existing_ids and nb in existing_ids),
            None,
        )
    if render_pair is not None:
        src_b, rep_b = render_pair
        c_old = session.branches.get_part(src_b, chair_id)
        c_new = session.branches.get_part(rep_b, chair_id)
        u0, v0 = footprint_center_uv(
            project_mesh_footprint(
                c_old.vertices, c_old.faces, frame.origin, frame.u_axis, frame.v_axis
            )
        )
        u1, v1 = footprint_center_uv(
            project_mesh_footprint(
                c_new.vertices, c_new.faces, frame.origin, frame.u_axis, frame.v_axis
            )
        )
        arrows.append(
            DisplacementArrow(
                start_uv=(u0, v0),
                end_uv=(u1, v1),
                label=f"({u1 - u0:+.2f}, {v1 - v0:+.2f}) m",
            )
        )
        extra_furn.append((c_new, "#16a34a", "repaired"))
        base_furn = [c_old]
    else:
        base_furn = [orig_chair]

    svg = render_topview_svg(
        frame=frame,
        walls=[scene.get(wid) for wid in wall_ids],
        door_openings=[o for o in openings if o.touches_floor],
        furniture=base_furn,
        door_clearance_m=min_door_clearance_m,
        title=f"Task 05 Top-View ({variant}, {mode_label})",
        arrows=arrows,
        extra_furniture=extra_furn,
    )
    (out_dir / "topview.svg").write_text(svg, encoding="utf-8")

    # D4-S5: Render V2 top-view evidence PNG + isolated visual_check (skipped cleanly without Key)
    views_dir = out_dir / "views"
    views_dir.mkdir(parents=True, exist_ok=True)
    png_arrows = [(a.start_uv, a.end_uv, a.label) for a in arrows]
    v2_png = render_topview_evidence_png(
        frame=frame,
        walls=[scene.get(wid) for wid in wall_ids],
        door_openings=[o for o in openings if o.touches_floor],
        furniture=base_furn,
        out_path=views_dir / f"topview_{variant}.png",
        door_clearance_m=min_door_clearance_m,
        title=f"Task 05 Evidence ({variant})",
        arrows=png_arrows,
        extra_furniture=extra_furn,
    )
    v2_claims = [
        "Repaired chair footprint lies completely inside the floor boundary.",
        "Repaired chair footprint lies outside the red dashed door clearance zone.",
    ]
    if no_vision:
        v2_check = {"status": "skipped", "reason": "disabled_by_flag", "verdicts": []}
    else:
        v2_check = visual_check_claims(v2_png, v2_claims, model=model)
    (views_dir / "v2_visual_check.json").write_text(
        json.dumps(v2_check, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    initial_branches = [b for b in branch_checks if b not in repair_branch_set]
    initial_passing = [
        (b, move_dists.get(b, 0.0))
        for b in initial_branches
        if branch_checks[b]["all_pass"]
    ]
    initial_failing = [b for b in initial_branches if not branch_checks[b]["all_pass"]]
    best_initial = min(initial_passing, key=lambda x: x[1])[0] if initial_passing else None

    # Resolve each repair branch back to its root initial branch via BranchStore parent chain
    def _root_initial_branch(bid: str) -> str:
        cur = bid
        seen: set[str] = set()
        while cur in session.branches.branch_ids() and cur not in seen:
            seen.add(cur)
            parent = session.branches.meta(cur).parent
            if not parent or parent == "main":
                return cur
            cur = parent
        return cur

    passing_repairs_by_root: dict[str, list[str]] = {}
    for b in branch_checks:
        if b in repair_branch_set and branch_checks[b]["all_pass"]:
            root_b = _root_initial_branch(b)
            passing_repairs_by_root.setdefault(root_b, []).append(b)

    all_repairs_passed = (
        not provenance_error
        and len(initial_failing) > 0
        and all(len(passing_repairs_by_root.get(fb, [])) >= 1 for fb in initial_failing)
    )
    failure_reason = ""
    if not all_repairs_passed:
        failure_reason = (
            f"provenance_error:{provenance_error[:120]}" if provenance_error else "repair_failed"
        )

    record = {
        "task": "t05",
        "variant": variant,
        "mode": mode_label,
        "model": active_model,
        "run_id": out_dir.name,
        "turns": res.turns,
        "repair_attempts": repair_attempts,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "threshold_m": min_door_clearance_m,
        "best_initial_position": best_initial,
        "branch_checks": {
            b: {
                "all_pass": d["all_pass"],
                "door_distance_m": d["door_distance_m"],
            }
            for b, d in branch_checks.items()
        },
        "v2_visual_check": v2_check["status"],
        "provenance": provenance,
        "reference": f"t05 ({variant}, thr={min_door_clearance_m:.2f}m): repairs pass",
        "passed_acceptance": all_repairs_passed,
        "failure_reason": failure_reason,
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
