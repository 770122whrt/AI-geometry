"""Pi-inspired minimal Agent runtime: types, LLM providers, tool loop, and JSONL trace."""

from aigeo.agent.kb_loader import (
    build_system_prompt,
    list_playbooks,
    load_core_kb,
    make_read_kb_tool,
    read_playbook,
)
from aigeo.agent.llm import (
    DeepSeekProvider,
    LLMProvider,
    ReplayProvider,
    ScriptedProvider,
    convert_to_llm,
    has_api_key,
)
from aigeo.agent.loop import AgentRunResult, ReplayMismatchError, agent_loop, transform_context
from aigeo.agent.tools import FinishParams, RoomSession, make_finish_tool, make_room_rule_tools
from aigeo.agent.trace import TraceWriter, details_hash, load_trace
from aigeo.agent.types import (
    AgentEvent,
    AgentTool,
    AssistantMessage,
    ContentBlock,
    Context,
    ImageContent,
    Message,
    TextContent,
    ToolCall,
    ToolOutput,
    ToolResultMessage,
    Usage,
    UserMessage,
)
from aigeo.agent.unified import UnifiedGeoSession, build_unified_tools
from aigeo.agent.vision import make_vision_tools, visual_check_claims

__all__ = [
    "AgentEvent",
    "AgentRunResult",
    "AgentTool",
    "AssistantMessage",
    "ContentBlock",
    "Context",
    "DeepSeekProvider",
    "FinishParams",
    "ImageContent",
    "LLMProvider",
    "Message",
    "ReplayMismatchError",
    "ReplayProvider",
    "RoomSession",
    "ScriptedProvider",
    "TextContent",
    "ToolCall",
    "ToolOutput",
    "ToolResultMessage",
    "TraceWriter",
    "UnifiedGeoSession",
    "Usage",
    "UserMessage",
    "agent_loop",
    "build_system_prompt",
    "build_unified_tools",
    "convert_to_llm",
    "details_hash",
    "has_api_key",
    "list_playbooks",
    "load_core_kb",
    "load_trace",
    "make_finish_tool",
    "make_read_kb_tool",
    "make_room_rule_tools",
    "make_vision_tools",
    "read_playbook",
    "transform_context",
    "visual_check_claims",
]
