"""Data structures for confirmed semantic roles and spatial map state."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from aigeo.io import RawScene, part_signature


@dataclass(frozen=True)
class RoleAssignment:
    """Confirmed semantic role for an anonymous part_id with geometric evidence."""

    part_id: str
    role: str
    evidence: str
    host_wall: str | None = None
    group_id: str | None = None


@dataclass(frozen=True)
class SpatialMap:
    """Room semantic map holding confirmed labels, frame parameters, and openings."""

    group_id: str
    assignments: tuple[RoleAssignment, ...] = ()
    metadata: dict = field(default_factory=dict)

    def parts_with_role(self, role: str) -> tuple[str, ...]:
        """Return all anonymous part_ids assigned to a given role."""
        return tuple(a.part_id for a in self.assignments if a.role == role)

    def role_of(self, part_id: str) -> str | None:
        """Return assigned role for part_id, or None if unassigned."""
        for a in self.assignments:
            if a.part_id == part_id:
                return a.role
        return None


def load_roles_file(path: Path | str) -> dict[str, str]:
    """Explicitly load a signature -> role mapping file (used ONLY via --roles for dev/B2)."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "roles_by_signature" not in raw:
        raise ValueError(f"Invalid roles file format in {path}: expected 'roles_by_signature' key.")
    mapping = raw["roles_by_signature"]
    if not isinstance(mapping, dict):
        raise ValueError("roles_by_signature must be a JSON object.")
    return {str(k): str(v) for k, v in mapping.items()}


def resolve_roles(scene: RawScene, roles_by_signature: dict[str, str]) -> dict[str, list[str]]:
    """Map semantic role names to anonymous part_ids in scene using geometric signatures."""
    by_role: dict[str, list[str]] = {}
    for part in scene.parts:
        sig = part_signature(part)
        role = roles_by_signature.get(sig)
        if role is not None:
            by_role.setdefault(role, []).append(part.part_id)
    return by_role
