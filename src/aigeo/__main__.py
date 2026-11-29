"""Unified CLI entry point: `python -m aigeo run <task> ...` and `python -m aigeo summary`."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from aigeo.eval import (
    build_narrow_room_scene,
    build_vision_injection_suite,
    evaluate_vision_suite,
    generate_summary_markdown,
    inject_floating_thin_frame,
    merge_parts_into_one,
    run_b2_t04,
    run_b2_t05,
    run_b2_t09,
)
from aigeo.facts import extract_scene_facts
from aigeo.io import extract_official_glb, load_glb
from aigeo.tasks.d1_demo import run_d1_demo
from aigeo.tasks.t01 import run_t01
from aigeo.tasks.t02 import run_t02
from aigeo.tasks.t03a import run_t03a
from aigeo.tasks.t03c import run_t03c
from aigeo.tasks.t04 import run_t04_agent
from aigeo.tasks.t05 import STANDARD_POSITIONS, run_t05_agent
from aigeo.tasks.t06 import run_t06
from aigeo.tasks.t07 import run_t07
from aigeo.tasks.t08 import run_t08
from aigeo.tasks.t09 import identify_room_pure_geometry, run_t09
from aigeo.tasks.t10 import run_t10
from aigeo.tasks.unified_runner import OFFICIAL_TASK_SPECS, run_unified_task

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ZIP = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"
OUTPUTS_ROOT = REPO_ROOT / "outputs"


def _build_t09_variant_scene(zip_path: Path, variant: str, seed: int):
    glb = extract_official_glb(zip_path, OUTPUTS_ROOT / "models")
    scene = load_glb(glb, seed=seed)
    if variant == "standard":
        return scene
    facts = extract_scene_facts(scene)
    frame, _ops, _idents, roles = identify_room_pure_geometry(scene, facts)
    if variant == "merged_mesh":
        wf = roles["window_frame"][0]
        pf = roles["picture_frame"][0]
        return merge_parts_into_one(scene, [wf, pf], merged_id="p_merged")
    if variant == "floating_unknown":
        return inject_floating_thin_frame(scene, frame, part_id="p_float")
    raise ValueError(f"Unknown t09 variant: {variant!r}")


def _cmd_run(args: argparse.Namespace) -> int:
    run_id = args.run_id or f"{args.task}_{args.variant}_{time.strftime('%Y%m%d_%H%M%S')}"
    out_dir = OUTPUTS_ROOT / run_id
    zip_p = Path(args.zip)
    replay_p = Path(args.replay) if args.replay else None
    roles_p = Path(args.roles) if args.roles else None
    smap_p = Path(args.spatial_map) if args.spatial_map else None
    prompt_text = Path(args.prompt).read_text(encoding="utf-8") if args.prompt else None

    if args.task == "d1_demo":
        if roles_p is None:
            print("Error: d1_demo requires explicit --roles <path>.", file=sys.stderr)
            return 2
        run_d1_demo(
            zip_path=zip_p,
            roles_path=roles_p,
            out_dir=out_dir,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(f"OK: artifacts written to {out_dir}")
        return 0

    if args.task == "t09":
        scene = _build_t09_variant_scene(zip_p, args.variant, args.seed)
        if args.b2:
            rec = run_b2_t09(scene=scene, out_dir=out_dir, variant=args.variant, seed=args.seed)
            print(f"OK [B2 t09/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}")
            return 0
        rec = run_t09(
            scene=scene,
            out_dir=out_dir,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
            no_vision=args.no_vision,
            use_live_llm=args.live,
            model=args.model,
            thinking=args.thinking,
        )
        print(
            f"OK [{rec['mode']} t09/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t04":
        if args.b2:
            rec = run_b2_t04(
                zip_path=zip_p,
                roles_path=roles_p,
                out_dir=out_dir,
                prompt_text=prompt_text,
                variant=args.variant,
                seed=args.seed,
            )
            print(f"OK [B2 t04/{args.variant}]: {rec['statuses']} -> {out_dir}")
            return 0
        rec = run_t04_agent(
            zip_path=zip_p,
            roles_path=roles_p,
            spatial_map_path=smap_p,
            out_dir=out_dir,
            prompt_text=prompt_text,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
            use_live_llm=args.live,
            model=args.model,
            thinking=args.thinking,
            expected_threshold_m=args.expected_threshold,
        )
        print(f"OK [{rec['mode']} t04/{args.variant}]: {rec['statuses']} -> {out_dir}")
        return 0

    if args.task == "t05":
        thr = 1.30 if args.variant == "threshold_1_30" else 1.00
        if args.variant == "narrow_room":
            glb = extract_official_glb(zip_p, OUTPUTS_ROOT / "models")
            base_scene = load_glb(glb, seed=args.seed)
            base_facts = extract_scene_facts(base_scene)
            base_frame, _ops, _ids, base_roles = identify_room_pure_geometry(base_scene, base_facts)
            chair = base_scene.get(base_roles["chair"][0])
            narrow_scene, narrow_roles = build_narrow_room_scene(
                chair, base_frame, net_width_m=1.20
            )
            positions = (("pos1", 0.70, 1.62),)
            if args.b2:
                rec = run_b2_t05(
                    scene=narrow_scene,
                    roles_override=narrow_roles,
                    out_dir=out_dir,
                    positions=positions,
                    min_door_clearance_m=1.0,
                    variant="narrow_room",
                )
            else:
                rec = run_t05_agent(
                    scene=narrow_scene,
                    roles_override=narrow_roles,
                    out_dir=out_dir,
                    positions=positions,
                    min_door_clearance_m=1.0,
                    variant="narrow_room",
                    replay_trace=replay_p,
                    no_vision=args.no_vision,
                    use_live_llm=args.live,
                    model=args.model,
                    thinking=args.thinking,
                )
        elif args.b2:
            rec = run_b2_t05(
                zip_path=zip_p,
                out_dir=out_dir,
                positions=STANDARD_POSITIONS,
                min_door_clearance_m=thr,
                variant=args.variant,
                seed=args.seed,
            )
        else:
            rec = run_t05_agent(
                zip_path=zip_p,
                out_dir=out_dir,
                positions=STANDARD_POSITIONS,
                min_door_clearance_m=thr,
                variant=args.variant,
                seed=args.seed,
                replay_trace=replay_p,
                no_vision=args.no_vision,
                use_live_llm=args.live,
                model=args.model,
                thinking=args.thinking,
                spatial_map_path=smap_p,
            )
        print(
            f"OK [{rec['mode']} t05/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t01":
        if args.variant == "yaw33_translate":
            rec = run_t01(
                zip_path=zip_p,
                out_dir=out_dir,
                variant="yaw33_translate",
                angle_deg=33.0,
                translation_m=(3.5, 0.0, -2.2),
                seed=args.seed,
                replay_trace=replay_p,
            )
        else:
            rec = run_t01(
                zip_path=zip_p,
                out_dir=out_dir,
                variant=args.variant,
                seed=args.seed,
                replay_trace=replay_p,
            )
        print(
            f"OK [{rec['mode']} t01/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t03a":
        target_area = 1.2 if args.variant == "area_1_2" else 1.0
        rec = run_t03a(
            zip_path=zip_p,
            out_dir=out_dir,
            target_area_m2=target_area,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(
            f"OK [{rec['mode']} t03a/{args.variant}]: "
            f"passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t03c":
        rec = run_t03c(
            zip_path=zip_p,
            out_dir=out_dir,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(
            f"OK [{rec['mode']} t03c/{args.variant}]: "
            f"passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t03":
        rec_c = run_t03c(
            zip_path=zip_p,
            out_dir=OUTPUTS_ROOT / f"{run_id}_c",
            variant="standard",
            seed=args.seed,
        )
        target_area = 1.2 if args.variant == "area_1_2" else 1.0
        rec_a = run_t03a(
            zip_path=zip_p,
            out_dir=OUTPUTS_ROOT / f"{run_id}_a",
            target_area_m2=target_area,
            variant=args.variant,
            seed=args.seed,
        )
        print(
            f"OK t03: C={rec_c['passed_acceptance']} ({OUTPUTS_ROOT / f'{run_id}_c'}), "
            f"A={rec_a['passed_acceptance']} ({OUTPUTS_ROOT / f'{run_id}_a'})"
        )
        return 0

    if args.task == "t07":
        cut_h = 0.75 if args.variant == "cut_0_75" else 0.5
        rec = run_t07(
            zip_path=zip_p,
            out_dir=out_dir,
            cut_height_m=cut_h,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(
            f"OK [{rec['mode']} t07/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t02":
        rec = run_t02(
            zip_path=zip_p,
            out_dir=out_dir,
            spatial_map_path=smap_p,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(
            f"OK [{rec['mode']} t02/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t06":
        widths = (7.2, 5.0) if args.variant == "wide_7_2_to_5_0" else (6.0, 5.4)
        rec = run_t06(
            zip_path=zip_p,
            out_dir=out_dir,
            spatial_map_path=smap_p,
            widths=widths,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(
            f"OK [{rec['mode']} t06/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t08":
        rec = run_t08(
            zip_path=zip_p,
            out_dir=out_dir,
            spatial_map_path=smap_p,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(
            f"OK [{rec['mode']} t08/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "t10":
        rec = run_t10(
            zip_path=zip_p,
            out_dir=out_dir,
            variant=args.variant,
            seed=args.seed,
            replay_trace=replay_p,
        )
        print(
            f"OK [{rec['mode']} t10/{args.variant}]: passed={rec['passed_acceptance']} -> {out_dir}"
        )
        return 0

    if args.task == "vision_injection":
        glb = extract_official_glb(zip_p, OUTPUTS_ROOT / "models")
        scene = load_glb(glb, seed=args.seed)
        facts = extract_scene_facts(scene)
        frame, openings, _idents, roles = identify_room_pure_geometry(scene, facts)
        cases = build_vision_injection_suite(scene, frame, roles, openings, out_dir / "views")
        if args.no_vision:
            ev = {
                "total_cases": len(cases),
                "evaluated_cases": 0,
                "skipped_count": len(cases),
                "injected_error_total": sum(1 for c in cases if c["injected_error"]),
                "injected_error_detected": 0,
                "detection_rate": None,
                "clean_total": sum(1 for c in cases if not c["injected_error"]),
                "false_positives": 0,
                "false_positive_rate": None,
                "results": [
                    {
                        "case_id": c["case_id"],
                        "category": c["category"],
                        "injected_error": c["injected_error"],
                        "status": "skipped",
                        "reason": "disabled_by_flag",
                    }
                    for c in cases
                ],
            }
        else:
            ev = evaluate_vision_suite(cases, model=args.model)
        (out_dir / "vision_injection_report.json").write_text(
            json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            f"OK vision_injection: total={len(cases)}, skipped={ev['skipped_count']} -> {out_dir}"
        )
        return 0

    print(f"Error: task {args.task!r} is not recognized.", file=sys.stderr)
    return 2


def _cmd_unified(args: argparse.Namespace) -> int:
    zip_p = Path(args.zip)
    out_root = Path(args.out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    replay_p = Path(args.replay) if args.replay else None
    smap_p = Path(args.spatial_map) if args.spatial_map else None
    prompt_override = Path(args.prompt).read_text(encoding="utf-8") if args.prompt else None
    glb_override = Path(args.glb) if args.glb else None

    if args.task == "all":
        # Run t09 FIRST so downstream room tasks chain from t09's AI-built spatial_map.json
        order = [
            "t09",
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
            "t10",
        ]
    else:
        if args.task not in OFFICIAL_TASK_SPECS:
            avail = ", ".join(sorted(OFFICIAL_TASK_SPECS.keys()))
            print(f"Error: unknown unified task {args.task!r}. Available: {avail}", file=sys.stderr)
            return 2
        order = [args.task]

    summary_rows: list[dict] = []
    chained_smap = smap_p
    for tid in order:
        task_out = out_root / tid
        rec = run_unified_task(
            task_id=tid,
            zip_path=zip_p,
            out_dir=task_out,
            model_format=args.format,
            prompt_override=prompt_override if len(order) == 1 else None,
            model_glb_override=glb_override,
            spatial_map_path=chained_smap,
            seed=args.seed,
            use_live_llm=args.live or replay_p is None,
            model=args.model,
            thinking=args.thinking,
            enable_vision=not args.no_vision,
            vision_model=args.vision_model,
            replay_trace=replay_p if len(order) == 1 else None,
            max_turns=args.max_turns,
        )
        if tid == "t09" and (task_out / "spatial_map.json").is_file() and chained_smap is None:
            chained_smap = task_out / "spatial_map.json"
        summary_rows.append(rec)
        print(
            f"[{rec['mode']}] {tid:4s} | passed={rec['passed']} | turns={rec['turns']:2d} | "
            f"calls={rec['tool_call_count']:2d} | prov={rec['provenance_ok']} | "
            f"vision={rec['vision_check_count']}({rec['vision_verdicts']}) | "
            f"elapsed={rec['elapsed_s']:.1f}s -> {task_out}"
        )

    if len(summary_rows) > 1:
        (out_root / "unified_all_summary.json").write_text(
            json.dumps(summary_rows, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return 0 if all(r["passed"] for r in summary_rows) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m aigeo")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Run a task driver")
    run_p.add_argument(
        "task",
        help="Task id (t01..t10, t03a, t03c, vision_injection)",
    )
    run_p.add_argument("--variant", default="standard", help="Task variant name")
    mode = run_p.add_mutually_exclusive_group()
    mode.add_argument("--agent", action="store_true", help="Run Agent mode")
    mode.add_argument("--b2", action="store_true", help="Run B2 rule baseline")
    run_p.add_argument("--replay", default=None, help="Path to trace.jsonl for replay mode")
    run_p.add_argument("--no-vision", action="store_true", help="Disable visual_check")
    run_p.add_argument("--roles", default=None, help="Explicit signature->role JSON (dev/B2 only)")
    run_p.add_argument(
        "--spatial-map",
        default=None,
        help="Path to AI-built spatial_map.json from Task 09 (chains t09 -> t04/t05)",
    )
    run_p.add_argument(
        "--prompt", default=None, help="Optional custom prompt file for rewrite tests"
    )
    run_p.add_argument(
        "--expected-threshold",
        type=float,
        default=None,
        help="Expected door clearance threshold (m) for rewrite scoring",
    )
    run_p.add_argument(
        "--model", default="deepseek-chat", help="LLM model name for live Agent runs"
    )
    run_p.add_argument("--live", action="store_true", help="Force live DeepSeek LLM API call")
    run_p.add_argument("--thinking", action="store_true", help="Enable DeepSeek thinking mode")
    run_p.add_argument("--seed", type=int, default=42, help="Desensitization random seed")
    run_p.add_argument("--zip", default=str(DEFAULT_ZIP), help="Path to official models zip")
    run_p.add_argument("--run-id", default=None, help="Override outputs/<run_id> folder name")

    sum_p = sub.add_parser("summary", help="Aggregate completed runs into <root>/summary.md")
    sum_p.add_argument(
        "--root",
        default=str(OUTPUTS_ROOT),
        help="Root directory containing run archives (defaults to outputs/)",
    )

    uni_p = sub.add_parser(
        "unified",
        help="Run any task (t01..t10, t02a/c, t03a/c, all) via the unified 21-tool Agent",
    )
    uni_p.add_argument(
        "task",
        help="Task id: t01, t02a, t02c, t03a, t03c, t04, t05, t06, t07, t08, t09, t10, or 'all'",
    )
    uni_p.add_argument(
        "--live", action="store_true", help="Run live DeepSeek LLM + isolated vision"
    )
    uni_p.add_argument("--replay", default=None, help="Replay trace.jsonl deterministically")
    uni_p.add_argument("--no-vision", action="store_true", help="Disable isolated visual_check")
    uni_p.add_argument("--model", default="deepseek-chat", help="DeepSeek LLM model name")
    uni_p.add_argument("--vision-model", default="deepseek-flash", help="Isolated VLM model name")
    uni_p.add_argument("--thinking", action="store_true", help="Enable DeepSeek thinking mode")
    uni_p.add_argument("--spatial-map", default=None, help="Optional Task 09 spatial_map.json path")
    uni_p.add_argument("--prompt", default=None, help="Optional custom prompt file")
    uni_p.add_argument(
        "--glb", default=None, help="Optional custom 3D model path (.glb/.usd/.ifc)"
    )
    uni_p.add_argument(
        "--format",
        choices=("glb", "usd", "ifc"),
        default="glb",
        help="Official model format to load from zip (glb, usd, or ifc)",
    )
    uni_p.add_argument("--seed", type=int, default=42, help="Desensitization random seed")
    uni_p.add_argument("--zip", default=str(DEFAULT_ZIP), help="Path to official models zip")
    uni_p.add_argument("--out-root", default=str(OUTPUTS_ROOT / "unified_live"), help="Output root")
    uni_p.add_argument("--max-turns", type=int, default=35, help="Max agent turns per task")

    args = parser.parse_args(argv)
    if args.cmd == "run":
        return _cmd_run(args)
    if args.cmd == "unified":
        return _cmd_unified(args)
    if args.cmd == "summary":
        summary_path = generate_summary_markdown(Path(args.root))
        print(f"OK: summary written to {summary_path}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
