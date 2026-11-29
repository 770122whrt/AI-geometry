"""Branch-isolated geometry state store (Pi tree/fork model, Plan D9)."""

from __future__ import annotations

from dataclasses import dataclass

from aigeo.io import RawPart, RawScene


@dataclass(frozen=True)
class BranchMeta:
    """Metadata describing a geometry state branch."""

    branch_id: str
    parent: str | None
    note: str = ""


class BranchStore:
    """Holds immutable RawPart snapshots keyed by branch_id; mutations isolate per branch."""

    def __init__(self, base_scene: RawScene) -> None:
        self._parts: dict[str, dict[str, RawPart]] = {
            "main": {p.part_id: p for p in base_scene.parts}
        }
        self._meta: dict[str, BranchMeta] = {
            "main": BranchMeta(branch_id="main", parent=None, note="original")
        }

    def branch_ids(self) -> tuple[str, ...]:
        """Return all existing branch identifiers."""
        return tuple(self._parts.keys())

    def meta(self, branch_id: str) -> BranchMeta:
        """Return metadata for branch_id or raise KeyError."""
        if branch_id not in self._meta:
            raise KeyError(f"Unknown branch_id: {branch_id!r}")
        return self._meta[branch_id]

    def fork(self, src: str, dst: str, *, note: str = "") -> BranchMeta:
        """Create an independent copy of src branch under dst."""
        if src not in self._parts:
            raise KeyError(f"Unknown source branch_id: {src!r}")
        if dst in self._parts:
            raise ValueError(f"Destination branch_id already exists: {dst!r}")
        # RawPart vertices/faces are read-only arrays, so shallow dict copy isolates parts safely
        self._parts[dst] = dict(self._parts[src])
        meta = BranchMeta(branch_id=dst, parent=src, note=note)
        self._meta[dst] = meta
        return meta

    def get_part(self, branch_id: str, part_id: str) -> RawPart:
        """Fetch RawPart from branch_id."""
        if branch_id not in self._parts:
            raise KeyError(f"Unknown branch_id: {branch_id!r}")
        branch = self._parts[branch_id]
        if part_id not in branch:
            raise KeyError(f"Unknown part_id {part_id!r} in branch {branch_id!r}")
        return branch[part_id]

    def set_part(self, branch_id: str, part: RawPart) -> None:
        """Replace a part on a non-main branch (protects original 'main' snapshot)."""
        if branch_id == "main":
            raise ValueError("Cannot mutate 'main' branch directly; fork a new branch first.")
        if branch_id not in self._parts:
            raise KeyError(f"Unknown branch_id: {branch_id!r}")
        self._parts[branch_id][part.part_id] = part

    def parts_of(self, branch_id: str) -> tuple[RawPart, ...]:
        """Return all parts in branch_id."""
        if branch_id not in self._parts:
            raise KeyError(f"Unknown branch_id: {branch_id!r}")
        return tuple(self._parts[branch_id].values())
