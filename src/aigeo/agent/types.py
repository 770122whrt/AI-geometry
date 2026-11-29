"""Pi-style message, content block, tool, context, and event data structures."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel


@dataclass(frozen=True)
class TextContent:
    """Plain text content block."""

    text: str
    type: Literal["text"] = "text"

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "text": self.text}


@dataclass(frozen=True)
class ImageContent:
    """Image content block (used ONLY inside visual_check's isolated call)."""

    path: str
    mime_type: str = "image/png"
    type: Literal["image"] = "image"

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "path": self.path, "mime_type": self.mime_type}


ContentBlock = TextContent | ImageContent


@dataclass(frozen=True)
class ToolCall:
    """Single tool invocation requested by an assistant turn."""

    call_id: str
    name: str
    arguments: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"call_id": self.call_id, "name": self.name, "arguments": self.arguments}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ToolCall:
        return cls(
            call_id=str(data["call_id"]),
            name=str(data["name"]),
            arguments=dict(data.get("arguments", {})),
        )


@dataclass(frozen=True)
class Usage:
    """Token accounting recorded on every LLM call."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Usage:
        return cls(
            input_tokens=int(data.get("input_tokens", 0)),
            output_tokens=int(data.get("output_tokens", 0)),
            total_tokens=int(data.get("total_tokens", 0)),
        )


@dataclass(frozen=True)
class UserMessage:
    """User message containing one or more content blocks."""

    content: tuple[ContentBlock, ...]
    role: Literal["user"] = "user"

    @classmethod
    def from_text(cls, text: str) -> UserMessage:
        return cls(content=(TextContent(text=text),))

    def to_dict(self) -> dict[str, Any]:
        return {"role": self.role, "content": [c.to_dict() for c in self.content]}


@dataclass(frozen=True)
class AssistantMessage:
    """Assistant turn output (text + tool calls + model/usage telemetry)."""

    text: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    usage: Usage = field(default_factory=Usage)
    stop_reason: str = "stop"
    model: str = "unknown"
    thinking: bool = False
    latency_ms: float = 0.0
    reasoning_content: str | None = None
    role: Literal["assistant"] = "assistant"

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "role": self.role,
            "text": self.text,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
            "usage": self.usage.to_dict(),
            "stop_reason": self.stop_reason,
            "model": self.model,
            "thinking": self.thinking,
            "latency_ms": round(self.latency_ms, 2),
        }
        if self.reasoning_content is not None:
            out["reasoning_content"] = self.reasoning_content
        return out

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AssistantMessage:
        raw_rc = data.get("reasoning_content")
        return cls(
            text=str(data.get("text", "")),
            tool_calls=tuple(ToolCall.from_dict(tc) for tc in data.get("tool_calls", [])),
            usage=Usage.from_dict(data.get("usage", {})),
            stop_reason=str(data.get("stop_reason", "stop")),
            model=str(data.get("model", "unknown")),
            thinking=bool(data.get("thinking", False)),
            latency_ms=float(data.get("latency_ms", 0.0)),
            reasoning_content=str(raw_rc) if raw_rc is not None else None,
        )


@dataclass(frozen=True)
class ToolResultMessage:
    """Pi dual-channel tool result: concise content for LLM, exact details for report/replay."""

    call_id: str
    tool_name: str
    content: str
    details: dict[str, Any] = field(default_factory=dict)
    is_error: bool = False
    role: Literal["toolResult"] = "toolResult"

    def referenced_content(self) -> str:
        """Keep the call ID on its own line in the model's context."""
        header = f"[#{self.call_id}]"
        if self.content == header or self.content.startswith(header + "\n"):
            return self.content
        error = "[ERROR] " if self.is_error else ""
        return f"{header}\n{error}{self.content}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "call_id": self.call_id,
            "tool_name": self.tool_name,
            "content": self.content,
            "details": self.details,
            "is_error": self.is_error,
        }


Message = UserMessage | AssistantMessage | ToolResultMessage


@dataclass(frozen=True)
class ToolOutput:
    """Dual-channel return value of an AgentTool.execute call."""

    content: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AgentTool:
    """Declarative tool definition using pydantic for both JSON Schema and argument validation."""

    name: str
    label: str
    description: str
    params: type[BaseModel]
    execute: Callable[[Any, Any], ToolOutput]
    mutates: bool = False

    def to_openai_schema(self) -> dict[str, Any]:
        """Export OpenAI-compatible function tool schema from pydantic params model."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.params.model_json_schema(),
            },
        }


@dataclass
class Context:
    """Serializable conversation state passed into the LLM provider."""

    system_prompt: str
    messages: list[Message]
    tools: list[AgentTool]


EventType = Literal[
    "agent_start",
    "turn_start",
    "message_end",
    "tool_execution_start",
    "tool_execution_end",
    "turn_end",
    "agent_end",
]


@dataclass(frozen=True)
class AgentEvent:
    """Single structured lifecycle event emitted by agent_loop (Pi event names)."""

    type: EventType
    timestamp: float
    turn: int
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "timestamp": round(self.timestamp, 6),
            "turn": self.turn,
            "payload": self.payload,
        }
