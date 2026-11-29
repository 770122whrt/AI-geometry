"""Unit tests for provenance precision/negatives, live loop guards, and rule rounding."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel, Field

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    ScriptedProvider,
    ToolCall,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    make_finish_tool,
)
from aigeo.kernel import VOL_EPS
from aigeo.spatial_map.rules import RuleCheckResult
from aigeo.tasks.report import (
    make_finish_provenance_validator,
    verify_report_provenance,
    verify_report_provenance_from_details,
)


def test_provenance_precision_negatives_headings_and_multiref() -> None:
    """Verify signed decimals, precision-adaptive tolerance, heading exemption, and multi-ref."""
    details = {
        "call_1": {"val": 4.188782, "neg": -0.5000, "eps": 1e-7},
        "call.2:abc": {"dist": 1.196215},
    }

    # Headings, numbered sub-lists, 2-dp LLM rounding, multi-ref, and exact negative match PASS
    good_md = (
        "## 1.1 结论汇总\n"
        "2.1 测量明细（v1.0）：\n"
        "- 体积 4.188782 m³，偏移 -0.5000 m，阈值 0.0000001 m³，"
        "距离 1.20 m [#call_1, #call.2:abc]\n"
    )
    res = verify_report_provenance_from_details(good_md, details)
    assert res["checked_refs"] == 2
    assert res["checked_numbers"] == 4

    # 5-decimal drift MUST fail (4.18879 vs 4.188782 -> diff 8e-6 > 5e-6)
    with pytest.raises(ValueError):
        verify_report_provenance_from_details("体积 4.18879 m³ [#call_1]", details)

    # Negative sign mismatch MUST fail (+0.5000 vs -0.5000)
    with pytest.raises(ValueError):
        verify_report_provenance_from_details("偏移 0.5000 m [#call_1]", details)

    # Opposite negative sign mismatch MUST fail (-1.1962 vs +1.196215)
    with pytest.raises(ValueError):
        verify_report_provenance_from_details("距离 -1.1962 m [#call.2:abc]", details)

    # Tiny threshold rounded to 0.0 MUST fail against 0.0000001
    with pytest.raises(ValueError):
        verify_report_provenance_from_details("阈值 0.0000001 m³ [#c0]", {"c0": {"eps": 0.0}})


def test_rule_check_result_preserves_vol_eps() -> None:
    """RuleCheckResult.to_dict must not round VOL_EPS (1e-7) down to 0.0."""
    r = RuleCheckResult(
        rule="wall_penetration",
        status="pass",
        value=0.0,
        threshold=VOL_EPS,
        margin=VOL_EPS,
        unit="m3",
        offenders=(),
        why="ok",
    )
    d = r.to_dict()
    assert d["threshold"] == pytest.approx(1e-7, abs=1e-12)
    assert d["threshold"] != 0.0


class _ValParams(BaseModel):
    x: float = Field(..., gt=0.0)


def test_agent_loop_plain_text_nudge_and_in_loop_provenance_retry(tmp_path: Path) -> None:
    """Live LLM stopping with plain text OR failing finish provenance self-corrects in loop."""
    tool = AgentTool(
        name="measure",
        label="Measure",
        description="Return x",
        params=_ValParams,
        execute=lambda p, _s: ToolOutput(content=f"x={p.x:.4f}", details={"x": p.x}),
    )
    scripted = ScriptedProvider(
        [
            # Turn 1: call measure
            AssistantMessage(
                tool_calls=(ToolCall(call_id="call_a", name="measure", arguments={"x": 0.47}),),
                model="mock-live",
            ),
            # Turn 2: LLM forgets to call finish and replies in plain text -> nudged
            AssistantMessage(text="The measured distance is 0.47 m.", tool_calls=(), model="mock"),
            # Turn 3: LLM calls finish without [#call_a] -> rejected by validate_finish
            AssistantMessage(
                tool_calls=(
                    ToolCall(
                        call_id="call_b",
                        name="finish",
                        arguments={"report": "Distance is 0.4700 m.", "summary": "bad"},
                    ),
                ),
                model="mock-live",
            ),
            # Turn 4: LLM fixes citation and calls finish alone -> accepted!
            AssistantMessage(
                tool_calls=(
                    ToolCall(
                        call_id="call_c",
                        name="finish",
                        arguments={"report": "Distance is 0.4700 m [#call_a].", "summary": "ok"},
                    ),
                ),
                model="mock-live",
            ),
        ]
    )
    trace_path = tmp_path / "trace.jsonl"
    writer = TraceWriter(trace_path)
    ctx = Context(
        system_prompt="Measure and finish.",
        messages=[UserMessage.from_text("Measure 0.47.")],
        tools=[tool, make_finish_tool()],
    )
    res = agent_loop(
        ctx,
        scripted,
        {},
        model="mock-live",
        max_turns=6,
        emit=writer.emit,
        validate_finish=make_finish_provenance_validator(),
    )
    assert res.finished is True
    assert res.turns == 4
    assert res.tool_names_by_call_id["call_a"] == "measure"
    assert verify_report_provenance(res.finish_report or "", trace_path)["checked_numbers"] == 1
