"""Unit tests for Pi-style Agent loop: error recovery, isolated finish, and replay hashes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, Field

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    ReplayMismatchError,
    ReplayProvider,
    ScriptedProvider,
    ToolCall,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    load_trace,
    make_finish_tool,
)


class _MeasureDoorParams(BaseModel):
    position_index: int = Field(..., ge=1, le=3)


def _make_tools(multiplier: float = 1.0) -> list[AgentTool]:
    table = {1: 0.4700, 2: 1.3700, 3: 1.1962}

    def _exec_measure(params: _MeasureDoorParams, session: dict[str, Any]) -> ToolOutput:
        session["calls"] = session.get("calls", 0) + 1
        val = table[params.position_index] * multiplier
        return ToolOutput(
            content=f"position {params.position_index}: door_distance_m = {val:.4f}",
            details={"position_index": params.position_index, "door_distance_m": val},
        )

    return [
        AgentTool(
            name="measure_door",
            label="Measure Door",
            description="Measure door distance for position 1, 2, or 3",
            params=_MeasureDoorParams,
            execute=_exec_measure,
            mutates=False,
        ),
        make_finish_tool(),
    ]


def test_agent_loop_error_recovery_and_replay(tmp_path: Path) -> None:
    """D1-S6 #1 & #3: bad param -> is_error=True -> recovered -> replay hashes match."""
    trace_file = tmp_path / "trace.jsonl"
    writer = TraceWriter(trace_file)

    scripted = ScriptedProvider(
        [
            # Turn 1: valid call + intentional bad param (position_index=99)
            AssistantMessage(
                text="Measuring positions.",
                tool_calls=(
                    ToolCall(call_id="c1", name="measure_door", arguments={"position_index": 1}),
                    ToolCall(call_id="c2", name="measure_door", arguments={"position_index": 99}),
                ),
                model="scripted-d1",
            ),
            # Turn 2: recovered call with valid param (position_index=2)
            AssistantMessage(
                text="Retrying with valid position index 2.",
                tool_calls=(
                    ToolCall(call_id="c3", name="measure_door", arguments={"position_index": 2}),
                ),
                model="scripted-d1",
            ),
            # Turn 3: sole finish call
            AssistantMessage(
                text="Done.",
                tool_calls=(
                    ToolCall(
                        call_id="c4",
                        name="finish",
                        arguments={
                            "report": "Pos1=0.4700m [#c1], Pos2=1.3700m [#c3]",
                            "summary": "Measured pos1 and pos2",
                        },
                    ),
                ),
                model="scripted-d1",
            ),
        ]
    )

    session: dict[str, Any] = {}
    ctx = Context(
        system_prompt="You are a geometry agent.",
        messages=[UserMessage.from_text("Measure positions 1 and 2.")],
        tools=_make_tools(),
    )
    res = agent_loop(ctx, scripted, session, model="scripted-d1", emit=writer.emit)
    assert res.finished is True
    assert res.turns == 3
    assert session["calls"] == 2  # c1 and c3 ran; c2 failed validation

    events = load_trace(trace_file)
    types = [e["type"] for e in events]
    assert types[0] == "agent_start"
    assert types[-1] == "agent_end"
    assert "turn_start" in types
    assert "message_end" in types
    assert "tool_execution_start" in types
    assert "tool_execution_end" in types
    assert "turn_end" in types

    tool_ends = {
        e["payload"]["call_id"]: e["payload"] for e in events if e["type"] == "tool_execution_end"
    }
    assert tool_ends["c1"]["is_error"] is False
    assert tool_ends["c2"]["is_error"] is True
    assert tool_ends["c3"]["is_error"] is False
    assert tool_ends["c4"]["is_error"] is False

    # Replay: tools MUST re-execute locally and match recorded details_hash
    replay = ReplayProvider(trace_file)
    replay_session: dict[str, Any] = {}
    replay_ctx = Context(
        system_prompt="You are a geometry agent.",
        messages=[UserMessage.from_text("Measure positions 1 and 2.")],
        tools=_make_tools(multiplier=1.0),
    )
    replay_res = agent_loop(
        replay_ctx,
        replay,
        replay_session,
        model="scripted-d1",
        verify_replay_hashes=replay.expected_details_hashes,
    )
    assert replay_res.finished is True
    assert replay_session["calls"] == 2

    # Altering tool output MUST trigger ReplayMismatchError (proving local re-execution)
    replay_bad = ReplayProvider(trace_file)
    bad_ctx = Context(
        system_prompt="You are a geometry agent.",
        messages=[UserMessage.from_text("Measure positions 1 and 2.")],
        tools=_make_tools(multiplier=2.0),
    )
    with pytest.raises(ReplayMismatchError):
        agent_loop(
            bad_ctx,
            replay_bad,
            {},
            model="scripted-d1",
            verify_replay_hashes=replay_bad.expected_details_hashes,
        )


def test_agent_loop_finish_must_be_called_alone(tmp_path: Path) -> None:
    """D1-S6 #2: finish combined with another tool in same turn MUST NOT end the loop."""
    trace_file = tmp_path / "trace_finish.jsonl"
    writer = TraceWriter(trace_file)

    scripted = ScriptedProvider(
        [
            # Turn 1: finish paired with measure_door -> finish returns is_error, loop continues
            AssistantMessage(
                tool_calls=(
                    ToolCall(call_id="c1", name="measure_door", arguments={"position_index": 3}),
                    ToolCall(
                        call_id="c2",
                        name="finish",
                        arguments={"report": "premature finish"},
                    ),
                ),
                model="scripted-d1",
            ),
            # Turn 2: finish called alone -> loop ends cleanly
            AssistantMessage(
                tool_calls=(
                    ToolCall(
                        call_id="c3",
                        name="finish",
                        arguments={"report": "Pos3=1.1962m [#c1]"},
                    ),
                ),
                model="scripted-d1",
            ),
        ]
    )

    ctx = Context(
        system_prompt="You are a geometry agent.",
        messages=[UserMessage.from_text("Measure position 3.")],
        tools=_make_tools(),
    )
    res = agent_loop(ctx, scripted, {}, model="scripted-d1", emit=writer.emit)
    assert res.finished is True
    assert res.turns == 2
    assert res.finish_report == "Pos3=1.1962m [#c1]"

    events = load_trace(trace_file)
    tool_ends = {
        e["payload"]["call_id"]: e["payload"] for e in events if e["type"] == "tool_execution_end"
    }
    assert tool_ends["c1"]["is_error"] is False
    assert tool_ends["c2"]["is_error"] is True
    assert tool_ends["c3"]["is_error"] is False
