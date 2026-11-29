"""One-click live LLM & vision evaluation harness (requires DEEPSEEK_API_KEY in env or .env).

Executes all API-dependent steps cleanly in order:
  1. D2-S4 & D2-S7 live tool-calling + thinking + vision capability probe
  2. D2-S5 & D2-S6 Task 04 standard + 3 rewritten prompts (pure-geometry roles, --live)
  3. D3-S3, S4, S6 Task 09 standard / merged_mesh / floating_unknown (live Agent + V1 check)
  4. D4-S3, S4, S5 Task 05 standard / threshold_1_30 / narrow_room (live Agent + V2 check)
  5. D6-S2 12-case vision error-injection evaluation (detection rate & false-positive rate)
  6. D6-S1 regenerate outputs/summary.md
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from aigeo.agent.llm import _read_env_key, has_api_key

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run(args: list[str], *, continue_on_error: bool = True) -> int:
    cmd = [sys.executable, *args]
    print(f"\n>>> {' '.join(args)}")
    proc = subprocess.run(cmd, cwd=REPO_ROOT)
    if proc.returncode != 0:
        print(f"WARNING: command exited with code {proc.returncode}: {' '.join(args)}")
        if not continue_on_error:
            raise SystemExit(proc.returncode)
    return proc.returncode


def main() -> int:
    if not has_api_key("DEEPSEEK_API_KEY"):
        print(
            "ERROR: DEEPSEEK_API_KEY not found in environment or .env.\n"
            "Copy .env.example to .env and set DEEPSEEK_API_KEY first.",
            file=sys.stderr,
        )
        return 2

    model = _read_env_key("DEEPSEEK_MODEL") or "deepseek-chat"

    # 1. D2-S4 & D2-S7 live probe
    _run(["tools/probes/p03_deepseek_live_check.py"])

    # 2. D2-S5 & D2-S6: Task 04 standard + 3 rewritten prompts (pure-geometry, --live)
    _run(
        [
            "-m",
            "aigeo",
            "run",
            "t04",
            "--agent",
            "--live",
            "--model",
            model,
            "--expected-threshold",
            "1.0",
            "--run-id",
            "t04_standard_live",
        ]
    )
    # Deterministic replay verification on the freshly recorded live trace
    _run(
        [
            "-m",
            "aigeo",
            "run",
            "t04",
            "--replay",
            "outputs/t04_standard_live/trace.jsonl",
            "--expected-threshold",
            "1.0",
            "--run-id",
            "t04_standard_live_replay",
        ]
    )
    rewrites = [
        ("rewrite_01", "eval/rewrites/t04_01.txt", "1.0"),
        ("rewrite_02", "eval/rewrites/t04_02.txt", "1.2"),
        ("rewrite_03", "eval/rewrites/t04_03.txt", "1.0"),
    ]
    for var_name, prompt_file, exp_thr in rewrites:
        _run(
            [
                "-m",
                "aigeo",
                "run",
                "t04",
                "--agent",
                "--live",
                "--prompt",
                prompt_file,
                "--variant",
                var_name,
                "--expected-threshold",
                exp_thr,
                "--model",
                model,
                "--run-id",
                f"t04_{var_name}_live",
            ]
        )

    # 3. D3: Task 09 standard + merged_mesh + floating_unknown (live + V1)
    for var_name in ("standard", "merged_mesh", "floating_unknown"):
        _run(
            [
                "-m",
                "aigeo",
                "run",
                "t09",
                "--agent",
                "--live",
                "--variant",
                var_name,
                "--model",
                model,
                "--run-id",
                f"t09_{var_name}_live",
            ]
        )

    # 4. D4: Task 05 standard + threshold_1_30 + narrow_room (live + V2)
    for var_name in ("standard", "threshold_1_30", "narrow_room"):
        _run(
            [
                "-m",
                "aigeo",
                "run",
                "t05",
                "--agent",
                "--live",
                "--variant",
                var_name,
                "--model",
                model,
                "--run-id",
                f"t05_{var_name}_live",
            ]
        )

    # 5. D6-S2: 12-case vision error-injection evaluation
    _run(
        [
            "-m",
            "aigeo",
            "run",
            "vision_injection",
            "--model",
            model,
            "--run-id",
            "d6_vision_injection_live",
        ]
    )

    # 6. D6-S1: Regenerate paired summary table
    _run(["-m", "aigeo", "summary"])
    print("\nDONE: live evaluation suite finished. See outputs/summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
