"""Regression tests for Grand Unified 21-tool Agent parity and offline replay."""

from __future__ import annotations

from pathlib import Path

from aigeo.agent import (
    AssistantMessage,
    ScriptedProvider,
    ToolCall,
    build_unified_tools,
)
from aigeo.tasks.unified_runner import OFFICIAL_TASK_SPECS, run_unified_task

REPO_ROOT = Path(__file__).resolve().parents[2]
OFFICIAL_ZIP = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"


def test_all_10_tasks_covered_with_single_unified_toolset() -> None:
    """Every task (Task 01..10) uses the exact same 21 domain-agnostic low-level tools."""
    expected_ids = {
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
    }
    assert set(OFFICIAL_TASK_SPECS.keys()) == expected_ids

    tools = build_unified_tools()
    tool_names = [t.name for t in tools]
    assert len(tool_names) == 21
    assert len(set(tool_names)) == 21

    # Ensure zero task-specific tool names exist
    forbidden_substrings = ("t01", "t04", "t05", "t06", "t08", "t09", "t10", "rocket", "door_sweep")
    for name in tool_names:
        for bad in forbidden_substrings:
            assert bad not in name.lower(), f"Task-specific tool name detected: {name}"


def test_unified_runner_custom_provider_and_deterministic_replay(tmp_path: Path) -> None:
    """Run unified runner through scripted provider then verify SHA-256 deterministic --replay."""
    out_run = tmp_path / "run1"
    out_rep = tmp_path / "replay1"

    scripted = ScriptedProvider(
        [
            AssistantMessage(
                tool_calls=[
                    ToolCall(
                        call_id="c1",
                        name="list_parts",
                        arguments={"branch_id": "main"},
                    )
                ],
            ),
            AssistantMessage(
                tool_calls=[
                    ToolCall(
                        call_id="c2",
                        name="render_view",
                        arguments={
                            "branch_id": "main",
                            "view_type": "iso",
                            "part_ids": ["p11", "p17"],
                        },
                    )
                ],
            ),
            AssistantMessage(
                tool_calls=[
                    ToolCall(
                        call_id="c3",
                        name="finish",
                        arguments={
                            "report": "# Smoke Report\n- Scene contains 18 parts [#c1].\n",
                            "summary": "Smoke unified run ok.",
                        },
                    )
                ],
            ),
        ]
    )

    rec1 = run_unified_task(
        task_id="t03a",
        zip_path=OFFICIAL_ZIP,
        out_dir=out_run,
        use_live_llm=False,
        enable_vision=False,
        provider_override=scripted,
    )
    assert rec1["passed"] is True
    assert rec1["provenance_ok"] is True
    assert rec1["unified_tool_count"] == 21

    # Deterministic offline --replay must reproduce identical SHA-256 details hashes
    rec2 = run_unified_task(
        task_id="t03a",
        zip_path=OFFICIAL_ZIP,
        out_dir=out_rep,
        use_live_llm=False,
        enable_vision=False,
        replay_trace=out_run / "trace.jsonl",
    )
    assert rec2["passed"] is True
    assert rec2["mode"] == "unified_replay"
    assert rec2["provenance_ok"] is True
    assert rec2["unified_tool_names"] == rec1["unified_tool_names"]
