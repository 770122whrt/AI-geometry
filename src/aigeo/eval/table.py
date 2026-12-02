"""Summarize recorded unified, paired baseline, and diagnostic evaluations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aigeo.kernel.tol import LEN_TOL

_STANDARD_LIVE_ARCHIVES = {
    "final_live_glb": "glb",
    "final_live_usd": "usd",
    "final_live_ifc": "ifc",
    "unified_live": "glb",
    "multiformat_live_usd": "usd",
    "multiformat_live_ifc": "ifc",
}


def _unified_live_summary(root: Path) -> list[str]:
    cohorts: dict[tuple[str, str], list[tuple[Path, dict[str, Any]]]] = {}
    for result in sorted(root.glob("*/*/result.json")):
        record = json.loads(result.read_text(encoding="utf-8"))
        if record.get("mode") != "unified_live":
            continue
        archive = result.parent.parent.name
        # The early GLB manifests predate source_format.
        fmt = record.get("source_format") or _STANDARD_LIVE_ARCHIVES.get(archive, "unknown")
        variant = record.get("variant") or (
            "standard" if archive in _STANDARD_LIVE_ARCHIVES else archive
        )
        cohorts.setdefault((fmt, variant), []).append((result, record))

    lines = ["## 统一 21 工具 Agent 实盘", ""]
    if not cohorts:
        lines.append("本地暂无统一实盘结果清单。")
        return lines

    all_runs = [record for runs in cohorts.values() for _, record in runs]
    total_passed = sum(record["passed"] for record in all_runs)
    total_refs = sum(
        int((record.get("provenance_summary") or {}).get("checked_refs", 0) or 0)
        for record in all_runs
    )
    total_nums = sum(
        int((record.get("provenance_summary") or {}).get("checked_numbers", 0) or 0)
        for record in all_runs
    )
    lines.append(
        f"实盘存档共 **{total_passed}/{len(all_runs)}** 通过（共核对 `{total_refs}` 处工具引用、"
        f"`{total_nums}` 个报告小数）。通过状态沿用运行清单的验收标志，"
        "依据任务结束、报告溯源和启用视觉时的调用记录。题 02 和 03 的 A/C 子题各计一次运行。"
    )
    if (root / "final_live_glb" / "summary.md").is_file():
        lines.append("详见[GLB 实盘汇总](final_live_glb/summary.md)。")
    elif (root / "unified_live" / "summary.md").is_file():
        lines.append("详见[原始 GLB 实盘汇总](unified_live/summary.md)。")
    lines.extend(
        [
            "",
            "| 输入格式 | 场景 | 通过/运行数 | 覆盖题数 |",
            "|---|---|---:|---:|",
        ]
    )
    for (fmt, variant), runs in sorted(cohorts.items()):
        passed = sum(record["passed"] for _, record in runs)
        tasks = {record["task_id"][:3] for _, record in runs}
        lines.append(f"| {fmt.upper()} | `{variant}` | {passed}/{len(runs)} | {len(tasks)} |")
    lines.extend(
        [
            "",
            "| 运行 | 格式 / 场景 | 模型 | 状态 | 轮次 / 工具 / 视觉 "
            "| 引用数 / 已核对小数 | 证据 |",
            "|---|---|---|---|---:|---:|---|",
        ]
    )
    for (fmt, variant), runs in sorted(cohorts.items()):
        for result, record in runs:
            evidence = " · ".join(
                f"[{label}]({path.relative_to(root).as_posix()})"
                for label, path in (
                    ("结果", result),
                    ("报告", result.with_name("report.md")),
                    ("trace", result.with_name("trace.jsonl")),
                )
                if path.is_file()
            )
            status = "PASS" if record["passed"] else "FAIL"
            prov = record.get("provenance_summary") or {}
            lines.append(
                f"| `{record['task_id']}` | {fmt.upper()} / {variant} | "
                f"`{record.get('llm_model', 'unknown')}` | {status} | "
                f"{record.get('turns', '—')} / {record.get('tool_call_count', '—')} / "
                f"{record.get('vision_check_count', '—')} | "
                f"{prov.get('checked_refs', '—')} / {prov.get('checked_numbers', '—')} | "
                f"{evidence} |"
            )
    return lines


def _diagnostic_summary(root: Path) -> list[str]:
    lines = ["", "## B0 硬编码探针与隔离视觉诊断", ""]
    b0_path = root / "probes" / "b0_vs_ours_demo.json"
    if b0_path.is_file():
        data = json.loads(b0_path.read_text(encoding="utf-8"))
        reference = data["reference_door_distance_m"]
        pairs = (
            (data["b0_anonymous_lookup"]["value_m"], data["ours_original_m"]),
            (data["b0_world_axis_under_33deg_yaw_m"], data["ours_33deg_yaw_translated_m"]),
        )
        b0_pass = sum(b0 is not None and abs(b0 - reference) <= LEN_TOL for b0, _ in pairs)
        ours_pass = sum(abs(ours - reference) <= LEN_TOL for _, ours in pairs)
        lines.append(
            f"- B0 门距探针在匿名化、33° 偏航加平移两种条件下通过 "
            f"**{b0_pass}/{len(pairs)}**，Ours 几何测量通过 **{ours_pass}/{len(pairs)}**。"
            f"参考 {reference:.4f} m，B0 匿名化状态为 "
            f"`{data['b0_anonymous_lookup']['status']}`，偏航后得到 "
            f"{data['b0_world_axis_under_33deg_yaw_m']:.4f} m。"
            f"Ours 的合成 Z-up 门距为 {data['ours_z_up_converted_m']:.4f} m。"
            " [探针结果](probes/b0_vs_ours_demo.json)"
        )
    else:
        lines.append("- 本地暂无 B0 门距探针记录。")

    lines.append("- VLM-only 整题通过率暂无可计分的同题对照记录。")
    vision_path = root / "d6_vision_injection_live" / "vision_injection_report.json"
    if vision_path.is_file():
        data = json.loads(vision_path.read_text(encoding="utf-8"))
        tp, fn = data["true_positives"], data["false_negatives"]
        fp, tn = data["false_positives"], data["true_negatives"]
        lines.append(
            f"- 隔离视觉以渲染图和候选断言为输入。历史实盘评估 "
            f"**{data['evaluated_cases']}/{data['total_cases']}** 个案例，"
            f"检出 **{tp}/{tp + fn}** 个注入错误，误报 **{fp}/{fp + tn}** 个正确案例。"
            " [注入实验结果](d6_vision_injection_live/vision_injection_report.json)"
        )
    else:
        lines.append("- 本地暂无隔离视觉实盘注入实验记录。")
    return lines


def generate_summary_markdown(outputs_root: Path | str) -> Path:
    """Write the observed run cohorts and paired B2 comparisons to summary.md."""
    root = Path(outputs_root)
    records: list[dict[str, Any]] = []
    if root.exists():
        for res_file in sorted(root.glob("*/result.json")):
            records.append(json.loads(res_file.read_text(encoding="utf-8")))

    # Group by (task, variant); prefer live agent > agent_scripted > replay > scripted
    _mode_rank = {
        "agent": 40,
        "agent_live": 40,
        "agent_scripted": 30,
        "scripted_agent": 30,
        "replay": 20,
        "scripted": 10,
    }
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    for rec in records:
        key = (str(rec.get("task", "?")), str(rec.get("variant", "standard")))
        mode = str(rec.get("mode", "unknown"))
        bucket = "b2" if mode == "b2" else "ours"
        existing = grouped.setdefault(key, {}).get(bucket)
        if existing is None:
            grouped[key][bucket] = rec
        else:
            old_rank = _mode_rank.get(str(existing.get("mode", "")), 5)
            new_rank = _mode_rank.get(mode, 5)
            # Prefer real live model over scripted/replay at equal mode name
            old_live = 1 if existing.get("model") not in (None, "scripted", "replay", "") else 0
            new_live = 1 if rec.get("model") not in (None, "scripted", "replay", "") else 0
            if (new_rank, new_live, str(rec.get("run_id", ""))) >= (
                old_rank,
                old_live,
                str(existing.get("run_id", "")),
            ):
                grouped[key][bucket] = rec

    lines = [
        "# AI-Geometry 评测汇总",
        "",
        *_unified_live_summary(root),
        "",
        "## B2 规则基线对照与扰动评测",
        "",
        "说明：`B2` 规则基线的全部 10 个案例均可通过 `python -m aigeo run <t04|t05|t09> --b2` "
        "或 `python tools/run_replay_all.py` 在本地离线重跑（无需 API Key）；对应实盘配对可经 "
        "`python tools/run_live_eval.py` 重跑。注意 `t05 / standard`（4.8 m 标准房，右移修复门距 "
        "`1.0700 m`）与 `t05 / narrow_room`（1.20 m 窄房变体，纵深退避门距 `1.5036 m`）"
        "分属不同房间尺度场景。",
        "",
        "| 题目与场景 | 验收项和参考 | B2 | Ours | 调用步数、耗时、失败原因 |",
        "|---|---|---|---|---|",
    ]

    both_pass = only_ours = only_b2 = both_fail = 0
    for (task, variant), pair in sorted(grouped.items()):
        b2 = pair.get("b2")
        ours = pair.get("ours")
        ref = (ours or b2 or {}).get("reference", "—")

        b2_cell = "—"
        if b2 is not None:
            tag = "✓" if b2.get("passed_acceptance") else "✗"
            b2_cell = f"{tag} `{b2.get('run_id')}`"
            if b2.get("door_distance_m") is not None:
                b2_cell += f" (d={b2['door_distance_m']:.4f}m)"

        ours_cell = "—"
        meta_parts: list[str] = []
        if ours is not None:
            tag = "✓" if ours.get("passed_acceptance") else "✗"
            ours_cell = f"{tag} `{ours.get('run_id')}` [{ours.get('mode')}]"
            if ours.get("door_distance_m") is not None:
                ours_cell += f" (d={ours['door_distance_m']:.4f}m)"
            meta_parts.append(f"Ours: {ours.get('turns', 0)} turns, {ours.get('elapsed_s', 0)}s")
            if ours.get("failure_reason"):
                meta_parts.append(f"Ours err: {ours['failure_reason']}")
        if b2 is not None:
            meta_parts.append(f"B2: {b2.get('elapsed_s', 0)}s")
            if b2.get("failure_reason"):
                meta_parts.append(f"B2 err: {b2['failure_reason']}")

        if b2 is not None and ours is not None:
            bp = bool(b2.get("passed_acceptance"))
            op = bool(ours.get("passed_acceptance"))
            if bp and op:
                both_pass += 1
            elif op and not bp:
                only_ours += 1
            elif bp and not op:
                only_b2 += 1
            else:
                both_fail += 1

        meta_str = " · ".join(meta_parts)
        lines.append(f"| `{task}` / `{variant}` | {ref} | {b2_cell} | {ours_cell} | {meta_str} |")

    paired_total = both_pass + only_ours + only_b2 + both_fail
    unpaired_b2_only = sum(
        1 for pair in grouped.values() if pair.get("b2") is not None and pair.get("ours") is None
    )
    unpaired_ours_only = sum(
        1 for pair in grouped.values() if pair.get("ours") is not None and pair.get("b2") is None
    )
    lines.extend(
        [
            "",
            "## 成对统计",
            f"- 汇总总样例数：`{len(grouped)}`（已成对 `{paired_total}` · "
            f"仅 B2 待 live 配对 `{unpaired_b2_only}` · "
            f"仅 Ours 无 B2 对照 `{unpaired_ours_only}`）",
            f"- 已成对样例分布 — 两边都通过：`{both_pass}` · 只有 Agent 通过：`{only_ours}` "
            f"· 只有 B2 通过：`{only_b2}` · 两边都失败：`{both_fail}`",
        ]
    )
    paired = [
        (variant, pair) for (_, variant), pair in grouped.items() if "b2" in pair and "ours" in pair
    ]
    if paired:
        lines.extend(
            [
                "",
                "| 成对样例 | B2 通过 | Ours 通过 |",
                "|---|---:|---:|",
            ]
        )
        for name, cohort in (
            ("全部", paired),
            ("标准场景", [row for row in paired if row[0] == "standard"]),
            ("规则、尺度或拓扑扰动", [row for row in paired if row[0] != "standard"]),
        ):
            if cohort:
                b2_pass = sum(bool(pair["b2"].get("passed_acceptance")) for _, pair in cohort)
                ours_pass = sum(bool(pair["ours"].get("passed_acceptance")) for _, pair in cohort)
                lines.append(f"| {name} | {b2_pass}/{len(cohort)} | {ours_pass}/{len(cohort)} |")

    unpaired_perturbations = [
        pair["ours"]
        for (_, variant), pair in grouped.items()
        if variant != "standard" and "ours" in pair and "b2" not in pair
    ]
    if unpaired_perturbations:
        passed = sum(bool(record.get("passed_acceptance")) for record in unpaired_perturbations)
        lines.extend(["", f"单独验收的扰动通过 **{passed}/{len(unpaired_perturbations)}**。"])
    lines.extend(_diagnostic_summary(root))

    out_path = root / "summary.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path
