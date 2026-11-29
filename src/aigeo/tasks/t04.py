"""Task 04 driver: room furniture placement check (Agent / Scripted / Replay)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from aigeo.agent import (
    AssistantMessage,
    Context,
    DeepSeekProvider,
    ReplayProvider,
    RoomSession,
    ScriptedProvider,
    ToolCall,
    TraceWriter,
    UserMessage,
    agent_loop,
    build_system_prompt,
    has_api_key,
    make_read_kb_tool,
    make_room_rule_tools,
)
from aigeo.facts import extract_scene_facts
from aigeo.io import RawScene, extract_official_glb, load_glb
from aigeo.spatial_map import (
    BranchStore,
    build_room_frame,
    check_all_room_rules,
    detect_wall_openings,
    load_roles_file,
    load_spatial_map,
    resolve_roles,
)
from aigeo.tasks.report import make_finish_provenance_validator, verify_report_provenance
from aigeo.tasks.svg import render_topview_svg
from aigeo.tasks.t09 import identify_room_pure_geometry

DEFAULT_T04_PROMPT = (
    "检查房间中的家具摆放：\n"
    "1. 统计房间内的家具数量，检查是否满足“每个房间至少有一件家具”。\n"
    "2. 检查每件家具的完整占地是否位于地板边界内，以及是否穿入墙体。\n"
    "3. 测量每件家具到房间各门洞的距离，检查是否都至少为 1 m。\n"
    "4. 分别对家具数量、占地范围、距门距离和穿墙情况给出 pass/fail/insufficient_info，"
    "附测量值和问题位置。只检查，不移动或删除物体。"
)

T04_SYSTEM_PROMPT = (
    "You are AI-Geometry Agent. Follow three strict rules:\n"
    "1. Never calculate numbers mentally; call tools to inspect map and check rules.\n"
    "2. Map the user's natural-language prompt (including unit conversions like cm -> m) "
    "to tool parameters, state assumptions explicitly, and mark missing info honestly.\n"
    "3. Every decimal number in your final report MUST cite [#call_id] from a tool result. "
    "Call `finish` alone as your final turn."
)


def prepare_room_session(
    *,
    zip_path: Path | None = None,
    scene: RawScene | None = None,
    roles_path: Path | None = None,
    spatial_map_path: Path | None = None,
    models_dir: Path | None = None,
    seed: int = 42,
) -> RoomSession:
    """Load GLB or accept RawScene, extract facts, and build/load room spatial map."""
    if scene is None:
        if zip_path is None or models_dir is None:
            raise ValueError("Either scene or (zip_path, models_dir) must be provided.")
        glb_path = extract_official_glb(zip_path, models_dir)
        scene = load_glb(glb_path, seed=seed)
    facts = extract_scene_facts(scene)

    if spatial_map_path is not None:
        frame, openings_t, roles, _raw = load_spatial_map(spatial_map_path)
    elif roles_path is not None:
        roles = resolve_roles(scene, load_roles_file(roles_path))
        floor = scene.get(roles["floor"][0])
        walls = [scene.get(pid) for pid in roles["wall"]]
        frame = build_room_frame(floor, walls, np.asarray(facts.up_axis, dtype=np.float64))
        openings = []
        for side, wid in (
            ("left", frame.left_wall_id),
            ("right", frame.right_wall_id),
            ("back", frame.back_wall_id),
            ("front", frame.front_wall_id),
        ):
            if wid is not None:
                openings.extend(detect_wall_openings(scene.get(wid), side, frame))
        openings_t = tuple(openings)
    else:
        frame, openings_t, _idents, roles = identify_room_pure_geometry(scene, facts)

    return RoomSession(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        roles=roles,
        frame=frame,
        openings=openings_t,
    )


def _has_deepseek_key() -> bool:
    return has_api_key("DEEPSEEK_API_KEY")


def _make_scripted_t04_provider(
    session: RoomSession,
    *,
    min_door_clearance_m: float = 1.0,
    min_furniture_count: int = 1,
) -> ScriptedProvider:
    """Offline scripted trajectory verifying error recovery, check_rules, and isolated finish."""
    assert session.frame is not None
    from aigeo.spatial_map import check_all_room_rules

    furn = session.role_parts("main", "chair")
    fl = session.role_parts("main", "floor")[0]
    walls = session.role_parts("main", "wall")
    doors = [o for o in session.openings if o.touches_floor]
    rules = check_all_room_rules(
        furniture=furn,
        floor=fl,
        walls=walls,
        door_openings=doors,
        frame=session.frame,
        min_furniture=min_furniture_count,
        min_door_clearance_m=min_door_clearance_m,
    )
    by_name = {r.rule: r for r in rules}
    fp_r = by_name["footprint_in_floor"]
    door_r = by_name["door_clearance"]
    wall_r = by_name["wall_penetration"]
    cnt_r = by_name["furniture_count"]

    report_body = (
        "# Task 04 房间家具摆放规则检查报告（Agent）\n\n"
        "## 假设清单\n"
        f"- 房间范围以地板顶面边界为准，净尺寸 {session.frame.net_width_m:.3f} m × "
        f"{session.frame.net_depth_m:.3f} m [#c1]\n"
        f"- 家具仅计入椅子；距门阈值采用 {min_door_clearance_m:.3f} m（含等于） [#c3]\n\n"
        "## 四项检查结论\n"
        "| 检查项 | 结论 | 测量值 | 阈值 | 说明 |\n"
        "|---|---|---:|---:|---|\n"
        f"| 家具数量 (`furniture_count`) | {cnt_r.status} | {cnt_r.value} 件 | "
        f">= {min_furniture_count} 件 | 房间内检测到家具 [#c3] |\n"
        f"| 占地范围 (`footprint_in_floor`) | {fp_r.status} | {float(fp_r.value or 0.0):.4f} m | "
        f"<= 0.001 m | 最小边距 {float(fp_r.margin or 0.0):.4f} m [#c3] |\n"
        f"| 距门距离 (`door_clearance`) | {door_r.status} | {float(door_r.value or 0.0):.4f} m | "
        f">= {min_door_clearance_m:.3f} m | 距门余量 {float(door_r.margin or 0.0):.4f} m [#c3] |\n"
        f"| 穿墙情况 (`wall_penetration`) | {wall_r.status} | "
        f"{float(wall_r.value or 0.0):.4f} m³ | <= 0.0000001 m³ | 实体交集体积核查 [#c3] |\n"
    )
    return ScriptedProvider(
        [
            AssistantMessage(
                text="Inspecting room map and running placement rule checks.",
                tool_calls=(
                    ToolCall(call_id="c1", name="get_map", arguments={"branch_id": "main"}),
                    ToolCall(
                        call_id="c2",
                        name="check_rules",
                        arguments={"branch_id": "main", "min_door_clearance_m": -1.0},
                    ),
                ),
                model="scripted-t04",
            ),
            AssistantMessage(
                text="Corrected min_door_clearance_m to positive meters and re-running.",
                tool_calls=(
                    ToolCall(
                        call_id="c3",
                        name="check_rules",
                        arguments={
                            "branch_id": "main",
                            "min_furniture_count": min_furniture_count,
                            "min_door_clearance_m": min_door_clearance_m,
                        },
                    ),
                ),
                model="scripted-t04",
            ),
            AssistantMessage(
                text="Submitting final Task 04 inspection report.",
                tool_calls=(
                    ToolCall(
                        call_id="c4",
                        name="finish",
                        arguments={
                            "summary": (
                                f"Task 04: count={cnt_r.status}, footprint={fp_r.status}, "
                                f"door={door_r.status} ({float(door_r.value or 0.0):.4f} m), "
                                f"wall={wall_r.status}"
                            ),
                            "report": report_body,
                        },
                    ),
                ),
                model="scripted-t04",
            ),
        ]
    )


def run_t04_agent(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    roles_path: Path | None = None,
    spatial_map_path: Path | None = None,
    out_dir: Path,
    prompt_text: str | None = None,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
    use_live_llm: bool = False,
    model: str = "deepseek-chat",
    thinking: bool = False,
    allow_scripted_fallback: bool = True,
    min_door_clearance_m: float = 1.0,
    expected_threshold_m: float | None = None,
) -> dict[str, Any]:
    """Run Task 04 in Agent / Scripted / Replay mode and write all standard artifacts."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    session = prepare_room_session(
        scene=scene,
        zip_path=zip_path,
        roles_path=roles_path,
        spatial_map_path=spatial_map_path,
        models_dir=out_dir.parent / "models",
        seed=seed,
    )
    assert session.frame is not None

    roles_source = (
        f"ai_spatial_map:{spatial_map_path}"
        if spatial_map_path is not None
        else ("explicit_--roles" if roles_path else "heuristic_fallback_b2_style")
    )
    (out_dir / "facts.json").write_text(session.facts.to_json(), encoding="utf-8")
    (out_dir / "spatial_map.json").write_text(
        json.dumps(
            {
                "frame": session.frame.to_dict(),
                "openings": [o.to_dict() for o in session.openings],
                "roles": session.roles,
                "roles_source": roles_source,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = [make_read_kb_tool(), *make_room_rule_tools()]
    verify_hashes: dict[str, str] | None = None

    mode_label = "agent"
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        active_model = "replay"
        mode_label = "replay"
    elif use_live_llm:
        if not _has_deepseek_key():
            if allow_scripted_fallback:
                provider = _make_scripted_t04_provider(
                    session, min_door_clearance_m=min_door_clearance_m
                )
                active_model = "scripted-t04"
                mode_label = "scripted"
            else:
                raise RuntimeError("DEEPSEEK_API_KEY not set and scripted fallback disabled.")
        else:
            provider = DeepSeekProvider(thinking=thinking)
            active_model = model
    elif allow_scripted_fallback:
        provider = _make_scripted_t04_provider(session, min_door_clearance_m=min_door_clearance_m)
        active_model = "scripted-t04"
        mode_label = "scripted"
    else:
        raise RuntimeError("Live LLM not enabled (--live) and scripted fallback disabled.")

    sys_prompt = build_system_prompt(T04_SYSTEM_PROMPT)
    ctx = Context(
        system_prompt=sys_prompt,
        messages=[UserMessage.from_text(prompt_text or DEFAULT_T04_PROMPT)],
        tools=tools,
    )
    res = agent_loop(
        ctx,
        provider,
        session,
        model=active_model,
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
            raise RuntimeError(f"Task 04 agent run did not finish cleanly: {res.stop_reason}")
        provenance_error = f"not_finished:{res.stop_reason}"
    else:
        try:
            provenance = verify_report_provenance(report_text, trace_path)
        except ValueError as exc:
            if mode_label != "agent":
                raise
            provenance_error = str(exc)

    # Aggregate ALL successful check_rules calls (supports single-call or multi-call LLMs)
    exp_thr = min_door_clearance_m if expected_threshold_m is None else expected_threshold_m
    rule_calls: list[dict[str, Any]] = []
    for cid, det in res.tool_details_by_call_id.items():
        if res.tool_names_by_call_id.get(cid) == "check_rules" or (
            "results" in det and isinstance(det["results"], list)
        ):
            rule_calls.append(det)

    checked_thresholds = [
        float(det["min_door_clearance_m"])
        for det in rule_calls
        if "min_door_clearance_m" in det
    ]
    threshold_matched = any(abs(t - exp_thr) <= 1e-3 for t in checked_thresholds)

    # Merge rule results, letting calls at exp_thr take precedence over exploratory boundary probes
    merged_rules: dict[str, dict[str, Any]] = {}
    used_threshold = exp_thr if threshold_matched else (
        checked_thresholds[-1] if checked_thresholds else min_door_clearance_m
    )
    non_matching_calls = [
        d for d in rule_calls if abs(float(d.get("min_door_clearance_m", -1.0)) - exp_thr) > 1e-3
    ]
    matching_calls = [
        d for d in rule_calls if abs(float(d.get("min_door_clearance_m", -1.0)) - exp_thr) <= 1e-3
    ]
    for det in [*non_matching_calls, *matching_calls]:
        for r in det.get("results", []):
            if isinstance(r, dict) and "rule" in r:
                merged_rules[str(r["rule"])] = r

    svg = render_topview_svg(
        frame=session.frame,
        walls=session.role_parts("main", "wall"),
        door_openings=[o for o in session.openings if o.touches_floor],
        furniture=session.role_parts("main", "chair"),
        door_clearance_m=used_threshold,
        title=f"Task 04 Top-View ({variant}, {mode_label})",
    )
    (out_dir / "topview.svg").write_text(svg, encoding="utf-8")

    elapsed_s = time.perf_counter() - t0
    statuses = {name: rec["status"] for name, rec in merged_rules.items()}
    door_val = (
        merged_rules["door_clearance"]["value"] if "door_clearance" in merged_rules else None
    )

    # Compare against deterministic ground truth on the exact same session & expected threshold
    expected_rules = check_all_room_rules(
        furniture=session.role_parts("main", "chair"),
        floor=session.role_parts("main", "floor")[0],
        walls=session.role_parts("main", "wall"),
        door_openings=[o for o in session.openings if o.touches_floor],
        frame=session.frame,
        min_door_clearance_m=exp_thr,
    )
    expected_statuses = {r.rule: r.status for r in expected_rules}
    expected_door_status = expected_statuses["door_clearance"]
    rules_matched = all(
        statuses.get(rule_name) == exp_st for rule_name, exp_st in expected_statuses.items()
    )
    passed_rules = (
        not provenance_error
        and threshold_matched
        and rules_matched
        and door_val is not None
    )
    failure_reason = ""
    if not passed_rules:
        if provenance_error:
            failure_reason = f"provenance_error:{provenance_error[:120]}"
        elif not threshold_matched:
            failure_reason = "threshold_mismatch"
        else:
            failure_reason = "rule_status_mismatch"

    result_record = {
        "task": "t04",
        "variant": variant,
        "mode": mode_label,
        "model": active_model,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(elapsed_s, 3),
        "statuses": statuses,
        "expected_statuses": expected_statuses,
        "door_distance_m": door_val,
        "threshold_m": used_threshold,
        "expected_threshold_m": exp_thr,
        "threshold_matched": threshold_matched,
        "provenance": provenance,
        "reference": f"thr={exp_thr:.2f}m, door={expected_door_status}",
        "passed_acceptance": passed_rules,
        "failure_reason": failure_reason,
    }
    (out_dir / "result.json").write_text(
        json.dumps(result_record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result_record
