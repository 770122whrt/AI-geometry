"""JSONL trace subscriber, loader, and deterministic details hashing for replay verification."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from aigeo.agent.types import AgentEvent


def _canonicalize(obj: Any) -> Any:
    """Normalize floats and nested structures so replay hashes are stable across platforms."""
    if isinstance(obj, float):
        # Round to 9 decimals and collapse -0.0
        val = round(obj, 9)
        return 0.0 if val == 0.0 else val
    if isinstance(obj, dict):
        return {str(k): _canonicalize(v) for k, v in sorted(obj.items())}
    if isinstance(obj, (list, tuple)):
        return [_canonicalize(v) for v in obj]
    return obj


def details_hash(details: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest of a tool result's details payload."""
    canonical = json.dumps(_canonicalize(details), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class TraceWriter:
    """Event subscriber that appends AgentEvent records as JSON Lines to trace.jsonl."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Start a fresh trace file for each run
        self.path.write_text("", encoding="utf-8")
        self.events: list[AgentEvent] = []

    def emit(self, event: AgentEvent) -> None:
        """Append one event line immediately so partial runs are preserved."""
        self.events.append(event)
        line = json.dumps(event.to_dict(), ensure_ascii=False)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def load_trace(path: Path | str) -> list[dict[str, Any]]:
    """Read all JSONL events from a recorded trace file."""
    trace_path = Path(path)
    events: list[dict[str, Any]] = []
    for raw_line in trace_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line:
            events.append(json.loads(line))
    return events
