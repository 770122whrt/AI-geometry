"""Pi-style agent loop: LLM -> tools -> error recovery -> isolated finish -> JSONL events."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

from pydantic import ValidationError

from aigeo.agent.llm import LLMProvider
from aigeo.agent.trace import details_hash
from aigeo.agent.types import (
    AgentEvent,
    AgentTool,
    Context,
    Message,
    ToolResultMessage,
    UserMessage,
)


class ReplayMismatchError(RuntimeError):
    """Raised during --replay when re-executed tool details differ from recorded trace."""


@dataclass(frozen=True)
class AgentRunResult:
    """Outcome summary of an agent_loop execution."""

    finished: bool
    turns: int
    finish_report: str | None
    finish_summary: str | None
    tool_details_by_call_id: dict[str, dict[str, Any]]
    stop_reason: str
    tool_names_by_call_id: dict[str, str] = field(default_factory=dict)


def _numeric_details_summary(details: dict[str, Any], max_chars: int) -> str:
    """Pack structured numbers into the reserved context budget, shallow fields first."""
    pending: deque[tuple[str, Any]] = deque(details.items())
    entries: list[str] = []
    remaining = max_chars
    while pending and remaining > 0:
        path, value = pending.popleft()
        if isinstance(value, dict):
            pending.extend((f"{path}.{key}", item) for key, item in value.items())
            continue
        if isinstance(value, (list, tuple)) and not (
            0 < len(value) <= 6 and all(type(x) in (int, float) for x in value)
        ):
            pending.extend(
                (f"{path}[{index}]", item)
                for index, item in enumerate(value[:max_chars])
                if isinstance(item, (dict, list, tuple)) or type(item) in (int, float)
            )
            continue
        if type(value) in (int, float, list, tuple):
            entry = f"{path}={value}"
            if len(entry) + 2 <= remaining:
                entries.append(entry)
                remaining -= len(entry) + 2
    return ", ".join(entries)


def transform_context(
    messages: list[Message],
    *,
    max_tool_chars: int = 8000,
) -> list[Message]:
    """Trim overly long historical tool results before sending to LLM (Pi transformContext hook).

    Pins call IDs and keeps structured numeric evidence for older shortened results.
    The most recent two messages keep their complete bodies.
    """
    trimmed: list[Message] = []
    cutoff = len(messages) - 2
    for idx, msg in enumerate(messages):
        if not isinstance(msg, ToolResultMessage):
            trimmed.append(msg)
            continue
        content = msg.referenced_content()
        if idx < cutoff and len(content) > max_tool_chars:
            header, _, body = content.partition("\n")
            marker = "\n...[truncated]"
            budget = max(0, max_tool_chars - len(header) - len(marker) - 2)
            numeric = _numeric_details_summary(msg.details, max(0, budget // 2 - 9))
            summary = f"Metrics: {numeric}\n" if numeric else ""
            preview = body[: max(0, budget - len(summary))].rstrip()
            content = f"{header}\n{summary}{preview}{marker}"
        trimmed.append(replace(msg, content=content))
    return trimmed


def _execute_single_tool(
    tool_map: dict[str, AgentTool],
    call_id: str,
    tool_name: str,
    arguments: dict[str, Any],
    session: Any,
    *,
    finish_with_siblings: bool,
) -> ToolResultMessage:
    """Validate arguments via pydantic and run tool; wrap errors as is_error=True."""
    if tool_name == "finish" and finish_with_siblings:
        return ToolResultMessage(
            call_id=call_id,
            tool_name=tool_name,
            content=(
                "Error: `finish` cannot be combined with other tool calls in the same turn. "
                "Next step: inspect the results of the other tool calls, then call `finish` alone."
            ),
            details={"error": "finish_not_alone"},
            is_error=True,
        )

    tool = tool_map.get(tool_name)
    if tool is None:
        avail = ", ".join(sorted(tool_map.keys()))
        return ToolResultMessage(
            call_id=call_id,
            tool_name=tool_name,
            content=f"Error: unknown tool '{tool_name}'. Next step: choose one of [{avail}].",
            details={"error": "unknown_tool", "available": sorted(tool_map.keys())},
            is_error=True,
        )

    if not isinstance(arguments, dict) or "__raw_invalid_json__" in arguments:
        return ToolResultMessage(
            call_id=call_id,
            tool_name=tool_name,
            content=(
                "Error: tool arguments were not a valid JSON object. "
                "Next step: re-send a valid JSON object matching the tool parameter schema."
            ),
            details={"error": "invalid_json"},
            is_error=True,
        )

    try:
        validated = tool.params.model_validate(arguments)
    except ValidationError as exc:
        return ToolResultMessage(
            call_id=call_id,
            tool_name=tool_name,
            content=(
                f"Error: invalid parameters for '{tool_name}': {exc}. "
                "Next step: fix the field types/values according to the tool schema and retry."
            ),
            details={"error": "validation_error", "errors": exc.errors()},
            is_error=True,
        )

    try:
        out = tool.execute(validated, session)
    except Exception as exc:  # noqa: BLE001 — boundary catches tool runtime errors for LLM recovery
        return ToolResultMessage(
            call_id=call_id,
            tool_name=tool_name,
            content=(
                f"Error executing '{tool_name}': {type(exc).__name__}: {exc}. "
                "Next step: inspect the error message, adjust inputs or state, and retry."
            ),
            details={"error": type(exc).__name__, "message": str(exc)},
            is_error=True,
        )

    return ToolResultMessage(
        call_id=call_id,
        tool_name=tool_name,
        content=out.content,
        details=out.details,
        is_error=False,
    )


def agent_loop(
    ctx: Context,
    provider: LLMProvider,
    session: Any,
    *,
    model: str = "scripted",
    max_turns: int = 20,
    emit: Callable[[AgentEvent], None] | None = None,
    verify_replay_hashes: dict[str, str] | None = None,
    max_plain_text_nudges: int = 2,
    validate_finish: Callable[[str, dict[str, dict[str, Any]]], str | None] | None = None,
) -> AgentRunResult:
    """Run the Pi-style LLM/tool loop until `finish` is called alone or max_turns is reached."""
    subscribers: list[Callable[[AgentEvent], None]] = [emit] if emit is not None else []
    tool_map = {t.name: t for t in ctx.tools}
    tool_details_by_call_id: dict[str, dict[str, Any]] = {}
    tool_names_by_call_id: dict[str, str] = {}

    def _publish(ev_type: Any, turn: int, payload: dict[str, Any]) -> None:
        ev = AgentEvent(type=ev_type, timestamp=time.time(), turn=turn, payload=payload)
        for cb in subscribers:
            cb(ev)

    _publish(
        "agent_start",
        0,
        {
            "model": model,
            "system_prompt": ctx.system_prompt,
            "tools": [t.name for t in ctx.tools],
            "max_turns": max_turns,
            "initial_messages": [m.to_dict() for m in ctx.messages],
        },
    )

    finished = False
    finish_report: str | None = None
    finish_summary: str | None = None
    final_stop = "max_turns"
    turns_run = 0
    plain_text_nudges_used = 0

    for turn in range(1, max_turns + 1):
        turns_run = turn
        _publish("turn_start", turn, {"turn": turn})

        eff_ctx = Context(
            system_prompt=ctx.system_prompt,
            messages=transform_context(ctx.messages),
            tools=ctx.tools,
        )
        assistant_msg = provider.complete(model, eff_ctx)
        ctx.messages.append(assistant_msg)
        _publish("message_end", turn, assistant_msg.to_dict())

        tcs = assistant_msg.tool_calls
        if not tcs:
            if (
                "finish" in tool_map
                and plain_text_nudges_used < max_plain_text_nudges
                and turn < max_turns
            ):
                plain_text_nudges_used += 1
                nudge = UserMessage.from_text(
                    "You replied with plain text without calling `finish`. "
                    "Submit your final Markdown report by calling the `finish` tool alone "
                    "(ensure every measured decimal cites its tool [#call_id])."
                )
                ctx.messages.append(nudge)
                _publish(
                    "turn_end",
                    turn,
                    {
                        "turn": turn,
                        "tool_call_count": 0,
                        "finished": False,
                        "nudged_for_finish": True,
                    },
                )
                continue
            final_stop = assistant_msg.stop_reason or "no_tool_calls"
            _publish("turn_end", turn, {"turn": turn, "tool_call_count": 0, "finished": False})
            break

        has_mutating = any(tool_map[tc.name].mutates for tc in tcs if tc.name in tool_map)
        exec_mode = "sequential" if has_mutating else "parallel_or_sequential"
        finish_with_siblings = len(tcs) > 1 and any(tc.name == "finish" for tc in tcs)

        for tc in tcs:
            mutates = tool_map[tc.name].mutates if tc.name in tool_map else False
            _publish(
                "tool_execution_start",
                turn,
                {
                    "call_id": tc.call_id,
                    "tool_name": tc.name,
                    "arguments": tc.arguments,
                    "mutates": mutates,
                    "execution_mode": exec_mode,
                },
            )
            result = _execute_single_tool(
                tool_map,
                tc.call_id,
                tc.name,
                tc.arguments,
                session,
                finish_with_siblings=finish_with_siblings,
            )

            # Optional in-loop finish provenance validation so live LLMs can self-correct.
            if (
                tc.name == "finish"
                and not finish_with_siblings
                and not result.is_error
                and validate_finish is not None
            ):
                candidate_report = str(result.details.get("report", ""))
                err_msg = validate_finish(candidate_report, tool_details_by_call_id)
                if err_msg is not None:
                    avail_cids = ", ".join(
                        f"[#{cid}]({tname})" for cid, tname in tool_names_by_call_id.items()
                    )
                    result = ToolResultMessage(
                        call_id=tc.call_id,
                        tool_name=tc.name,
                        content=(
                            f"Error: report provenance check failed: {err_msg}\n"
                            f"Valid prior call_ids: {avail_cids}\n"
                            "Next step: cite exact [#call_id] values from the valid list above "
                            "(matching the tool output numbers), then call `finish` alone again."
                        ),
                        details={"error": "provenance_error", "message": err_msg},
                        is_error=True,
                    )

            d_hash = details_hash(result.details)

            if (
                verify_replay_hashes is not None
                and tc.call_id in verify_replay_hashes
                and tc.name not in ("visual_check", "visual_check_v1")
            ):
                expected = verify_replay_hashes[tc.call_id]
                if d_hash != expected:
                    raise ReplayMismatchError(
                        f"Replay details_hash mismatch for {tc.call_id} ({tc.name}): "
                        f"expected {expected}, got {d_hash}"
                    )

            ctx.messages.append(result)
            if not result.is_error:
                tool_details_by_call_id[tc.call_id] = result.details
                tool_names_by_call_id[tc.call_id] = result.tool_name
            _publish(
                "tool_execution_end",
                turn,
                {
                    "call_id": result.call_id,
                    "tool_name": result.tool_name,
                    "content": result.content,
                    "details": result.details,
                    "details_hash": d_hash,
                    "is_error": result.is_error,
                },
            )

            if tc.name == "finish" and not finish_with_siblings and not result.is_error:
                finished = True
                finish_report = str(result.details.get("report", ""))
                finish_summary = str(result.details.get("summary", ""))
                final_stop = "finish"

        _publish(
            "turn_end", turn, {"turn": turn, "tool_call_count": len(tcs), "finished": finished}
        )
        if finished:
            break

    _publish(
        "agent_end",
        turns_run,
        {
            "finished": finished,
            "turns": turns_run,
            "stop_reason": final_stop,
            "finish_summary": finish_summary,
        },
    )

    return AgentRunResult(
        finished=finished,
        turns=turns_run,
        finish_report=finish_report,
        finish_summary=finish_summary,
        tool_details_by_call_id=tool_details_by_call_id,
        stop_reason=final_stop,
        tool_names_by_call_id=tool_names_by_call_id,
    )
