"""Audit and summarize all 12 Grand Unified Live DeepSeek + Vision task runs (Tasks 01–10)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ORDER = [
    "t01",
    "t02a",
    "t02c",
    "t03a",
    "t03c",
    "t04",
    "t05",
    "t06",
    "t07",
    "t08",
    "t09",
    "t10",
]


def summarize_unified_live(root: Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    tool_sets: set[tuple[str, ...]] = set()

    for tid in ORDER:
        res_path = root / tid / "result.json"
        if not res_path.is_file():
            raise FileNotFoundError(f"Missing result.json for {tid}: {res_path}")
        rec = json.loads(res_path.read_text(encoding="utf-8"))
        tool_sets.add(tuple(rec["unified_tool_names"]))
        rows.append(rec)

    md_lines = [
        "# AI-Geometry Grand Unified Live Evaluation Summary (Tasks 01–10)",
        "",
        f"- **Architecture**: Single unified 21-tool low-level geometry Agent "
        f"(distinct registered toolsets across all {len(rows)} runs = **{len(tool_sets)}**)",
        "- **LLM**: Live `deepseek-chat` (`DEEPSEEK_API_KEY`)",
        "- **Vision**: Strictly isolated one-shot `deepseek-flash` "
        "(`render_view` + `visual_check`)",
        "- **AI-to-AI Chaining**: Live `t09` built `spatial_map.json` from zero metadata, "
        "consumed by downstream room tasks (`t01`, `t02c`, `t03c`, `t04`, `t05`, `t06`, `t08`)",
        "",
        "| Run | Task | Model | Passed | Turns | Calls | Tools Used | "
        "Citations / Verified Decimals | Vision Checks (agree/disagree/unsure) | "
        "Chained `spatial_map` | Elapsed |",
        "|---|---|---|:---:|---:|---:|---:|---:|---:|:---:|---:|",
    ]

    total_vis = 0
    total_refs = 0
    total_nums = 0
    total_passed = 0

    for r in rows:
        prov = r.get("provenance_summary") or {}
        refs = int(prov.get("checked_refs", 0))
        nums = int(prov.get("checked_numbers", 0))
        total_refs += refs
        total_nums += nums
        vis_cnt = int(r.get("vision_check_count", 0))
        total_vis += vis_cnt
        verdicts = r.get("vision_verdicts") or []
        n_ag = sum(1 for v in verdicts if v == "agree")
        n_dis = sum(1 for v in verdicts if v == "disagree")
        n_un = sum(1 for v in verdicts if v == "unsure")
        if r.get("passed"):
            total_passed += 1
        md_lines.append(
            f"| `{r['task_id']}` | {r['task_number']} | {r['model_key']} | "
            f"{'PASS' if r['passed'] else 'FAIL'} | {r['turns']} | {r['tool_call_count']} | "
            f"{len(r['tools_invoked'])}/21 | "
            f"{'OK' if r['provenance_ok'] else 'FAIL'} ({refs}/{nums}) | "
            f"{vis_cnt} ({n_ag}/{n_dis}/{n_un}) | "
            f"{'Yes' if r.get('loaded_spatial_map') else 'No'} | {r['elapsed_s']:.1f}s |"
        )

    md_lines.extend(
        [
            "",
            "## Totals",
            f"- **Pass Rate**: **{total_passed} / {len(rows)}** (all 10 official tasks covered)",
            f"- **Identical Toolset Parity**: **{len(tool_sets)}** unified toolset (21 tools)",
            f"- **Total Verified Provenance Numbers**: **{total_nums}** numbers "
            f"across **{total_refs}** `[#call_id]` citations",
            f"- **Total Isolated Vision Checks**: **{total_vis}** one-shot `deepseek-flash` calls",
            "",
            "## Key Conclusions Extracted by Live DeepSeek",
        ]
    )
    for r in rows:
        summ = (r.get("finish_summary") or "").replace("\n", " ").strip()
        md_lines.append(f"- **`{r['task_id']}` ({r['task_number']})**: {summ}")

    out_md = root / "summary.md"
    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return {
        "total_runs": len(rows),
        "total_passed": total_passed,
        "distinct_toolsets": len(tool_sets),
        "total_vision_checks": total_vis,
        "total_provenance_refs": total_refs,
        "total_provenance_numbers": total_nums,
        "summary_md": str(out_md),
        "rows": rows,
    }


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="outputs/unified_live", help="Unified live archive directory")
    args = ap.parse_args()
    root = Path(args.root)
    info = summarize_unified_live(root)
    print(f"Summary written: {info['summary_md']}")
    print(
        f"Passed: {info['total_passed']}/{info['total_runs']} | "
        f"Distinct toolsets: {info['distinct_toolsets']} | "
        f"Provenance nums: {info['total_provenance_numbers']} "
        f"({info['total_provenance_refs']} refs) | "
        f"Vision checks: {info['total_vision_checks']}"
    )
    for r in info["rows"]:
        prov = r.get("provenance_summary") or {}
        print(
            f"  {r['task_id']:4s} | pass={str(r['passed']):5s} | turns={r['turns']:2d} | "
            f"calls={r['tool_call_count']:2d} | prov={prov.get('checked_numbers',0):3d} nums | "
            f"vis={r['vision_check_count']} | smap={str(r['loaded_spatial_map']):5s} | "
            f"{r['finish_summary'][:90]}"
        )


if __name__ == "__main__":
    main()
