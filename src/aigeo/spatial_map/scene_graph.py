"""Unified Scene Graph / Spatial Tree (Building -> Story -> Room -> Assembly -> Part).

Supports multi-story elevation clustering, closed/open room local frames, multi-part assemblies,
merged-mesh sub-regions, pure-geometry relation edges, and loading AI-built spatial_map.json
directly into downstream tasks (t04, t05, t01, t03c, t06).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np

from aigeo.facts import SceneFacts, compare_mesh_shapes
from aigeo.io import RawPart, RawScene
from aigeo.kernel import LEN_TOL
from aigeo.spatial_map.frame import RoomFrame
from aigeo.spatial_map.openings import WallOpening

NodeKind = Literal["building", "story", "room", "assembly", "part", "subregion"]
EdgeRelation = Literal[
    "contains",
    "rests_on",
    "attached_to",
    "embedded_in_opening",
    "congruent_to",
    "adjacent_to",
]


@dataclass(frozen=True)
class StoryLevel:
    """Single horizontal story level detected by clustering horizontal thin floor slabs."""

    story_id: str
    level_index: int
    elevation_m: float
    slab_part_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "story_id": self.story_id,
            "level_index": self.level_index,
            "elevation_m": round(self.elevation_m, 4),
            "slab_part_ids": list(self.slab_part_ids),
        }


@dataclass(frozen=True)
class SceneNode:
    """Node in the hierarchical Spatial Scene Graph."""

    node_id: str
    kind: NodeKind
    parent_id: str | None = None
    role: str | None = None
    geometry_ref: str | None = None
    frame: dict[str, Any] | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
    evidence: str | None = None
    missing_info: str | None = None
    call_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "node_id": self.node_id,
            "kind": self.kind,
            "parent_id": self.parent_id,
        }
        if self.role is not None:
            out["role"] = self.role
        if self.geometry_ref is not None:
            out["geometry_ref"] = self.geometry_ref
        if self.frame is not None:
            out["frame"] = self.frame
        if self.metrics:
            out["metrics"] = self.metrics
        if self.evidence is not None:
            out["evidence"] = self.evidence
        if self.missing_info is not None:
            out["missing_info"] = self.missing_info
        if self.call_id is not None:
            out["call_id"] = self.call_id
        return out


@dataclass(frozen=True)
class SceneEdge:
    """Typed spatial relation edge between two SceneNodes."""

    source_id: str
    target_id: str
    relation: EdgeRelation
    metrics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "relation": self.relation,
        }
        if self.metrics:
            out["metrics"] = self.metrics
        return out


@dataclass(frozen=True)
class SceneGraph:
    """Tree-backbone + spatial relation graph representing a building/story/room scene."""

    up_axis: tuple[float, float, float]
    stories: tuple[StoryLevel, ...]
    nodes: tuple[SceneNode, ...]
    edges: tuple[SceneEdge, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "up_axis": [round(x, 6) for x in self.up_axis],
            "stories": [s.to_dict() for s in self.stories],
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
        }


def detect_story_levels(
    scene: RawScene,
    facts: SceneFacts,
    *,
    group_id: str | None = None,
    min_floor_area_m2: float = 1.5,
    merge_tol_m: float = 0.30,
) -> tuple[StoryLevel, ...]:
    """Cluster large horizontal thin slabs by top-face elevation to partition multi-story scenes."""
    up = np.asarray(facts.up_axis, dtype=np.float64)
    pfs = facts.parts if group_id is None else facts.parts_in_group(group_id)

    slab_elevs: list[tuple[float, str]] = []
    for pf in pfs:
        if not pf.is_thin_slab or not pf.dominant_normals:
            continue
        dom_n = np.asarray(pf.dominant_normals[0].normal, dtype=np.float64)
        if abs(float(dom_n @ up)) < 0.9:
            continue
        # Top-face footprint area is roughly half of closed thin-slab total surface area
        if pf.surface_area_m2 * 0.5 < min_floor_area_m2:
            continue
        part = scene.get(pf.part_id)
        top_h = float((part.vertices @ up).max())
        slab_elevs.append((top_h, pf.part_id))

    if not slab_elevs:
        return ()

    slab_elevs.sort(key=lambda item: item[0])
    clusters: list[list[tuple[float, str]]] = [[slab_elevs[0]]]
    for elev, pid in slab_elevs[1:]:
        if abs(elev - clusters[-1][0][0]) <= merge_tol_m:
            clusters[-1].append((elev, pid))
        else:
            clusters.append([(elev, pid)])

    levels: list[StoryLevel] = []
    for idx, cl in enumerate(clusters):
        mean_elev = float(np.mean([e for e, _ in cl]))
        pids = tuple(pid for _, pid in cl)
        levels.append(
            StoryLevel(
                story_id=f"story_{idx}",
                level_index=idx,
                elevation_m=mean_elev,
                slab_part_ids=pids,
            )
        )
    return tuple(levels)


def build_scene_graph(
    *,
    scene: RawScene,
    facts: SceneFacts,
    room_group_id: str,
    frame: RoomFrame,
    openings: Sequence[WallOpening],
    identifications: Sequence[dict[str, Any]],
    subregions: Mapping[str, RawPart] | None = None,
) -> SceneGraph:
    """Build hierarchical SceneGraph (Building -> Story -> Room -> Assembly -> Part/Sub-Region)."""
    stories = detect_story_levels(scene, facts, group_id=room_group_id)
    if not stories:
        stories = (
            StoryLevel(story_id="story_0", level_index=0, elevation_m=0.0, slab_part_ids=()),
        )

    nodes: list[SceneNode] = [
        SceneNode(
            node_id="building_0",
            kind="building",
            parent_id=None,
            metrics={"group_id": room_group_id, "story_count": len(stories)},
        )
    ]
    edges: list[SceneEdge] = []

    for st in stories:
        nodes.append(
            SceneNode(
                node_id=st.story_id,
                kind="story",
                parent_id="building_0",
                metrics={"level_index": st.level_index, "elevation_m": round(st.elevation_m, 4)},
            )
        )
        edges.append(SceneEdge("building_0", st.story_id, "contains"))

    room_node_id = "room_1"
    room_identity = {
        "enclosure_group_id": room_group_id,
        "room_semantic_name": "unknown",
        "missing_information": ["room_name_or_number", "functional_category_metadata"],
    }
    nodes.append(
        SceneNode(
            node_id=room_node_id,
            kind="room",
            parent_id=stories[0].story_id,
            frame=frame.to_dict(),
            metrics={
                **room_identity,
                "net_width_m": round(frame.net_width_m, 4),
                "net_depth_m": round(frame.net_depth_m, 4),
                "wall_height_m": round(frame.wall_height_m, 4),
                "opening_count": len(openings),
            },
        )
    )
    edges.append(SceneEdge(stories[0].story_id, room_node_id, "contains"))

    room_parts = {
        pid for group in facts.groups if group.group_id == room_group_id for pid in group.part_ids
    }
    geometry = {part.part_id: part for part in scene.parts}
    geometry.update(subregions or {})
    enclosure_max = np.array([frame.net_width_m, frame.net_depth_m, frame.wall_height_m])
    assemblies_seen: set[str] = set()
    side_to_wall_id = {
        "left": frame.left_wall_id,
        "right": frame.right_wall_id,
        "back": frame.back_wall_id,
        "front": frame.front_wall_id,
    }
    part_node_ids: dict[str, str] = {}

    for rec in identifications:
        tid = str(rec["target_id"])
        role = str(rec.get("role", "unknown"))
        asm = str(rec.get("assembly", "unknown"))
        source_id = str(rec.get("source_part_id", tid.split("#", 1)[0]))
        in_room = source_id in room_parts or tid in side_to_wall_id.values()
        metrics: dict[str, Any] = {}
        if role in ("chair", "furniture"):
            part = geometry.get(tid)
            in_room = False
            metrics = {**room_identity, "enclosure_group_id": "unknown"}
            if part is not None:
                local = frame.world_to_local(part.vertices)
                lo, hi = local.min(axis=0), local.max(axis=0)
                in_room = bool(np.all(lo >= -LEN_TOL) and np.all(hi <= enclosure_max + LEN_TOL))
                metrics["enclosure_group_id"] = room_group_id if in_room else "unknown"
                metrics["local_bounds_uvh_m"] = np.round([lo, hi], 6).tolist()
        parent_id = room_node_id if in_room else "building_0"
        asm_node_id = f"{parent_id}:asm:{asm}"
        if asm_node_id not in assemblies_seen:
            assemblies_seen.add(asm_node_id)
            nodes.append(
                SceneNode(
                    node_id=asm_node_id,
                    kind="assembly",
                    parent_id=parent_id,
                    role=asm,
                )
            )
            edges.append(SceneEdge(parent_id, asm_node_id, "contains"))

        kind: NodeKind = "subregion" if rec.get("is_subregion") or ("#" in tid) else "part"
        p_node_id = f"part:{tid}"
        part_node_ids[tid] = p_node_id
        nodes.append(
            SceneNode(
                node_id=p_node_id,
                kind=kind,
                parent_id=asm_node_id,
                role=role,
                geometry_ref=tid,
                metrics=metrics,
                evidence=rec.get("evidence"),
                missing_info=rec.get("missing_info"),
                call_id=rec.get("call_id"),
            )
        )
        edges.append(SceneEdge(asm_node_id, p_node_id, "contains"))

    # Pass 2: emit host-wall edges cleanly regardless of identifications ordering
    for rec in identifications:
        tid = str(rec["target_id"])
        role = str(rec.get("role", "unknown"))
        host_side = rec.get("host_wall_side")
        host_wid = side_to_wall_id.get(str(host_side)) if host_side else None
        if host_wid and host_wid != tid and host_wid in part_node_ids and tid in part_node_ids:
            rel_kind: EdgeRelation = (
                "embedded_in_opening"
                if role
                in ("window_frame", "window_glass", "door_frame_jamb", "door_frame_header")
                else "attached_to"
            )
            edges.append(SceneEdge(part_node_ids[tid], part_node_ids[host_wid], rel_kind))

    # Add rests_on edges from pure-geometry relations (SceneFacts)
    for rel in facts.relations:
        if rel.part_a in part_node_ids and rel.part_b in part_node_ids:
            if rel.a_resting_on_b:
                edges.append(
                    SceneEdge(
                        part_node_ids[rel.part_a],
                        part_node_ids[rel.part_b],
                        "rests_on",
                        {"surface_gap_m": round(rel.surface_gap_m, 4)},
                    )
                )
            elif rel.b_resting_on_a:
                edges.append(
                    SceneEdge(
                        part_node_ids[rel.part_b],
                        part_node_ids[rel.part_a],
                        "rests_on",
                        {"surface_gap_m": round(rel.surface_gap_m, 4)},
                    )
                )

    # Add congruent_to edges between top-level non-shell parts with matching shape (e.g. jambs)
    scene_part_ids = {p.part_id for p in scene.parts}
    candidate_ids = [
        str(rec["target_id"])
        for rec in identifications
        if "#" not in str(rec["target_id"])
        and str(rec.get("assembly", "")) != "room_shell"
        and str(rec["target_id"]) in scene_part_ids
    ]
    for i in range(len(candidate_ids)):
        pf_a = facts.get_part(candidate_ids[i])
        ea = np.asarray(pf_a.obb_extents_m, dtype=np.float64)
        for j in range(i + 1, len(candidate_ids)):
            pf_b = facts.get_part(candidate_ids[j])
            eb = np.asarray(pf_b.obb_extents_m, dtype=np.float64)
            if float(np.max(np.abs(ea - eb) / np.maximum(ea, 1e-6))) > 0.05:
                continue
            pa = scene.get(candidate_ids[i])
            pb = scene.get(candidate_ids[j])
            cmp = compare_mesh_shapes(pa, pb)
            if cmp.relation in ("congruent", "mirror_congruent"):
                edges.append(
                    SceneEdge(
                        part_node_ids[candidate_ids[i]],
                        part_node_ids[candidate_ids[j]],
                        "congruent_to",
                        {
                            "shape_relation": cmp.relation,
                            "aligned_surface_err_m": cmp.aligned_surface_err_m,
                        },
                    )
                )

    return SceneGraph(
        up_axis=facts.up_axis,
        stories=stories,
        nodes=tuple(nodes),
        edges=tuple(edges),
    )


def load_spatial_map(
    path: Path | str,
) -> tuple[RoomFrame, tuple[WallOpening, ...], dict[str, list[str]], dict[str, Any]]:
    """Load an AI-built spatial_map.json (from Task 09) into RoomFrame, openings, and roles."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    f = raw["frame"]
    origin_val = f.get("origin", f.get("origin_world_m"))
    frame = RoomFrame(
        origin=np.asarray(origin_val, dtype=np.float64),
        u_axis=np.asarray(f["u_axis"], dtype=np.float64),
        v_axis=np.asarray(f["v_axis"], dtype=np.float64),
        up_axis=np.asarray(f["up_axis"], dtype=np.float64),
        net_width_m=float(f["net_width_m"]),
        net_depth_m=float(f["net_depth_m"]),
        wall_height_m=float(f["wall_height_m"]),
        left_wall_id=f.get("left_wall_id"),
        right_wall_id=f.get("right_wall_id"),
        back_wall_id=f.get("back_wall_id"),
        front_wall_id=f.get("front_wall_id"),
        frame_ambiguity=f.get("frame_ambiguity"),
    )
    openings: list[WallOpening] = []
    for o in raw.get("openings", []):
        p0 = o.get("threshold_p0_uv", o.get("threshold_p0_uv_m"))
        p1 = o.get("threshold_p1_uv", o.get("threshold_p1_uv_m"))
        openings.append(
            WallOpening(
                wall_part_id=str(o["wall_part_id"]),
                wall_side=o["wall_side"],
                width_m=float(o["width_m"]),
                height_m=float(o["height_m"]),
                sill_height_m=float(o["sill_height_m"]),
                head_height_m=float(
                    o.get("head_height_m", float(o["sill_height_m"]) + float(o["height_m"]))
                ),
                touches_floor=bool(o["touches_floor"]),
                span_min_m=float(o.get("span_min_m", 0.0)),
                span_max_m=float(o.get("span_max_m", float(o["width_m"]))),
                threshold_p0_uv=(float(p0[0]), float(p0[1])),
                threshold_p1_uv=(float(p1[0]), float(p1[1])),
                area_m2=float(o.get("area_m2", float(o["width_m"]) * float(o["height_m"]))),
            )
        )
    roles = {str(k): [str(v) for v in vs] for k, vs in raw.get("roles", {}).items()}
    return frame, tuple(openings), roles, raw
