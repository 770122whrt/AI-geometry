"""Pi-style core knowledge base loader and on-demand playbook skill tool (`read_kb`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from aigeo.agent.types import AgentTool, ToolOutput

_KB_DIR = Path(__file__).resolve().parent / "kb"
_CORE_PATH = _KB_DIR / "core.md"
_PLAYBOOKS_DIR = _KB_DIR / "playbooks"


def load_core_kb() -> str:
    """Load the concise core knowledge base text embedded in the system prompt."""
    return _CORE_PATH.read_text(encoding="utf-8").strip()


def _extract_summary(md_text: str) -> str:
    """Extract a 1-line summary from the first non-empty heading or line of a playbook."""
    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        return line.lstrip("#").strip()
    return ""


def list_playbooks() -> list[tuple[str, str]]:
    """Return sorted (name, one_line_summary) pairs for all on-demand playbooks."""
    if not _PLAYBOOKS_DIR.exists():
        return []
    items: list[tuple[str, str]] = []
    for path in sorted(_PLAYBOOKS_DIR.glob("*.md")):
        summary = _extract_summary(path.read_text(encoding="utf-8"))
        items.append((path.stem, summary))
    return items


def _normalize_playbook_name(name: str) -> str:
    """Validate and normalize a playbook identifier without allowing path traversal."""
    clean = name.strip()
    if clean.endswith(".md"):
        clean = clean[:-3]
    if not clean or "/" in clean or "\\" in clean or ".." in clean:
        raise ValueError(f"Invalid playbook name: {name!r}")
    return clean


def read_playbook(name: str) -> str:
    """Read full text of a named on-demand playbook from agent/kb/playbooks/."""
    clean = _normalize_playbook_name(name)
    path = _PLAYBOOKS_DIR / f"{clean}.md"
    if not path.is_file():
        available = [n for n, _ in list_playbooks()]
        raise FileNotFoundError(
            f"Unknown playbook {name!r}. Available playbooks: {', '.join(available)}"
        )
    return path.read_text(encoding="utf-8").strip()


def build_system_prompt(task_instruction: str = "") -> str:
    """Build compact Pi-style system prompt (< 1000 tokens): core KB + 1-line playbook catalog."""
    parts = [load_core_kb()]

    playbooks = list_playbooks()
    if playbooks:
        catalog_lines = [
            "## On-Demand Playbooks (`read_kb(name)`)",
            "Load only what the current task needs:",
        ]
        for name, summary in playbooks:
            catalog_lines.append(f"- `{name}`: {summary}")
        parts.append("\n".join(catalog_lines))

    if task_instruction.strip():
        parts.append(f"## Task\n{task_instruction.strip()}")

    return "\n\n".join(parts)


class ReadKbParams(BaseModel):
    """Parameters for the Pi on-demand skill/playbook loader tool."""

    name: str = Field(
        ...,
        min_length=1,
        description=(
            "Playbook name from the system catalog (e.g. 'identify', 'rules_04_05', 'repair_05')."
        ),
    )


def _execute_read_kb(params: ReadKbParams, _session: Any) -> ToolOutput:
    clean = _normalize_playbook_name(params.name)
    text = read_playbook(clean)
    return ToolOutput(
        content=text,
        details={"name": clean, "char_count": len(text)},
    )


def make_read_kb_tool() -> AgentTool:
    """Create the Pi-style on-demand playbook loader tool `read_kb(name)`."""
    return AgentTool(
        name="read_kb",
        label="Read KB Playbook",
        description=(
            "Load an on-demand playbook by name from the catalog in the system prompt "
            "(e.g. 'identify', 'rules_04_05', 'repair_05')."
        ),
        params=ReadKbParams,
        execute=_execute_read_kb,
        mutates=False,
    )
