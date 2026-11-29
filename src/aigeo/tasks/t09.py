"""Task 09 driver: pure-geometry room identification, live Pi toolset, and room_params.json."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    DeepSeekProvider,
    ReplayProvider,
    ScriptedProvider,
    ToolCall,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    build_system_prompt,
    make_finish_tool,
    make_read_kb_tool,
    visual_check_claims,
)
from aigeo.facts import (
    SceneFacts,
    analyze_slab_contact,
    analyze_wall_attachment,
    compare_mesh_shapes,
    detect_slab_through_openings,
    extract_scene_facts,
    split_part_into_components,
)
from aigeo.io import RawPart, RawScene, extract_official_glb, load_glb
from aigeo.kernel import (
    LEN_TOL,
    mesh_surface_distance,
    project_mesh_footprint,
)
from aigeo.spatial_map import (
    RoomFrame,
    WallOpening,
    build_room_frame,
    build_scene_graph,
    detect_wall_openings,
    export_room_params,
    render_room_v1_views,
)
from aigeo.tasks.report import make_finish_provenance_validator, verify_report_provenance


@dataclass(frozen=True)
class RegionIdentification:
    """Pure-geometry identification record for a part or sub-region."""

    target_id: str  # part_id or part_id#rK for merged meshes
    source_part_id: str
    is_subregion: bool
    role: str
    assembly: str
    host_wall_side: str | None
    host_wall_id: str | None
    room_id: str | None
    evidence: str
    missing_info: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_id": self.target_id,
            "source_part_id": self.source_part_id,
            "is_subregion": self.is_subregion,
            "role": self.role,
            "assembly": self.assembly,
            "host_wall_side": self.host_wall_side,
            "host_wall_id": self.host_wall_id,
            "room_id": self.room_id,
            "evidence": self.evidence,
            "missing_info": self.missing_info,
        }


@dataclass
class T09Session:
    """Session state for Task 09 pure-geometry identification and map building."""

    scene: RawScene
    facts: SceneFacts
    room_group_id: str
    up_axis: np.ndarray
    out_dir: Path
    region_cache: dict[str, RawPart] = field(default_factory=dict)
    labels: dict[str, dict[str, Any]] = field(default_factory=dict)
    frame: RoomFrame | None = None
    openings: tuple[WallOpening, ...] = ()
    room_params: dict[str, Any] = field(default_factory=dict)
    last_v1_views: dict[str, str] = field(default_factory=dict)

    def resolve_target(self, target_id: str) -> RawPart:
        """Resolve either a base part_id or a split sub-region id (part_id#rK)."""
        if target_id in self.region_cache:
            return self.region_cache[target_id]
        if "#" in target_id:
            base_id = target_id.split("#", 1)[0]
            comps = split_part_into_components(self.scene.get(base_id))
            for comp in comps:
                self.region_cache[comp.part_id] = comp
            if target_id in self.region_cache:
                return self.region_cache[target_id]
            raise KeyError(f"Unknown sub-region id: {target_id!r}")
        part = self.scene.get(target_id)
        self.region_cache[target_id] = part
        return part


def _select_room_group(facts: SceneFacts) -> str:
    """Choose the room spatial group (largest multi-part group containing a floor slab)."""
    for g in facts.groups:
        if len(g.part_ids) >= 4:
            return g.group_id
    return facts.groups[0].group_id


def _obb_extents_of(part: RawPart) -> tuple[float, float, float]:
    import trimesh

    verts = part.vertices
    if len(verts) > 150:
        stride = max(1, len(verts) // 100)
        to_origin, _ = trimesh.bounds.oriented_bounds(verts[::stride])
        rot = np.asarray(to_origin[:3, :3], dtype=np.float64)
        rot = rot / np.linalg.norm(rot, axis=1, keepdims=True)
        ext = (verts @ rot.T).max(axis=0) - (verts @ rot.T).min(axis=0)
    else:
        _, ext = trimesh.bounds.oriented_bounds(part.to_trimesh())
        ext = np.asarray(ext, dtype=np.float64)
    s = np.sort(ext)[::-1]
    return (float(s[0]), float(s[1]), float(s[2]))


def _is_room_wall_slab(
    part: RawPart,
    pf_obb: tuple[float, float, float],
    floor: RawPart,
    floor_top_h: float,
    floor_min_edge_m: float,
    up: np.ndarray,
    dom_normal: np.ndarray,
) -> bool:
    """Relational geometry test for room walls (no hardcoded 2.5 m room-size assumption).

    A room wall is a vertical thin slab resting near floor_top_h, tall (>= 1.8 m),
    touching/adjacent to the floor perimeter, with horizontal span covering at least 70%
    of the shorter floor dimension (works for 1.2 m narrow rooms as well as 10 m halls).
    """
    if abs(float(np.dot(dom_normal, up))) > 0.15:
        return False
    proj = part.vertices @ up
    h_min, h_max = float(proj.min()), float(proj.max())
    height = h_max - h_min
    if abs(h_min - floor_top_h) > 0.08 or height < 1.8:
        return False
    # Horizontal length along the wall (longest extent that is not height or thin thickness)
    horiz_t = np.cross(up, dom_normal)
    t_norm = float(np.linalg.norm(horiz_t))
    if t_norm < 1e-6:
        return False
    horiz_t = horiz_t / t_norm
    horiz_span = float((part.vertices @ horiz_t).max() - (part.vertices @ horiz_t).min())
    thickness = pf_obb[2]
    if thickness > 0.60 or horiz_span < max(0.80, 0.70 * floor_min_edge_m):
        return False
    gap = mesh_surface_distance(
        part.vertices, part.faces, floor.vertices, floor.faces, edge_sample_step=0.2
    )
    return gap <= 0.15


def identify_room_pure_geometry(
    scene: RawScene,
    facts: SceneFacts,
) -> tuple[RoomFrame, tuple[WallOpening, ...], list[RegionIdentification], dict[str, list[str]]]:
    """Identify all room objects and sub-regions strictly from 3D geometry & opening evidence.

    Relational criteria generalize across room dimensions, narrow rooms, and arbitrary 3D poses.
    Never reads node names, materials, hierarchy, extras, or test fixtures.
    """
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    room_gid = _select_room_group(facts)
    room_pfs = list(facts.parts_in_group(room_gid))
    room_parts = {pf.part_id: scene.get(pf.part_id) for pf in room_pfs}

    # 1. Floor: largest horizontal thin slab with max planar normal parallel to up
    floor_pf = None
    best_floor_area = -1.0
    for pf in room_pfs:
        if not pf.is_thin_slab or not pf.dominant_normals:
            continue
        n0 = np.asarray(pf.dominant_normals[0].normal, dtype=np.float64)
        if abs(float(np.dot(n0, up))) >= 0.98 and pf.dominant_normals[0].area_m2 > best_floor_area:
            best_floor_area = pf.dominant_normals[0].area_m2
            floor_pf = pf
    if floor_pf is None:
        raise RuntimeError("Could not identify floor slab from geometry.")

    floor_part = room_parts[floor_pf.part_id]
    floor_top_h = float((floor_part.vertices @ up).max())
    floor_min_edge_m = min(floor_pf.obb_extents_m[0], floor_pf.obb_extents_m[1])

    # 2. Walls: vertical thin slabs along floor perimeter (works on narrow/resized rooms)
    wall_ids: list[str] = []
    for pf in room_pfs:
        if pf.part_id == floor_pf.part_id or not pf.is_thin_slab or not pf.dominant_normals:
            continue
        n0 = np.asarray(pf.dominant_normals[0].normal, dtype=np.float64)
        part = room_parts[pf.part_id]
        if _is_room_wall_slab(
            part, pf.obb_extents_m, floor_part, floor_top_h, floor_min_edge_m, up, n0
        ):
            wall_ids.append(pf.part_id)

    wall_parts = [room_parts[wid] for wid in wall_ids]
    frame = build_room_frame(floor_part, wall_parts, up)
    floor_fp = project_mesh_footprint(
        floor_part.vertices, floor_part.faces, frame.origin, frame.u_axis, frame.v_axis
    )

    wall_side_by_id: dict[str, str] = {}
    if frame.left_wall_id:
        wall_side_by_id[frame.left_wall_id] = "left"
    if frame.right_wall_id:
        wall_side_by_id[frame.right_wall_id] = "right"
    if frame.back_wall_id:
        wall_side_by_id[frame.back_wall_id] = "back"
    if frame.front_wall_id:
        wall_side_by_id[frame.front_wall_id] = "front"

    all_openings: list[WallOpening] = []
    for wid, side in wall_side_by_id.items():
        all_openings.extend(detect_wall_openings(room_parts[wid], side, frame))

    door_openings = [o for o in all_openings if o.touches_floor]
    ref_door_h = door_openings[0].height_m if door_openings else 2.1
    ref_door_w = door_openings[0].width_m if door_openings else 1.0

    identifications: list[RegionIdentification] = [
        RegionIdentification(
            target_id=floor_part.part_id,
            source_part_id=floor_part.part_id,
            is_subregion=False,
            role="floor",
            assembly="floor",
            host_wall_side=None,
            host_wall_id=None,
            room_id="room_1",
            evidence=(
                f"Largest horizontal supporting slab (area={best_floor_area:.2f} m^2, "
                f"thickness={floor_pf.obb_extents_m[2]:.3f} m) with all room objects above."
            ),
        )
    ]
    for wid in wall_ids:
        side = wall_side_by_id.get(wid, "unknown")
        ops = [o for o in all_openings if o.wall_part_id == wid]
        op_desc = (
            ", ".join(
                f"{o.width_m:.2f}x{o.height_m:.2f}m(sill={o.sill_height_m:.2f}m)" for o in ops
            )
            if ops
            else "no through-openings"
        )
        identifications.append(
            RegionIdentification(
                target_id=wid,
                source_part_id=wid,
                is_subregion=False,
                role=f"{side}_wall",
                assembly="wall",
                host_wall_side=side,
                host_wall_id=wid,
                room_id="room_1",
                evidence=(
                    f"Vertical slab on {side} boundary of floor "
                    f"(height={frame.wall_height_m:.2f} m; openings: {op_desc})."
                ),
            )
        )

    # 3. Expand remaining room parts into connected sub-regions (handles merged meshes)
    structural_ids = {floor_part.part_id, *wall_ids}
    candidates: list[tuple[RawPart, str, bool]] = []
    for pf in room_pfs:
        if pf.part_id in structural_ids:
            continue
        raw = room_parts[pf.part_id]
        comps = split_part_into_components(raw)
        is_sub = len(comps) > 1
        for comp in comps:
            candidates.append((comp, pf.part_id, is_sub))

    door_leaves: list[tuple[RawPart, str | None]] = []
    pending_unclassified: list[tuple[RawPart, str, bool, Any, tuple[float, float, float]]] = []
    wall_attached_no_opening: list[tuple[RawPart, str, bool, Any, tuple[float, float, float]]] = []
    wall_attached_window: list[tuple[RawPart, str, bool, Any, tuple[float, float, float]]] = []

    def _matches_door_leaf_shape(ext: tuple[float, float, float]) -> bool:
        return (
            0.70 * ref_door_h <= ext[0] <= 1.15 * ref_door_h
            and 0.55 * ref_door_w <= ext[1] <= 1.15 * ref_door_w
            and ext[2] <= 0.12
        )

    for region, src_id, is_sub in candidates:
        ext = _obb_extents_of(region)
        proj = region.vertices @ up
        h_min, h_max = float(proj.min()) - floor_top_h, float(proj.max()) - floor_top_h
        att = analyze_wall_attachment(region, wall_parts, up, attach_tol_m=0.08)

        # Case A: Attached to wall WITH floor-touching opening (door assembly)
        if (
            att.host_slab_id is not None
            and att.behind_through_opening
            and att.opening_touches_bottom
        ):
            side = wall_side_by_id.get(att.host_slab_id)
            if _matches_door_leaf_shape(ext) and not att.embedded_in_slab:
                door_leaves.append((region, att.host_slab_id))
                identifications.append(
                    RegionIdentification(
                        target_id=region.part_id,
                        source_part_id=src_id,
                        is_subregion=is_sub,
                        role="door_leaf",
                        assembly="door",
                        host_wall_side=side,
                        host_wall_id=att.host_slab_id,
                        room_id="room_1",
                        evidence=(
                            f"Tall thin panel ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) adjacent "
                            f"to floor-level through-opening on {side} wall."
                        ),
                    )
                )
            else:
                span_h = h_max - h_min
                horiz_uv = frame.world_to_local(region.vertices)[:, :2]
                span_horiz = float(
                    max(
                        horiz_uv[:, 0].max() - horiz_uv[:, 0].min(),
                        horiz_uv[:, 1].max() - horiz_uv[:, 1].min(),
                    )
                )
                frame_role = "door_frame_jamb" if span_h >= span_horiz else "door_frame_header"
                identifications.append(
                    RegionIdentification(
                        target_id=region.part_id,
                        source_part_id=src_id,
                        is_subregion=is_sub,
                        role=frame_role,
                        assembly="door",
                        host_wall_side=side,
                        host_wall_id=att.host_slab_id,
                        room_id="room_1",
                        evidence=(
                            f"Perimeter member ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) "
                            f"framing floor-level through-opening on {side} wall."
                        ),
                    )
                )
            continue

        # Case B: Attached to wall WITH elevated through-opening (window assembly)
        if (
            att.host_slab_id is not None
            and att.behind_through_opening
            and not att.opening_touches_bottom
        ):
            wall_attached_window.append((region, src_id, is_sub, att, ext))
            continue

        # Case C: Attached to wall with NO through-opening behind (picture frame)
        if att.host_slab_id is not None and not att.behind_through_opening and h_min > 0.25:
            wall_attached_no_opening.append((region, src_id, is_sub, att, ext))
            continue

        pending_unclassified.append((region, src_id, is_sub, att, ext))

    for region, src_id, is_sub, att, ext in wall_attached_window:
        side = wall_side_by_id.get(att.host_slab_id)
        if ext[2] <= 0.04:
            role = "window_glass"
            ev = (
                f"Thin flat pane ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) seated inside "
                f"elevated opening ({att.opening_width_m:.2f}x{att.opening_height_m:.2f} m) "
                f"on {side} wall."
            )
        else:
            role = "window_frame"
            ev = (
                f"Thick perimeter frame ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) in "
                f"elevated opening ({att.opening_width_m:.2f}x{att.opening_height_m:.2f} m) "
                f"on {side} wall."
            )
        identifications.append(
            RegionIdentification(
                target_id=region.part_id,
                source_part_id=src_id,
                is_subregion=is_sub,
                role=role,
                assembly="window",
                host_wall_side=side,
                host_wall_id=att.host_slab_id,
                room_id="room_1",
                evidence=ev,
            )
        )

    for region, src_id, is_sub, att, ext in wall_attached_no_opening:
        side = wall_side_by_id.get(att.host_slab_id)
        if ext[2] <= 0.035:
            role = "picture_canvas"
            ev = (
                f"Thin inner board ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) mounted on solid "
                f"{side} wall with NO through-opening behind (distinguished from window)."
            )
        else:
            role = "picture_frame"
            ev = (
                f"Wall-mounted frame ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) attached to solid "
                f"{side} wall with NO through-opening behind (distinguished from window)."
            )
        identifications.append(
            RegionIdentification(
                target_id=region.part_id,
                source_part_id=src_id,
                is_subregion=is_sub,
                role=role,
                assembly="picture_frame",
                host_wall_side=side,
                host_wall_id=att.host_slab_id,
                room_id="room_1",
                evidence=ev,
            )
        )

    door_wall_ids = {o.wall_part_id for o in door_openings}
    still_pending: list[tuple[RawPart, str, bool, Any, tuple[float, float, float]]] = []
    for region, src_id, is_sub, att, ext in pending_unclassified:
        proj = region.vertices @ up
        h_min = float(proj.min()) - floor_top_h
        if _matches_door_leaf_shape(ext) and h_min <= 0.08:
            nearest_dw = None
            best_d = float("inf")
            for dw_id in door_wall_ids:
                d = mesh_surface_distance(
                    region.vertices,
                    region.faces,
                    room_parts[dw_id].vertices,
                    room_parts[dw_id].faces,
                )
                if d < best_d:
                    best_d = d
                    nearest_dw = dw_id
            if nearest_dw is not None and best_d <= 0.30:
                door_leaves.append((region, nearest_dw))
                side = wall_side_by_id.get(nearest_dw)
                identifications.append(
                    RegionIdentification(
                        target_id=region.part_id,
                        source_part_id=src_id,
                        is_subregion=is_sub,
                        role="door_leaf",
                        assembly="door",
                        host_wall_side=side,
                        host_wall_id=nearest_dw,
                        room_id="room_1",
                        evidence=(
                            f"Tall thin panel ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) swinging "
                            f"adjacent to {side} wall doorway (gap={best_d:.3f} m)."
                        ),
                    )
                )
                continue
        still_pending.append((region, src_id, is_sub, att, ext))

    for region, src_id, is_sub, att, ext in still_pending:
        proj = region.vertices @ up
        h_min = float(proj.min()) - floor_top_h

        matched_leaf_wall: str | None = None
        if ext[0] <= 0.25 and door_leaves:
            for leaf_part, leaf_wall_id in door_leaves:
                d_leaf = mesh_surface_distance(
                    region.vertices, region.faces, leaf_part.vertices, leaf_part.faces
                )
                if d_leaf <= 0.04:
                    matched_leaf_wall = leaf_wall_id
                    break
        if matched_leaf_wall is not None:
            side = wall_side_by_id.get(matched_leaf_wall)
            identifications.append(
                RegionIdentification(
                    target_id=region.part_id,
                    source_part_id=src_id,
                    is_subregion=is_sub,
                    role="door_handle",
                    assembly="door",
                    host_wall_side=side,
                    host_wall_id=matched_leaf_wall,
                    room_id="room_1",
                    evidence=(
                        f"Compact hardware ({ext[0]:.3f}x{ext[1]:.3f}x{ext[2]:.3f} m) mounted on "
                        f"door leaf at height {h_min:.2f} m."
                    ),
                )
            )
            continue

        # Chair: 3D non-slab object resting flush on floor whose footprint lies inside room floor
        reg_fp = project_mesh_footprint(
            region.vertices, region.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        inside_room = not reg_fp.is_empty and floor_fp.contains(reg_fp.centroid)
        if abs(h_min) <= 0.03 and inside_room and 0.20 <= ext[0] <= 2.5 and ext[2] >= 0.15:
            identifications.append(
                RegionIdentification(
                    target_id=region.part_id,
                    source_part_id=src_id,
                    is_subregion=is_sub,
                    role="chair",
                    assembly="chair",
                    host_wall_side=None,
                    host_wall_id=None,
                    room_id="room_1",
                    evidence=(
                        f"Free-standing 3D furniture ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.2f} m) "
                        "resting flush on floor inside room_1."
                    ),
                )
            )
            continue

        identifications.append(
            RegionIdentification(
                target_id=region.part_id,
                source_part_id=src_id,
                is_subregion=is_sub,
                role="unknown",
                assembly="unknown",
                host_wall_side=None,
                host_wall_id=None,
                room_id="room_1",
                evidence=(
                    f"Detached geometry ({ext[0]:.2f}x{ext[1]:.2f}x{ext[2]:.3f} m) at elevation "
                    f"{h_min:.2f} m; nearest wall gap={att.surface_gap_m}."
                ),
                missing_info=(
                    "缺少宿主墙贴附关系与贯通开口证据，且未落地接触地板，"
                    "仅凭几何无法区分窗框/画框或其他悬空构件。"
                ),
            )
        )

    roles: dict[str, list[str]] = {"floor": [floor_part.part_id], "wall": list(wall_ids)}
    for ident in identifications:
        if ident.role in ("floor", "left_wall", "right_wall", "back_wall", "front_wall"):
            continue
        roles.setdefault(ident.role, []).append(ident.target_id)

    return frame, tuple(all_openings), identifications, roles


# ---- Orthogonal Pi-style live & offline toolset for Task 09 ----


class _EmptyParams(BaseModel):
    pass


class _ListPartsParams(BaseModel):
    group_id: str | None = Field(default=None, description="Optional spatial group id filter")


class _PartIdParams(BaseModel):
    target_id: str = Field(..., description="Anonymous part_id or split sub-region id (part#rK)")


class _RelationPairParams(BaseModel):
    target_a: str = Field(..., description="First anonymous part_id or region id")
    target_b: str = Field(..., description="Second anonymous part_id or region id")


class _SlabContactParams(BaseModel):
    target_id: str = Field(..., description="Anonymous target part_id or sub-region id")
    slab_id: str = Field(..., description="Anonymous vertical slab part_id to test contact against")


_ROLE_SYNONYMS: dict[str, str] = {
    "window": "window_frame",
    "window_pane": "window_glass",
    "glass": "window_glass",
    "picture": "picture_frame",
    "painting": "picture_frame",
    "painting_frame": "picture_frame",
    "canvas": "picture_canvas",
    "door": "door_leaf",
    "door_panel": "door_leaf",
    "door_jamb": "door_frame_jamb",
    "door_header": "door_frame_header",
    "handle": "door_handle",
    "knob": "door_handle",
    "chair_seat": "chair",
    "furniture": "chair",
}

_SIDE_ZH: dict[str, str] = {
    "left": "左墙",
    "right": "右墙",
    "back": "后墙",
    "front": "前墙",
}


class _SetLabelParams(BaseModel):
    target_id: str = Field(..., description="Anonymous part_id or split sub-region id (part#rK)")
    role: str = Field(
        ...,
        description=(
            "Canonical role: floor, left_wall, right_wall, back_wall, front_wall, wall, "
            "door_frame_jamb, door_frame_header, door_leaf, door_handle, "
            "window_frame, window_glass, picture_frame, picture_canvas, chair, or unknown"
        ),
    )
    assembly: str = Field(
        ...,
        description="Assembly group: room_shell, door, window, picture, chair, or unknown",
    )
    host_wall_side: str | None = Field(
        default=None,
        description="Host wall side if wall-mounted: left, right, back, front, or null",
    )
    evidence: str = Field(..., description="Concise geometric evidence supporting this label")
    missing_info: str | None = Field(
        default=None,
        description="Required when role='unknown': state what geometric evidence is missing",
    )


class _VisualCheckV1Params(BaseModel):
    claims: list[str] = Field(..., min_length=1, description="Claims to verify against V1 views")


def _make_t09_tools(
    *,
    no_vision: bool = False,
    vision_model: str = "deepseek-chat",
) -> list[AgentTool]:
    """Full orthogonal Pi toolset enabling live LLM hypothesis -> verify -> label -> V1 loop."""

    def _exec_list_parts(params: _ListPartsParams, sess: T09Session) -> ToolOutput:
        gid = params.group_id or sess.room_group_id
        summary = sess.facts.list_parts_summary(group_id=gid)
        pfs = sess.facts.parts_in_group(gid)
        return ToolOutput(
            content=summary,
            details={
                "group_id": gid,
                "part_count": len(pfs),
                "part_ids": [p.part_id for p in pfs],
                "multi_component_parts": [p.part_id for p in pfs if p.component_count > 1],
                "parts": [
                    {
                        "part_id": p.part_id,
                        "obb_extents_m": [round(x, 4) for x in p.obb_extents_m],
                        "elev_min_m": round(p.elev_min_m, 4),
                        "elev_max_m": round(p.elev_max_m, 4),
                        "surface_area_m2": round(p.surface_area_m2, 4),
                        "volume_m3": round(p.volume_m3, 6),
                    }
                    for p in pfs
                ],
            },
        )

    def _exec_describe_part(params: _PartIdParams, sess: T09Session) -> ToolOutput:
        part = sess.resolve_target(params.target_id)
        ext = _obb_extents_of(part)
        mesh = part.to_trimesh()
        proj = part.vertices @ sess.up_axis
        comps = split_part_into_components(part)
        details = {
            "target_id": params.target_id,
            "obb_extents_m": [round(x, 4) for x in ext],
            "elev_min_world_m": round(float(proj.min()), 4),
            "elev_max_world_m": round(float(proj.max()), 4),
            "height_span_m": round(float(proj.max() - proj.min()), 4),
            "area_m2": round(float(mesh.area), 4),
            "volume_m3": round(abs(float(mesh.volume)), 5),
            "component_count": len(comps),
            "watertight": bool(mesh.is_watertight),
        }
        return ToolOutput(
            content=(
                f"{params.target_id}: OBB={details['obb_extents_m']} m, "
                f"height_span={details['height_span_m']:.3f} m, "
                f"components={len(comps)}, area={details['area_m2']:.3f} m^2"
            ),
            details=details,
        )

    def _exec_split_regions(params: _PartIdParams, sess: T09Session) -> ToolOutput:
        part = sess.resolve_target(params.target_id)
        comps = split_part_into_components(part)
        regions = []
        for comp in comps:
            sess.region_cache[comp.part_id] = comp
            ext = _obb_extents_of(comp)
            proj = comp.vertices @ sess.up_axis
            regions.append(
                {
                    "region_id": comp.part_id,
                    "obb_extents_m": [round(x, 4) for x in ext],
                    "elev_min_world_m": round(float(proj.min()), 4),
                    "elev_max_world_m": round(float(proj.max()), 4),
                    "face_count": int(comp.faces.shape[0]),
                }
            )
        return ToolOutput(
            content=f"Split {params.target_id} into {len(regions)} connected region(s).",
            details={"source_part_id": params.target_id, "regions": regions},
        )

    def _exec_inspect(_p: _EmptyParams, sess: T09Session) -> ToolOutput:
        walls_openings = []
        for pf in sess.facts.parts_in_group(sess.room_group_id):
            part = sess.scene.get(pf.part_id)
            ops = detect_slab_through_openings(part, sess.up_axis)
            if ops:
                walls_openings.append(
                    {"wall_part_id": pf.part_id, "openings": [o.to_dict() for o in ops]}
                )
        multi_comp = [
            pf.part_id
            for pf in sess.facts.parts_in_group(sess.room_group_id)
            if pf.component_count > 1
        ]
        details = {
            "room_group_id": sess.room_group_id,
            "part_count": len(sess.facts.parts_in_group(sess.room_group_id)),
            "multi_component_parts": multi_comp,
            "slab_openings": walls_openings,
            "up_axis": [round(float(x), 6) for x in sess.up_axis],
        }
        return ToolOutput(
            content=(
                f"Room group {sess.room_group_id}: {details['part_count']} parts, "
                f"multi_component={multi_comp}, slabs_with_openings={len(walls_openings)}"
            ),
            details=details,
        )

    def _exec_find_openings(params: _PartIdParams, sess: T09Session) -> ToolOutput:
        part = sess.resolve_target(params.target_id)
        ops = detect_slab_through_openings(part, sess.up_axis)
        details = {"target_id": params.target_id, "openings": [o.to_dict() for o in ops]}
        return ToolOutput(
            content=f"{params.target_id}: {len(ops)} through-opening(s) detected.",
            details=details,
        )

    def _exec_wall_attachment(params: _PartIdParams, sess: T09Session) -> ToolOutput:
        part = sess.resolve_target(params.target_id)
        # Candidate vertical slabs in the room group
        slabs = [
            sess.scene.get(pf.part_id)
            for pf in sess.facts.parts_in_group(sess.room_group_id)
            if pf.is_thin_slab
            and pf.dominant_normals
            and abs(float(np.dot(pf.dominant_normals[0].normal, sess.up_axis))) <= 0.15
            and pf.elev_span_m >= 1.8
        ]
        att = analyze_wall_attachment(part, slabs, sess.up_axis, attach_tol_m=0.08)
        d = att.to_dict()
        return ToolOutput(
            content=(
                f"{params.target_id}: host_slab={d['host_slab_id']}, gap={d['surface_gap_m']}m, "
                f"behind_opening={d['behind_through_opening']}, "
                f"touches_bottom={d['opening_touches_bottom']}"
            ),
            details=d,
        )

    def _exec_query_relation(params: _RelationPairParams, sess: T09Session) -> ToolOutput:
        pa = sess.resolve_target(params.target_a)
        pb = sess.resolve_target(params.target_b)
        gap = mesh_surface_distance(pa.vertices, pa.faces, pb.vertices, pb.faces)
        pa_min = float((pa.vertices @ sess.up_axis).min())
        pb_max = float((pb.vertices @ sess.up_axis).max())
        a_on_b = gap <= 0.02 and abs(pa_min - pb_max) <= 0.02
        details = {
            "target_a": params.target_a,
            "target_b": params.target_b,
            "surface_gap_m": round(gap, 5),
            "touching": gap <= 0.02,
            "a_resting_on_b": a_on_b,
        }
        return ToolOutput(
            content=(
                f"relation({params.target_a}, {params.target_b}): "
                f"gap={gap:.4f}m, touching={details['touching']}, a_on_b={a_on_b}"
            ),
            details=details,
        )

    def _exec_set_label(params: _SetLabelParams, sess: T09Session) -> ToolOutput:
        norm_role = _ROLE_SYNONYMS.get(params.role.strip().lower(), params.role.strip().lower())
        miss = params.missing_info
        if norm_role == "unknown" and not (miss and miss.strip()):
            raise ValueError(
                "When role='unknown', you must provide a non-empty missing_info describing "
                "what geometric evidence is missing."
            )
        rec = {
            "target_id": params.target_id,
            "role": norm_role,
            "assembly": params.assembly,
            "host_wall_side": params.host_wall_side,
            "evidence": params.evidence,
            "missing_info": miss,
        }
        sess.labels[params.target_id] = rec
        return ToolOutput(
            content=f"Labeled {params.target_id} as {norm_role} (host={params.host_wall_side}).",
            details=rec,
        )

    def _exec_build_map(_p: _EmptyParams, sess: T09Session) -> ToolOutput:
        # Build RoomFrame & room_params DIRECTLY from the labels confirmed in sess.labels!
        floor_ids = [tid for tid, rec in sess.labels.items() if rec["role"] == "floor"]
        wall_ids = [
            tid
            for tid, rec in sess.labels.items()
            if rec["role"] in ("wall", "left_wall", "right_wall", "back_wall", "front_wall")
            or rec["assembly"] == "wall"
        ]
        if not floor_ids or not wall_ids:
            raise ValueError(
                "Label at least one 'floor' and wall parts before calling build_room_map."
            )
        floor_part = sess.resolve_target(floor_ids[0])
        wall_parts = [sess.resolve_target(wid) for wid in wall_ids]
        frame = build_room_frame(floor_part, wall_parts, sess.up_axis)
        ops: list[WallOpening] = []
        for side, wid in (
            ("left", frame.left_wall_id),
            ("right", frame.right_wall_id),
            ("back", frame.back_wall_id),
            ("front", frame.front_wall_id),
        ):
            if wid is not None:
                ops.extend(detect_wall_openings(sess.resolve_target(wid), side, frame))

        roles_map: dict[str, list[str]] = {"floor": list(floor_ids), "wall": list(wall_ids)}
        for tid, rec in sess.labels.items():
            r = rec["role"]
            if r not in ("floor", "wall", "left_wall", "right_wall", "back_wall", "front_wall"):
                if "#" not in tid:
                    roles_map.setdefault(r, []).append(tid)

        sess.frame = frame
        sess.openings = tuple(ops)
        sess.room_params = export_room_params(sess.scene, frame, sess.openings, roles_map)
        return ToolOutput(
            content=(
                f"Built room frame from confirmed labels: {frame.net_width_m:.3f}m x "
                f"{frame.net_depth_m:.3f}m x {frame.wall_height_m:.3f}m, openings={len(ops)}"
            ),
            details=sess.room_params,
        )

    def _exec_v1_check(params: _VisualCheckV1Params, sess: T09Session) -> ToolOutput:
        if sess.frame is None:
            raise ValueError("Call build_room_map before running visual_check_v1.")
        room_parts = [
            sess.scene.get(pf.part_id) for pf in sess.facts.parts_in_group(sess.room_group_id)
        ]
        views_dir = sess.out_dir / "views"
        paths = render_room_v1_views(room_parts, sess.frame, views_dir, prefix="v1")
        sess.last_v1_views = {k: str(v) for k, v in paths.items()}
        if no_vision:
            res = {"status": "skipped", "reason": "disabled_by_flag", "verdicts": []}
        else:
            res = visual_check_claims(paths["perspective"], params.claims, model=vision_model)
        (views_dir / "v1_visual_check.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return ToolOutput(
            content=f"V1 visual_check status={res['status']}, verdicts={res.get('verdicts', [])}",
            details={"views": sess.last_v1_views, "result": res},
        )

    def _exec_query_slab_contact(params: _SlabContactParams, sess: T09Session) -> ToolOutput:
        target = sess.resolve_target(params.target_id)
        slab = sess.resolve_target(params.slab_id)
        fact = analyze_slab_contact(target, slab, sess.up_axis)
        return ToolOutput(
            content=(
                f"slab_contact({params.target_id}, {params.slab_id}): "
                f"gap={fact.surface_gap_m:.4f}m, attached={fact.is_attached}, "
                f"embedded={fact.embedded_in_slab} (depth={fact.embed_depth_m:.4f}m), "
                f"overlaps_opening={fact.overlaps_through_opening}, "
                f"touches_bottom={fact.opening_touches_bottom}"
            ),
            details=fact.to_dict(),
        )

    def _exec_compare_shapes(params: _RelationPairParams, sess: T09Session) -> ToolOutput:
        pa = sess.resolve_target(params.target_a)
        pb = sess.resolve_target(params.target_b)
        fact = compare_mesh_shapes(pa, pb)
        return ToolOutput(
            content=(
                f"compare_shapes({params.target_a}, {params.target_b}): "
                f"relation={fact.relation}, scale_ratio={fact.scale_ratio_b_over_a:.4f}, "
                f"max_ext_diff={fact.max_extent_rel_diff:.4f}, "
                f"surface_err={fact.aligned_surface_err_m}"
            ),
            details=fact.to_dict(),
        )

    return [
        make_read_kb_tool(),
        AgentTool(
            name="list_parts",
            label="List Parts",
            description="List anonymous parts and OBB/elevation summaries in the room group.",
            params=_ListPartsParams,
            execute=_exec_list_parts,
            mutates=False,
        ),
        AgentTool(
            name="describe_part",
            label="Describe Part",
            description="Inspect detailed geometry of an anonymous part or sub-region.",
            params=_PartIdParams,
            execute=_exec_describe_part,
            mutates=False,
        ),
        AgentTool(
            name="split_part_regions",
            label="Split Part Regions",
            description="Split a multi-component merged mesh into connected sub-regions (part#rK).",
            params=_PartIdParams,
            execute=_exec_split_regions,
            mutates=False,
        ),
        AgentTool(
            name="inspect_room_geometry",
            label="Inspect Room Geometry",
            description="Inspect spatial group, slab through-openings, and multi-component parts.",
            params=_EmptyParams,
            execute=_exec_inspect,
            mutates=False,
        ),
        AgentTool(
            name="find_openings",
            label="Find Openings",
            description="Detect through-openings carved into a vertical slab.",
            params=_PartIdParams,
            execute=_exec_find_openings,
            mutates=False,
        ),
        AgentTool(
            name="query_slab_contact",
            label="Query Slab Contact",
            description=(
                "Pure pairwise geometry check between target and slab: surface gap, "
                "embedding depth, and overlap with any slab through-opening."
            ),
            params=_SlabContactParams,
            execute=_exec_query_slab_contact,
            mutates=False,
        ),
        AgentTool(
            name="compare_mesh_shapes",
            label="Compare Mesh Shapes",
            description=(
                "Pure geometric shape comparison between two meshes (congruent, "
                "mirror_congruent, similar_scaled, or different) up to rigid motion."
            ),
            params=_RelationPairParams,
            execute=_exec_compare_shapes,
            mutates=False,
        ),
        AgentTool(
            name="query_wall_attachment",
            label="Query Wall Attachment",
            description=(
                "Convenience scan of query_slab_contact against all vertical thin slabs "
                "to find closest slab contact and through-opening overlap."
            ),
            params=_PartIdParams,
            execute=_exec_wall_attachment,
            mutates=False,
        ),
        AgentTool(
            name="query_relation",
            label="Query Relation",
            description="Measure 3D surface gap and resting-on relation between two targets.",
            params=_RelationPairParams,
            execute=_exec_query_relation,
            mutates=False,
        ),
        AgentTool(
            name="set_label",
            label="Set Label",
            description="Assign semantic role, host wall, and evidence to a part or region.",
            params=_SetLabelParams,
            execute=_exec_set_label,
            mutates=True,
        ),
        AgentTool(
            name="build_room_map",
            label="Build Room Map",
            description="Derive room coordinate frame and export room_params.json from labels.",
            params=_EmptyParams,
            execute=_exec_build_map,
            mutates=False,
        ),
        AgentTool(
            name="visual_check_v1",
            label="Visual Check V1",
            description="Render neutral V1 views and run isolated visual check on mapping claims.",
            params=_VisualCheckV1Params,
            execute=_exec_v1_check,
            mutates=False,
        ),
        make_finish_tool(),
    ]


def run_t09(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
    no_vision: bool = False,
    use_live_llm: bool = False,
    model: str = "deepseek-chat",
    thinking: bool = False,
    expected_room_dims: tuple[float, float, float, float] | None = None,
) -> dict[str, Any]:
    """Run Task 09 pure-geometry identification, exporting spatial_map.json and room_params.json."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)

    facts = extract_scene_facts(scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    room_gid = _select_room_group(facts)

    session = T09Session(
        scene=scene, facts=facts, room_group_id=room_gid, up_axis=up, out_dir=out_dir
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t09_tools(no_vision=no_vision, vision_model=model)

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    elif use_live_llm:
        provider = DeepSeekProvider(thinking=thinking)
        mode_label = "agent"
    else:
        frame_pre, openings_pre, identifications_pre, _roles_pre = identify_room_pure_geometry(
            scene, facts
        )
        label_calls: list[ToolCall] = []
        for idx, ident in enumerate(identifications_pre, start=1):
            label_calls.append(
                ToolCall(
                    call_id=f"lbl_{idx}",
                    name="set_label",
                    arguments={
                        "target_id": ident.target_id,
                        "role": ident.role,
                        "assembly": ident.assembly,
                        "host_wall_side": ident.host_wall_side,
                        "evidence": ident.evidence,
                        "missing_info": ident.missing_info,
                    },
                )
            )
        unknowns = [i for i in identifications_pre if i.role == "unknown"]
        door_ops = [o for o in openings_pre if o.touches_floor]
        win_ops = [o for o in openings_pre if not o.touches_floor]
        door_side_zh = (
            _SIDE_ZH.get(door_ops[0].wall_side, door_ops[0].wall_side) if door_ops else "无"
        )
        win_side_zh = (
            _SIDE_ZH.get(win_ops[0].wall_side, win_ops[0].wall_side) if win_ops else "无"
        )
        pic_hosts = [
            _SIDE_ZH.get(i.host_wall_side or "", i.host_wall_side or "")
            for i in identifications_pre
            if i.role == "picture_frame" and i.host_wall_side
        ]
        pic_side_zh = pic_hosts[0] if pic_hosts else "实墙"
        door_str = (
            f"{door_ops[0].width_m:.3f} m × {door_ops[0].height_m:.3f} m" if door_ops else "无"
        )
        win_str = f"{win_ops[0].width_m:.3f} m × {win_ops[0].height_m:.3f} m" if win_ops else "无"
        rows = []
        for idx, ident in enumerate(identifications_pre, start=1):
            host = ident.host_wall_side or "—"
            miss = ident.missing_info or "—"
            rows.append(
                f"| `{ident.target_id}` | `{ident.role}` | `{ident.assembly}` | {host} | "
                f"{miss} | [#lbl_{idx}] |"
            )
        report_md = (
            f"# Task 09 纯几何房间物体识别报告（{variant}）\n\n"
            "## 1. 房间参照系与参数摘要\n"
            f"- 房间净尺寸：净宽 {frame_pre.net_width_m:.3f} m × "
            f"净深 {frame_pre.net_depth_m:.3f} m × "
            f"墙高 {frame_pre.wall_height_m:.3f} m [#map_1]\n"
            f"- 门洞开口（{door_side_zh}落地）：{door_str}；"
            f"窗洞开口（{win_side_zh}抬高）：{win_str} [#map_1]\n"
            f"- 窗户与画框区分依据：{win_side_zh}存在贯通窗洞（窗框与玻璃嵌入洞口），"
            f"{pic_side_zh}无任何贯通开口（画框贴附于实墙面） [#insp_1]\n\n"
            "## 2. 逐项识别结果与证据\n"
            "| 匿名编号/区域 | 角色 | 所属组件 | 宿主墙 | 缺失信息（未知项） | 出处 |\n"
            "|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n"
            "## 3. 未知项汇总\n"
            f"- 未知项数量：{len(unknowns)} 件 [#insp_1]\n"
        )
        provider = ScriptedProvider(
            [
                AssistantMessage(
                    text="Inspecting room spatial group, multi-component parts, and wall openings.",
                    tool_calls=(
                        ToolCall(call_id="insp_1", name="inspect_room_geometry", arguments={}),
                    ),
                    model="scripted-t09",
                ),
                AssistantMessage(
                    text="Assigning verified geometric labels to all parts and sub-regions.",
                    tool_calls=tuple(label_calls),
                    model="scripted-t09",
                ),
                AssistantMessage(
                    text="Building spatial map and exporting room_params.json.",
                    tool_calls=(ToolCall(call_id="map_1", name="build_room_map", arguments={}),),
                    model="scripted-t09",
                ),
                AssistantMessage(
                    text="Submitting Task 09 report.",
                    tool_calls=(
                        ToolCall(
                            call_id="fin_1",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t09 ({variant}): labeled {len(identifications_pre)} targets, "
                                    f"unknown={len(unknowns)}"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t09",
                ),
            ]
        )
        mode_label = "scripted"

    sys_prompt = build_system_prompt(
        f"Task 09: Read playbook 'identify' first. Inspect ONLY room spatial group '{room_gid}' "
        "(ignore disconnected non-room groups). Split any part with component_count > 1 via "
        "split_part_regions, verify wall openings & attachments, call set_label for every target "
        "in the room group (a compact freestanding non-slab resting on the floor inside the room "
        "is 'chair'; a floating part with no wall attachment and no floor support is 'unknown' "
        "with explicit missing_info), call build_room_map, optionally run visual_check_v1, then "
        "call finish alone citing exact [#call_id] prefixes shown in tool results."
    )
    ctx = Context(
        system_prompt=sys_prompt,
        messages=[
            UserMessage.from_text(
                f"Identify all objects, sub-regions, host walls, and unknowns in room group "
                f"'{room_gid}'."
            )
        ],
        tools=tools,
    )
    active_model = model if mode_label == "agent" else mode_label
    res = agent_loop(
        ctx,
        provider,
        session,
        model=active_model,
        max_turns=35,
        emit=writer.emit,
        verify_replay_hashes=verify_hashes,
        validate_finish=(
            make_finish_provenance_validator() if mode_label in ("agent", "replay") else None
        ),
    )
    report_text = res.finish_report or ""
    if report_text:
        (out_dir / "report.md").write_text(report_text, encoding="utf-8")

    provenance: dict[str, Any] = {"checked_refs": 0, "checked_numbers": 0}
    provenance_error = ""
    if not res.finished or not report_text:
        if mode_label != "agent":
            raise RuntimeError(f"Task 09 failed: {res.stop_reason}")
        provenance_error = f"not_finished:{res.stop_reason}"
    else:
        try:
            provenance = verify_report_provenance(report_text, trace_path)
        except ValueError as exc:
            if mode_label != "agent":
                raise
            provenance_error = str(exc)

    if session.frame is None:
        # In live mode, auto-build frame if floor+walls were labeled so artifacts are preserved.
        floor_ids = [tid for tid, rec in session.labels.items() if rec["role"] == "floor"]
        wall_ids = [
            tid
            for tid, rec in session.labels.items()
            if rec["role"] in ("wall", "left_wall", "right_wall", "back_wall", "front_wall")
            or rec["assembly"] == "wall"
        ]
        if mode_label == "agent" and floor_ids and wall_ids:
            floor_p = session.resolve_target(floor_ids[0])
            wall_ps = [session.resolve_target(wid) for wid in wall_ids]
            session.frame = build_room_frame(floor_p, wall_ps, session.up_axis)
            ops_auto: list[WallOpening] = []
            for side, wid in (
                ("left", session.frame.left_wall_id),
                ("right", session.frame.right_wall_id),
                ("back", session.frame.back_wall_id),
                ("front", session.frame.front_wall_id),
            ):
                if wid is not None:
                    ops_auto.extend(
                        detect_wall_openings(session.resolve_target(wid), side, session.frame)
                    )
            session.openings = tuple(ops_auto)
            roles_auto: dict[str, list[str]] = {"floor": floor_ids, "wall": wall_ids}
            for tid, rec in session.labels.items():
                r = rec["role"]
                if r not in ("floor", "wall", "left_wall", "right_wall", "back_wall", "front_wall"):
                    if "#" not in tid:
                        roles_auto.setdefault(r, []).append(tid)
            session.room_params = export_room_params(
                session.scene,
                session.frame,
                session.openings,
                roles_auto,
            )
        elif mode_label != "agent":
            raise RuntimeError("Task 09 completed without building room frame via build_room_map.")
        else:
            fail_record = {
                "task": "t09",
                "variant": variant,
                "mode": mode_label,
                "model": active_model,
                "run_id": out_dir.name,
                "turns": res.turns,
                "elapsed_s": round(time.perf_counter() - t0, 3),
                "identified_count": len(session.labels),
                "unknown_count": sum(1 for r in session.labels.values() if r["role"] == "unknown"),
                "provenance": provenance,
                "reference": f"t09 ({variant}): pure-geometry roles + host walls + room_params",
                "passed_acceptance": False,
                "failure_reason": provenance_error or "missing_build_room_map",
            }
            (out_dir / "result.json").write_text(
                json.dumps(fail_record, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return fail_record

    # Build final roles & identification records directly from session.labels
    roles_out: dict[str, list[str]] = {}
    idents_out: list[dict[str, Any]] = []
    for tid, rec in session.labels.items():
        src_id = tid.split("#", 1)[0]
        entry = {
            "target_id": tid,
            "source_part_id": src_id,
            "is_subregion": "#" in tid,
            "role": rec["role"],
            "assembly": rec["assembly"],
            "host_wall_side": rec["host_wall_side"],
            "evidence": rec["evidence"],
            "missing_info": rec["missing_info"],
        }
        idents_out.append(entry)
        if rec["role"] in ("left_wall", "right_wall", "back_wall", "front_wall"):
            roles_out.setdefault("wall", []).append(tid)
        else:
            roles_out.setdefault(rec["role"], []).append(tid)

    scene_graph = build_scene_graph(
        scene=scene,
        facts=facts,
        room_group_id=room_gid,
        frame=session.frame,
        openings=session.openings,
        identifications=idents_out,
    )
    spatial_map_payload = {
        "room_group_id": room_gid,
        "frame": session.frame.to_dict(),
        "openings": [o.to_dict() for o in session.openings],
        "identifications": idents_out,
        "roles": roles_out,
        "scene_graph": scene_graph.to_dict(),
    }
    (out_dir / "spatial_map.json").write_text(
        json.dumps(spatial_map_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (out_dir / "room_params.json").write_text(
        json.dumps(session.room_params, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Always render/check fresh V1 views if visual_check_v1 wasn't run during this session
    views_dir = out_dir / "views"
    if not session.last_v1_views:
        room_parts_list = [scene.get(pf.part_id) for pf in facts.parts_in_group(room_gid)]
        v1_paths = render_room_v1_views(room_parts_list, session.frame, views_dir, prefix="v1")
        v1_claims = [
            f"Part {roles_out.get('chair', ['?'])[0]} is the chair resting on the floor.",
            "+u points toward the right wall; +v points inward toward the back wall.",
        ]
        if no_vision:
            v1_check = {"status": "skipped", "reason": "disabled_by_flag", "verdicts": []}
        else:
            v1_check = visual_check_claims(v1_paths["perspective"], v1_claims, model=model)
        (views_dir / "v1_visual_check.json").write_text(
            json.dumps(v1_check, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        v1_check = json.loads((views_dir / "v1_visual_check.json").read_text(encoding="utf-8"))

    rp = session.room_params
    if expected_room_dims is not None:
        exp_w, exp_d, exp_h, exp_t = expected_room_dims
        dims_ok = (
            abs(rp["net_width_m"] - exp_w) <= LEN_TOL
            and abs(rp["net_depth_m"] - exp_d) <= LEN_TOL
            and abs(rp["wall_height_m"] - exp_h) <= LEN_TOL
            and abs(rp["wall_thickness_m"] - exp_t) <= LEN_TOL
        )
    else:
        dims_ok = rp["net_width_m"] > 0.5 and rp["net_depth_m"] > 0.5 and rp["wall_height_m"] > 1.5

    if variant == "merged_mesh":
        sub_roles = {i["role"] for i in idents_out if i["is_subregion"]}
        passed = (
            not provenance_error
            and dims_ok
            and "window_frame" in sub_roles
            and "picture_frame" in sub_roles
        )
        fail_reason = (
            ""
            if passed
            else (
                provenance_error[:120]
                if provenance_error
                else "merged_subregions_not_identified"
            )
        )
    elif variant == "floating_unknown":
        unknown_items = [i for i in idents_out if i["role"] == "unknown" and i["missing_info"]]
        passed = not provenance_error and dims_ok and len(unknown_items) >= 1
        fail_reason = (
            ""
            if passed
            else (
                provenance_error[:120] if provenance_error else "floating_frame_not_marked_unknown"
            )
        )
    else:
        passed = not provenance_error and dims_ok and len(idents_out) >= 4
        fail_reason = (
            ""
            if passed
            else (provenance_error[:120] if provenance_error else "room_params_out_of_tolerance")
        )

    record = {
        "task": "t09",
        "variant": variant,
        "mode": mode_label,
        "model": active_model,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "identified_count": len(idents_out),
        "unknown_count": sum(1 for i in idents_out if i["role"] == "unknown"),
        "roles": roles_out,
        "identifications": idents_out,
        "room_params_summary": {
            "net_width_m": rp["net_width_m"],
            "net_depth_m": rp["net_depth_m"],
            "wall_height_m": rp["wall_height_m"],
            "wall_thickness_m": rp["wall_thickness_m"],
        },
        "v1_visual_check": v1_check["status"],
        "provenance": provenance,
        "reference": f"t09 ({variant}): pure-geometry roles + host walls + room_params ±1mm",
        "passed_acceptance": passed,
        "failure_reason": fail_reason,
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
