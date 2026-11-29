"""LLM provider abstraction: Scripted, Replay, and DeepSeek (OpenAI-compatible)."""

from __future__ import annotations

import base64
import json
import os
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

from aigeo.agent.trace import load_trace
from aigeo.agent.types import (
    AssistantMessage,
    Context,
    ImageContent,
    TextContent,
    ToolCall,
    ToolResultMessage,
    Usage,
    UserMessage,
)


class LLMProvider(Protocol):
    """Unified completion interface modeled after pi-ai."""

    def complete(self, model: str, ctx: Context) -> AssistantMessage:
        """Produce the next AssistantMessage given the current Context."""
        ...


def _encode_image_data_url(block: ImageContent) -> str:
    raw = Path(block.path).read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{block.mime_type};base64,{b64}"


def convert_to_llm(ctx: Context) -> list[dict[str, Any]]:
    """Convert internal Pi-style Context messages into OpenAI chat-completions message dicts."""
    out: list[dict[str, Any]] = []
    if ctx.system_prompt:
        out.append({"role": "system", "content": ctx.system_prompt})

    for msg in ctx.messages:
        if isinstance(msg, UserMessage):
            has_image = any(isinstance(c, ImageContent) for c in msg.content)
            if not has_image:
                text = "\n".join(c.text for c in msg.content if isinstance(c, TextContent))
                out.append({"role": "user", "content": text})
            else:
                parts: list[dict[str, Any]] = []
                for c in msg.content:
                    if isinstance(c, TextContent):
                        parts.append({"type": "text", "text": c.text})
                    elif isinstance(c, ImageContent):
                        parts.append(
                            {
                                "type": "image_url",
                                "image_url": {"url": _encode_image_data_url(c)},
                            }
                        )
                out.append({"role": "user", "content": parts})
        elif isinstance(msg, AssistantMessage):
            entry: dict[str, Any] = {"role": "assistant", "content": msg.text or ""}
            if msg.reasoning_content is not None:
                entry["reasoning_content"] = msg.reasoning_content
            if msg.tool_calls:
                entry["tool_calls"] = [
                    {
                        "id": tc.call_id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                        },
                    }
                    for tc in msg.tool_calls
                ]
            out.append(entry)
        elif isinstance(msg, ToolResultMessage):
            out.append(
                {
                    "role": "tool",
                    "tool_call_id": msg.call_id,
                    "content": msg.referenced_content(),
                }
            )
    return out


class ScriptedProvider:
    """Deterministic scripted provider for unit tests and offline agent runs."""

    def __init__(self, responses: Sequence[AssistantMessage]) -> None:
        self._responses = list(responses)
        self._cursor = 0

    def complete(self, model: str, ctx: Context) -> AssistantMessage:
        if self._cursor >= len(self._responses):
            raise RuntimeError("ScriptedProvider ran out of scripted responses.")
        resp = self._responses[self._cursor]
        self._cursor += 1
        return resp


class ReplayProvider:
    """Replays assistant turns from trace.jsonl while agent_loop re-executes tools locally."""

    def __init__(self, trace_path: Path | str) -> None:
        events = load_trace(trace_path)
        self._responses: list[AssistantMessage] = []
        self.expected_details_hashes: dict[str, str] = {}
        self.recorded_tool_errors: dict[str, bool] = {}
        self.recorded_vision_outputs: list[dict[str, Any]] = []

        for ev in events:
            ev_type = ev.get("type")
            payload = ev.get("payload", {})
            if ev_type == "message_end" and payload.get("role") == "assistant":
                self._responses.append(AssistantMessage.from_dict(payload))
            elif ev_type == "tool_execution_end":
                cid = str(payload["call_id"])
                if "details_hash" in payload:
                    self.expected_details_hashes[cid] = str(payload["details_hash"])
                self.recorded_tool_errors[cid] = bool(payload.get("is_error", False))
                if payload.get("tool_name") == "visual_check" and isinstance(
                    payload.get("details"), dict
                ):
                    self.recorded_vision_outputs.append(dict(payload["details"]))

        self._cursor = 0

    def complete(self, model: str, ctx: Context) -> AssistantMessage:
        if self._cursor >= len(self._responses):
            raise RuntimeError("ReplayProvider ran out of recorded assistant turns.")
        resp = self._responses[self._cursor]
        self._cursor += 1
        return resp


def _read_env_key(key_name: str, dotenv_path: Path | str = ".env") -> str | None:
    """Read a non-empty key from os.environ or .env in the current working directory."""
    val = os.environ.get(key_name)
    if val is not None and val.strip():
        return val.strip()

    p = Path(dotenv_path)
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            k, v = stripped.split("=", 1)
            if k.strip() == key_name:
                cleaned = v.strip().strip('"').strip("'")
                if cleaned:
                    return cleaned
    return None


def has_api_key(key_name: str = "DEEPSEEK_API_KEY") -> bool:
    """Return True iff key_name is present and non-empty in env or .env."""
    return bool(_read_env_key(key_name))


class DeepSeekProvider:
    """OpenAI-compatible DeepSeek provider reading DEEPSEEK_API_KEY from env or .env."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        thinking: bool = False,
    ) -> None:
        self.api_key = api_key or _read_env_key("DEEPSEEK_API_KEY")
        if not self.api_key:
            raise RuntimeError("DEEPSEEK_API_KEY not found in environment or .env file.")
        self.base_url = (
            base_url or _read_env_key("DEEPSEEK_BASE_URL") or "https://api.deepseek.com/v1"
        )
        self.thinking = thinking

        from openai import OpenAI

        self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)

    def complete(self, model: str, ctx: Context) -> AssistantMessage:
        messages = convert_to_llm(ctx)
        tools = [t.to_openai_schema() for t in ctx.tools] if ctx.tools else None

        kwargs: dict[str, Any] = {"model": model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
        if self.thinking:
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}

        t0 = time.perf_counter()
        resp = self._client.chat.completions.create(**kwargs)
        latency_ms = (time.perf_counter() - t0) * 1000.0

        choice = resp.choices[0]
        msg = choice.message
        raw_tcs = getattr(msg, "tool_calls", None) or []
        parsed_tcs: list[ToolCall] = []
        for tc in raw_tcs:
            raw_args = tc.function.arguments or "{}"
            try:
                parsed = json.loads(raw_args)
            except json.JSONDecodeError:
                parsed = {"__raw_invalid_json__": raw_args}
            if not isinstance(parsed, dict):
                parsed = {"__raw_invalid_json__": raw_args}
            parsed_tcs.append(ToolCall(call_id=tc.id, name=tc.function.name, arguments=parsed))

        usage_obj = getattr(resp, "usage", None)
        usage = Usage(
            input_tokens=int(getattr(usage_obj, "prompt_tokens", 0) or 0),
            output_tokens=int(getattr(usage_obj, "completion_tokens", 0) or 0),
            total_tokens=int(getattr(usage_obj, "total_tokens", 0) or 0),
        )
        raw_rc = getattr(msg, "reasoning_content", None)
        return AssistantMessage(
            text=msg.content or "",
            tool_calls=tuple(parsed_tcs),
            usage=usage,
            stop_reason=str(choice.finish_reason or "stop"),
            model=str(getattr(resp, "model", model) or model),
            thinking=self.thinking,
            latency_ms=latency_ms,
            reasoning_content=str(raw_rc) if raw_rc is not None else None,
        )
