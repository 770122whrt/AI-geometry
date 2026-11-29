"""Task 08 driver: continuous 0->90 deg inward door + handle rigid sweep against chair."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, Field

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    ReplayProvider,
    ToolCall,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    make_finish_tool,
)
from aigeo.facts import SceneFacts, extract_scene_facts
from aigeo.io import RawPart, RawScene, extract_official_glb, load_glb
from aigeo.kernel import (
    ANG_RES_DEG,
    LEN_TOL,
    NORMAL_DOT_TOL,
    VOL_EPS,
    footprint_center_uv,
    project_mesh_footprint,
)
from aigeo.spatial_map import (
    BranchStore,
    RoomFrame,
    WallOpening,
    load_spatial_map,
    place_part_at_uv,
    rotational_sweep_collision,
)
from aigeo.tasks.report import verify_report_provenance
from aigeo.tasks.t09 import identify_room_pure_geometry

STATE2_TARGET_UV: tuple[float, float] = (0.55, 0.95)
SWEEP_START_DEG: float = 0.0
SWEEP_END_DEG: float = 90.0
SWEEP_STEP_DEG: float = 0.5
BISECT_TOL_DEG: float = 0.005


@dataclass(frozen=True)
class DoorHingeKinematics:
    """Pure-geometry hinge centerline, closed 0 deg direction, and inward 0->90 deg sweep."""

    door_leaf_id: str
    door_handle_id: str | None
    host_wall_id: str
    host_wall_side: str
    hinge_pivot_world: NDArray[np.float64]
    hinge_pivot_local_uvh: tuple[float, float, float]
    sweep_axis_world: NDArray[np.float64]
    leaf_dir_closed: NDArray[np.float64]
    wall_inward_dir: NDArray[np.float64]
    orig_angle_deg: float
    leaf_width_m: float
    leaf_thickness_m: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "door_leaf_id": self.door_leaf_id,
            "door_handle_id": self.door_handle_id,
            "host_wall_id": self.host_wall_id,
            "host_wall_side": self.host_wall_side,
            "hinge_pivot_world_m": [round(float(x), 6) for x in self.hinge_pivot_world],
            "hinge_pivot_local_uvh_m": [round(float(x), 6) for x in self.hinge_pivot_local_uvh],
            "sweep_axis_world": [round(float(x), 6) for x in self.sweep_axis_world],
            "orig_angle_deg": round(float(self.orig_angle_deg), 4),
            "leaf_width_m": round(float(self.leaf_width_m), 6),
            "leaf_thickness_m": round(float(self.leaf_thickness_m), 6),
        }


def _dominant_horizontal_normal(
    part: RawPart,
    up_axis: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Extract area-weighted dominant planar normal perpendicular to up_axis."""
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    mesh = part.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    horiz_mask = (np.abs(normals @ up) < 0.2) & (areas > 1e-9)
    if not np.any(horiz_mask):
        raise ValueError(f"Part {part.part_id} has no predominantly horizontal planar faces.")

    proj = normals[horiz_mask] - (normals[horiz_mask] @ up)[:, None] * up[None, :]
    norms = np.linalg.norm(proj, axis=1, keepdims=True)
    valid = norms[:, 0] > 1e-9
    proj = proj[valid] / norms[valid]
    h_areas = areas[horiz_mask][valid]

    clusters_n: list[NDArray[np.float64]] = []
    clusters_a: list[float] = []
    for n, a in zip(proj, h_areas, strict=True):
        matched = False
        for idx, cn in enumerate(clusters_n):
            dot = float(np.dot(cn, n))
            if abs(dot) >= NORMAL_DOT_TOL:
                aligned = n if dot >= 0.0 else -n
                new_a = clusters_a[idx] + float(a)
                avg = cn * clusters_a[idx] + aligned * float(a)
                avg_norm = float(np.linalg.norm(avg))
                if avg_norm > 1e-12:
                    clusters_n[idx] = avg / avg_norm
                clusters_a[idx] = new_a
                matched = True
                break
        if not matched:
            clusters_n.append(n.copy())
            clusters_a.append(float(a))

    best = clusters_n[int(np.argmax(clusters_a))]
    return best / np.linalg.norm(best)


def extract_door_hinge_kinematics(
    door_leaf: RawPart,
    door_handle: RawPart | None,
    door_opening: WallOpening,
    frame: RoomFrame,
) -> DoorHingeKinematics:
    """Derive vertical hinge centerline, 0 deg closed direction, and inward 0->90 deg sweep axis.

    Strictly follows Task 08 definition: hinge axis is the vertical centerline of the narrow
    vertical edge of the door leaf FARTHER from the door handle, passing through the leaf
    thickness midpoint.
    """
    up = np.asarray(frame.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    n_leaf = _dominant_horizontal_normal(door_leaf, up)
    t_leaf = np.cross(up, n_leaf)
    t_leaf = t_leaf / np.linalg.norm(t_leaf)

    s_proj = door_leaf.vertices @ t_leaf
    q_proj = door_leaf.vertices @ n_leaf
    h_proj = door_leaf.vertices @ up
    s_min, s_max = float(s_proj.min()), float(s_proj.max())
    q_min, q_max = float(q_proj.min()), float(q_proj.max())
    h_min, h_max = float(h_proj.min()), float(h_proj.max())

    q_mid = 0.5 * (q_min + q_max)
    h_mid = 0.5 * (h_min + h_max)
    edge0 = s_min * t_leaf + q_mid * n_leaf + h_mid * up
    edge1 = s_max * t_leaf + q_mid * n_leaf + h_mid * up

    p0_w = frame.local_to_world(
        np.array([[door_opening.threshold_p0_uv[0], door_opening.threshold_p0_uv[1], 0.0]])
    )[0]
    p1_w = frame.local_to_world(
        np.array([[door_opening.threshold_p1_uv[0], door_opening.threshold_p1_uv[1], 0.0]])
    )[0]
    op_center_w = 0.5 * (p0_w + p1_w)

    if door_handle is not None:
        handle_c = np.asarray(door_handle.to_trimesh().centroid, dtype=np.float64)
        # Measure horizontal distance orthogonal to up_axis to select the edge FARTHER from handle
        d0 = float(np.linalg.norm((edge0 - handle_c) - float(np.dot(edge0 - handle_c, up)) * up))
        d1 = float(np.linalg.norm((edge1 - handle_c) - float(np.dot(edge1 - handle_c, up)) * up))
        if d0 >= d1:
            hinge_pivot = edge0
            leaf_dir_orig = t_leaf
        else:
            hinge_pivot = edge1
            leaf_dir_orig = -t_leaf
    else:
        # Fallback if no handle mesh: pick the narrow edge closer to the opening threshold
        inward_map_fb = {
            "left": frame.u_axis,
            "right": -frame.u_axis,
            "front": frame.v_axis,
            "back": -frame.v_axis,
        }
        w_in = inward_map_fb[door_opening.wall_side]
        d0 = abs(float(np.dot(edge0 - op_center_w, w_in)))
        d1 = abs(float(np.dot(edge1 - op_center_w, w_in)))
        if d0 <= d1:
            hinge_pivot = edge0
            leaf_dir_orig = t_leaf
        else:
            hinge_pivot = edge1
            leaf_dir_orig = -t_leaf

    wall_tangent = p1_w - p0_w
    wall_tangent = wall_tangent / np.linalg.norm(wall_tangent)
    leaf_dir_closed = (
        wall_tangent
        if float(np.dot(op_center_w - hinge_pivot, wall_tangent)) >= 0.0
        else -wall_tangent
    )

    inward_by_side = {
        "left": frame.u_axis,
        "right": -frame.u_axis,
        "front": frame.v_axis,
        "back": -frame.v_axis,
    }
    wall_inward = inward_by_side[door_opening.wall_side]
    wall_inward = wall_inward / np.linalg.norm(wall_inward)

    # Right-hand rotation around sweep_axis moves leaf_dir_closed (0 deg) -> wall_inward (+90 deg)
    sweep_sign = 1.0 if float(np.dot(np.cross(up, leaf_dir_closed), wall_inward)) > 0.0 else -1.0
    sweep_axis = sweep_sign * up

    orig_angle_deg = math.degrees(
        math.atan2(
            float(np.dot(leaf_dir_orig, wall_inward)),
            float(np.dot(leaf_dir_orig, leaf_dir_closed)),
        )
    )
    hinge_local = frame.world_to_local(hinge_pivot[None, :])[0]

    return DoorHingeKinematics(
        door_leaf_id=door_leaf.part_id,
        door_handle_id=door_handle.part_id if door_handle is not None else None,
        host_wall_id=door_opening.wall_part_id,
        host_wall_side=door_opening.wall_side,
        hinge_pivot_world=hinge_pivot,
        hinge_pivot_local_uvh=(
            float(hinge_local[0]),
            float(hinge_local[1]),
            float(hinge_local[2]),
        ),
        sweep_axis_world=sweep_axis,
        leaf_dir_closed=leaf_dir_closed,
        wall_inward_dir=wall_inward,
        orig_angle_deg=orig_angle_deg,
        leaf_width_m=s_max - s_min,
        leaf_thickness_m=q_max - q_min,
    )


def _format_part_sweep(pair: dict[str, Any]) -> dict[str, Any]:
    first_contact = pair["first_contact_angle_deg"]
    intervals = [[round(a, 4), round(b, 4)] for a, b in pair["overlap_intervals_deg"]]
    return {
        "part_id": pair["moving_part_id"],
        "sampled_angles_count": pair["sampled_angles_count"],
        "first_contact_angle_deg": first_contact,
        "first_contact_angle_1dp_deg": round(first_contact, 1)
        if first_contact is not None
        else None,
        "overlap_intervals_deg": intervals,
        "overlap_intervals_1dp_deg": [[round(a, 1), round(b, 1)] for a, b in intervals],
        "has_contact": pair["has_contact"],
        "has_overlap": pair["has_overlap"],
        "max_overlap_volume_m3": pair["max_overlap_volume_m3"],
        "min_surface_gap_m": pair["min_clearance_m"],
        "min_surface_gap_angle_deg": pair["min_clearance_angle_deg"],
    }


def sweep_door_against_chair(
    door_leaf: RawPart,
    door_handle: RawPart | None,
    chair: RawPart,
    kin: DoorHingeKinematics,
    *,
    start_deg: float = SWEEP_START_DEG,
    end_deg: float = SWEEP_END_DEG,
    step_deg: float = SWEEP_STEP_DEG,
    bisect_tol_deg: float = BISECT_TOL_DEG,
) -> dict[str, Any]:
    """Sweep the full door assembly and expose its two part-specific reports."""
    moving = [door_leaf] if door_handle is None else [door_leaf, door_handle]
    result = rotational_sweep_collision(
        moving,
        chair,
        kin.hinge_pivot_world,
        kin.sweep_axis_world,
        start_deg,
        end_deg,
        step_deg=step_deg,
        refine_tol_deg=bisect_tol_deg,
        current_angle_deg=kin.orig_angle_deg,
    )
    leaf_res = _format_part_sweep(result["per_pair"][0])
    if door_handle is not None:
        handle_res = _format_part_sweep(result["per_pair"][1])
    else:
        handle_res = {
            "part_id": None,
            "sampled_angles_count": math.ceil(abs(end_deg - start_deg) / step_deg) + 1,
            "first_contact_angle_deg": None,
            "first_contact_angle_1dp_deg": None,
            "overlap_intervals_deg": [],
            "overlap_intervals_1dp_deg": [],
            "has_contact": False,
            "has_overlap": False,
            "max_overlap_volume_m3": 0.0,
            "min_surface_gap_m": None,
            "min_surface_gap_angle_deg": None,
        }

    lc = leaf_res["first_contact_angle_deg"]
    hc = handle_res["first_contact_angle_deg"]
    contact_id = result["contact_moving_part_id"]
    if lc is not None and hc is not None and abs(lc - hc) <= bisect_tol_deg:
        contact_trigger = "both"
    elif contact_id == door_leaf.part_id:
        contact_trigger = "door_leaf"
    elif contact_id is not None:
        contact_trigger = "door_handle"
    else:
        contact_trigger = "none"
    overlap_triggers = [
        role
        for role, pair in (("door_leaf", leaf_res), ("door_handle", handle_res))
        if pair["has_overlap"]
    ]

    return {
        "sweep_start_deg": start_deg,
        "sweep_end_deg": end_deg,
        "sweep_step_deg": step_deg,
        "bisect_tol_deg": bisect_tol_deg,
        "angle_res_deg": ANG_RES_DEG,
        "vol_eps_m3": VOL_EPS,
        "len_tol_m": LEN_TOL,
        "first_contact_angle_deg": result["first_contact_angle_deg"],
        "first_contact_angle_1dp_deg": result["first_contact_angle_1dp_deg"],
        "contact_trigger": contact_trigger,
        "overlap_intervals_deg": [
            [round(a, 4), round(b, 4)] for a, b in result["overlap_intervals_deg"]
        ],
        "overlap_intervals_1dp_deg": result["overlap_intervals_1dp_deg"],
        "overlap_triggers": overlap_triggers,
        "has_contact": result["has_contact"],
        "has_overlap": result["has_overlap"],
        "min_surface_gap_m": result["min_clearance_m"],
        "max_overlap_volume_m3": result["max_overlap_volume_m3"],
        "door_leaf": leaf_res,
        "door_handle": handle_res,
    }


@dataclass
class T08Session:
    """Mutable branch-aware session for Task 08 door-swing interference analysis."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    frame: RoomFrame
    openings: tuple[WallOpening, ...]
    roles: dict[str, list[str]]
    kinematics: DoorHingeKinematics
    state_results: dict[str, dict[str, Any]] = field(default_factory=dict)


class _PrepareStateParams(BaseModel):
    branch_id: str = Field(
        ..., min_length=1, description="Forked branch name ('state1' or 'state2')"
    )
    target_u_m: float | None = Field(
        default=None, description="Optional target chair footprint u (m)"
    )
    target_v_m: float | None = Field(
        default=None, description="Optional target chair footprint v (m)"
    )


class _SweepDoorParams(BaseModel):
    branch_id: str = Field(..., min_length=1, description="Branch on which to run door 0->90 sweep")
    step_deg: float = Field(default=SWEEP_STEP_DEG, gt=0.0, le=5.0)
    bisect_tol_deg: float = Field(default=BISECT_TOL_DEG, gt=0.0, le=0.05)


def _make_t08_tools() -> list[AgentTool]:
    def _exec_prepare_state(params: _PrepareStateParams, sess: T08Session) -> ToolOutput:
        sess.branches.fork("main", params.branch_id, note=f"t08 {params.branch_id}")
        chair_id = sess.roles["chair"][0]
        chair = sess.branches.get_part(params.branch_id, chair_id)
        moved = False
        if params.target_u_m is not None and params.target_v_m is not None:
            chair = place_part_at_uv(chair, sess.frame, params.target_u_m, params.target_v_m)
            sess.branches.set_part(params.branch_id, chair)
            moved = True

        fp = project_mesh_footprint(
            chair.vertices, chair.faces, sess.frame.origin, sess.frame.u_axis, sess.frame.v_axis
        )
        cu, cv = footprint_center_uv(fp)
        chair_h_min = float(((chair.vertices - sess.frame.origin) @ sess.frame.up_axis).min())
        details = {
            "branch_id": params.branch_id,
            "chair_part_id": chair_id,
            "moved": moved,
            "chair_center_u_m": round(float(cu), 6),
            "chair_center_v_m": round(float(cv), 6),
            "chair_floor_offset_m": round(float(chair_h_min), 6),
            "door_geometry": sess.kinematics.to_dict(),
        }
        return ToolOutput(
            content=(
                f"Prepared '{params.branch_id}': chair ({chair_id}) center=({cu:.4f}, {cv:.4f}) m, "
                f"h_min={chair_h_min:.5f} m, "
                f"door orig_angle={sess.kinematics.orig_angle_deg:.3f} deg."
            ),
            details=details,
        )

    def _exec_sweep(params: _SweepDoorParams, sess: T08Session) -> ToolOutput:
        chair_id = sess.roles["chair"][0]
        leaf_id = sess.kinematics.door_leaf_id
        handle_id = sess.kinematics.door_handle_id

        chair = sess.branches.get_part(params.branch_id, chair_id)
        door_leaf = sess.branches.get_part(params.branch_id, leaf_id)
        door_handle = sess.branches.get_part(params.branch_id, handle_id) if handle_id else None

        res = sweep_door_against_chair(
            door_leaf,
            door_handle,
            chair,
            sess.kinematics,
            step_deg=params.step_deg,
            bisect_tol_deg=params.bisect_tol_deg,
        )
        fp = project_mesh_footprint(
            chair.vertices, chair.faces, sess.frame.origin, sess.frame.u_axis, sess.frame.v_axis
        )
        cu, cv = footprint_center_uv(fp)
        details: dict[str, Any] = {
            "branch_id": params.branch_id,
            "chair_part_id": chair_id,
            "chair_center_u_m": round(float(cu), 6),
            "chair_center_v_m": round(float(cv), 6),
            "door_geometry": sess.kinematics.to_dict(),
            **res,
        }
        sess.state_results[params.branch_id] = details
        fc_str = (
            f"{details['first_contact_angle_1dp_deg']:.1f} deg ({details['contact_trigger']})"
            if details["first_contact_angle_deg"] is not None
            else "none"
        )
        iv_str = (
            ", ".join(f"[{a:.1f}, {b:.1f}] deg" for a, b in details["overlap_intervals_1dp_deg"])
            if details["overlap_intervals_deg"]
            else "none"
        )
        return ToolOutput(
            content=(
                f"Sweep [{params.branch_id}] 0->90 deg (step={params.step_deg} deg, "
                f"bisect<={params.bisect_tol_deg} deg): first_contact={fc_str}, "
                f"overlap_intervals={iv_str}, min_gap={details['min_surface_gap_m']:.4f} m."
            ),
            details=details,
        )

    return [
        AgentTool(
            name="prepare_t08_state",
            label="Prepare Task 08 Branch",
            description=(
                "Fork an independent room branch from main, optionally moving the chair footprint "
                "center to (target_u_m, target_v_m) with feet resting on the floor."
            ),
            params=_PrepareStateParams,
            execute=_exec_prepare_state,
            mutates=True,
        ),
        AgentTool(
            name="sweep_door_opening",
            label="Sweep Door 0 to 90 deg",
            description=(
                "Rigidly sweep door_leaf + door_handle together from 0 deg (closed) to 90 deg "
                "(open inward) around the hinge vertical centerline with uniform sampling + "
                "bisection refinement, reporting first contact angle and solid overlap intervals."
            ),
            params=_SweepDoorParams,
            execute=_exec_sweep,
            mutates=False,
        ),
        make_finish_tool(),
    ]


def _format_state_section(
    title: str,
    prep_cid: str,
    sweep_cid: str,
    det: dict[str, Any],
) -> list[str]:
    fc = det["first_contact_angle_deg"]
    fc_1dp = det["first_contact_angle_1dp_deg"]
    ivs = det["overlap_intervals_deg"]
    ivs_1dp = det["overlap_intervals_1dp_deg"]
    leaf = det["door_leaf"]
    handle = det["door_handle"]

    fc_text = (
        f"**`{fc_1dp:.1f}°`**（二分精化值 `{fc:.2f}°`，触发部件：`{det['contact_trigger']}`）"
        if fc is not None
        else "**无**（全程最小三维表面间距 `{gap:.4f}` m）".format(gap=det["min_surface_gap_m"])
    )
    if ivs:
        iv_text = "、".join(
            f"**`[{a1:.1f}°, {b1:.1f}°]`**（二分精化 `[{a:.2f}°, {b:.2f}°]`）"
            for (a1, b1), (a, b) in zip(ivs_1dp, ivs, strict=True)
        )
        triggers_str = ", ".join(det["overlap_triggers"])
        iv_text += (
            f"（触发部件：`{triggers_str}`，"
            f"最大重叠体积 `{det['max_overlap_volume_m3']:.7f}` m³）"
        )
    else:
        iv_text = "**无**"

    leaf_fc_str = (
        f"`{leaf['first_contact_angle_1dp_deg']:.1f}°` (`{leaf['first_contact_angle_deg']:.2f}°`)"
        if leaf["first_contact_angle_deg"] is not None
        else "无"
    )
    leaf_iv_str = (
        ", ".join(f"`[{a:.1f}°, {b:.1f}°]`" for a, b in leaf["overlap_intervals_1dp_deg"])
        if leaf["overlap_intervals_deg"]
        else "无"
    )
    handle_fc_str = (
        f"`{handle['first_contact_angle_1dp_deg']:.1f}°` "
        f"(`{handle['first_contact_angle_deg']:.2f}°`)"
        if handle["first_contact_angle_deg"] is not None
        else "无"
    )
    handle_iv_str = (
        ", ".join(f"`[{a:.1f}°, {b:.1f}°]`" for a, b in handle["overlap_intervals_1dp_deg"])
        if handle["overlap_intervals_deg"]
        else "无"
    )
    handle_gap_str = (
        f"`{handle['min_surface_gap_m']:.4f}` m"
        if handle["min_surface_gap_m"] is not None
        else "无把手部件"
    )

    return [
        f"## {title}",
        f"- 分支：`{det['branch_id']}`，椅子（`{det['chair_part_id']}`）占地中心："
        f"`({det['chair_center_u_m']:.4f}, {det['chair_center_v_m']:.4f})` m "
        f"[#{prep_cid}, #{sweep_cid}]",
        f"- 首次碰到椅子角度：{fc_text} [#{sweep_cid}]",
        f"- 发生实体重叠的角度区间：{iv_text} [#{sweep_cid}]",
        f"- 分部件明细：门扇（`{leaf['part_id']}`）首次接触={leaf_fc_str}、重叠区间={leaf_iv_str}、"
        f"最小间距 `{leaf['min_surface_gap_m']:.4f}` m；"
        f"门把手（`{handle['part_id']}`）首次接触={handle_fc_str}、重叠区间={handle_iv_str}、"
        f"最小间距 {handle_gap_str} [#{sweep_cid}]",
        "",
    ]


def _build_t08_report(
    *,
    variant: str,
    s1_prep_cid: str,
    s2_prep_cid: str,
    s1_sweep_cid: str,
    s2_sweep_cid: str,
    s1_det: dict[str, Any],
    s2_det: dict[str, Any],
) -> str:
    dg = s1_det["door_geometry"]
    h_uvh = dg["hinge_pivot_local_uvh_m"]
    lines = [
        f"# Task 08 开门连续扫掠碰撞与实体重叠检查报告（{variant}）",
        "",
        "## 铰链转轴、闭合零位与连续扫掠方法",
        f"- 几何识别部件：门扇 `{dg['door_leaf_id']}`（宽 `{dg['leaf_width_m']:.4f}` m、"
        f"厚 `{dg['leaf_thickness_m']:.4f}` m）、门把手 `{dg['door_handle_id']}`、"
        f"宿主门墙 `{dg['host_wall_id']}`（`{dg['host_wall_side']}` 侧） [#{s1_sweep_cid}]",
        f"- 铰链竖直中心线：取门扇远离门把手一侧竖直窄面厚度中点，"
        f"房间局部坐标 `(u={h_uvh[0]:.4f}, v={h_uvh[1]:.4f})` m；"
        f"原始模型中门扇相对闭合位置（`{s1_det['sweep_start_deg']:.1f}°`）向室内打开角为 "
        f"`{dg['orig_angle_deg']:.2f}°` [#{s1_sweep_cid}]",
        f"- 检查方法：在两个独立分支副本上，将门扇与门把手作为刚体绕铰链竖直轴从 "
        f"`{s1_det['sweep_start_deg']:.1f}°` 向室内连续旋转至 `{s1_det['sweep_end_deg']:.1f}°`；"
        f"以 `{s1_det['sweep_step_deg']:.1f}°` 为初始步长，按 AABB 或精确表面距离下界"
        "保守细分未排除接触的区间"
        f"（门扇共采样 `{s1_det['door_leaf']['sampled_angles_count']}` 个角度）。"
        "网格间距用 `mesh_surface_distance` 计算，实体重叠用 "
        f"`manifold3d` 布尔交体积（重叠阈值 `{s1_det['vol_eps_m3']:.7f}` m³）。"
        f"对已观测到的接触与重叠边界二分至 `<= {s1_det['bisect_tol_deg']:.3f}°`，"
        f"按 `{s1_det['angle_res_deg']:.1f}°` 报告 [#{s1_sweep_cid}]。",
        "",
    ]
    lines.extend(
        _format_state_section("1. 状态 1（椅子原始位置）", s1_prep_cid, s1_sweep_cid, s1_det)
    )
    lines.extend(
        _format_state_section("2. 状态 2（椅子移至目标位置）", s2_prep_cid, s2_sweep_cid, s2_det)
    )
    return "\n".join(lines)


def _resolve_room_for_t08(
    scene: RawScene,
    facts: SceneFacts,
    spatial_map_path: Path | None,
) -> tuple[RoomFrame, tuple[WallOpening, ...], dict[str, list[str]]]:
    if spatial_map_path is not None:
        frame, openings, roles, _raw = load_spatial_map(spatial_map_path)
        return frame, openings, roles
    frame, openings, _idents, roles = identify_room_pure_geometry(scene, facts)
    return frame, openings, roles


def run_t08(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    spatial_map_path: Path | None = None,
    state2_uv: tuple[float, float] = STATE2_TARGET_UV,
    step_deg: float = SWEEP_STEP_DEG,
    bisect_tol_deg: float = BISECT_TOL_DEG,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
) -> dict[str, Any]:
    """Run Task 08 (continuous 0->90 deg inward door+handle sweep on State 1 & State 2)."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)

    facts = extract_scene_facts(scene)
    frame, openings, roles = _resolve_room_for_t08(scene, facts, spatial_map_path)

    door_openings = [o for o in openings if o.touches_floor]
    if not door_openings:
        raise RuntimeError("No floor-touching door opening detected for Task 08.")
    door_op = door_openings[0]

    door_leaf = scene.get(roles["door_leaf"][0])
    door_handle = scene.get(roles["door_handle"][0]) if roles.get("door_handle") else None
    kin = extract_door_hinge_kinematics(door_leaf, door_handle, door_op, frame)

    session = T08Session(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        frame=frame,
        openings=openings,
        roles=roles,
        kinematics=kin,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t08_tools()

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:
        u2, v2 = float(state2_uv[0]), float(state2_uv[1])

        class _DynamicT08Provider:
            def __init__(self) -> None:
                self._step = 0

            def complete(self, _model: str, ctx_in: Context) -> AssistantMessage:
                self._step += 1
                if self._step == 1:
                    return AssistantMessage(
                        text=(
                            "Forking independent branches for state1 (original) "
                            "and state2 (moved chair)."
                        ),
                        tool_calls=(
                            ToolCall(
                                call_id="prep_1",
                                name="prepare_t08_state",
                                arguments={"branch_id": "state1"},
                            ),
                            ToolCall(
                                call_id="prep_2",
                                name="prepare_t08_state",
                                arguments={
                                    "branch_id": "state2",
                                    "target_u_m": u2,
                                    "target_v_m": v2,
                                },
                            ),
                        ),
                        model="scripted-t08",
                    )
                if self._step == 2:
                    return AssistantMessage(
                        text=(
                            "Running continuous 0->90 deg door+handle sweep "
                            "with bisection on both states."
                        ),
                        tool_calls=(
                            ToolCall(
                                call_id="sw_1",
                                name="sweep_door_opening",
                                arguments={
                                    "branch_id": "state1",
                                    "step_deg": step_deg,
                                    "bisect_tol_deg": bisect_tol_deg,
                                },
                            ),
                            ToolCall(
                                call_id="sw_2",
                                name="sweep_door_opening",
                                arguments={
                                    "branch_id": "state2",
                                    "step_deg": step_deg,
                                    "bisect_tol_deg": bisect_tol_deg,
                                },
                            ),
                        ),
                        model="scripted-t08",
                    )

                det_map = {
                    m.call_id: m.details
                    for m in ctx_in.messages
                    if hasattr(m, "call_id") and hasattr(m, "details")
                }
                s1 = det_map["sw_1"]
                s2 = det_map["sw_2"]
                report_md = _build_t08_report(
                    variant=variant,
                    s1_prep_cid="prep_1",
                    s2_prep_cid="prep_2",
                    s1_sweep_cid="sw_1",
                    s2_sweep_cid="sw_2",
                    s1_det=s1,
                    s2_det=s2,
                )
                return AssistantMessage(
                    text="Submitting verified Task 08 report.",
                    tool_calls=(
                        ToolCall(
                            call_id="fin_1",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t08 ({variant}): "
                                    f"state1_contact={s1['first_contact_angle_1dp_deg']}, "
                                    f"state2_contact={s2['first_contact_angle_1dp_deg']}, "
                                    f"state2_overlaps={s2['overlap_intervals_1dp_deg']}"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t08",
                )

        provider = _DynamicT08Provider()
        mode_label = "scripted"

    ctx = Context(
        system_prompt=(
            "You are AI-Geometry Agent. Prepare independent branches for state1 and state2, "
            "sweep door+handle continuously from 0 to 90 deg with bisection, and cite [#call_id]."
        ),
        messages=[
            UserMessage.from_text(
                "Run Task 08: sweep door+handle 0->90 deg on state1 (original) "
                f"and state2 (uv={state2_uv})."
            )
        ],
        tools=tools,
    )
    res = agent_loop(
        ctx,
        provider,
        session,
        model=mode_label,
        emit=writer.emit,
        verify_replay_hashes=verify_hashes,
    )
    if not res.finished or not res.finish_report:
        raise RuntimeError(f"Task 08 failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    sweep_by_branch = {
        det["branch_id"]: det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "sweep_door_opening"
    }
    state1 = sweep_by_branch["state1"]
    state2 = sweep_by_branch["state2"]

    # Acceptance: valid kinematics (orig door angle in (0, 90)), full sweep ran on both branches,
    # state2 chair placed within LEN_TOL of target, and contact/overlap consistency holds.
    u2_t, v2_t = float(state2_uv[0]), float(state2_uv[1])
    state2_placed_ok = (
        abs(float(state2["chair_center_u_m"]) - u2_t) <= LEN_TOL
        and abs(float(state2["chair_center_v_m"]) - v2_t) <= LEN_TOL
    )
    kin_ok = 0.0 < float(kin.orig_angle_deg) < 90.0
    consistency_ok = all(
        (not st["has_overlap"])
        or (
            st["first_contact_angle_deg"] is not None
            and float(st["first_contact_angle_deg"])
            <= float(st["overlap_intervals_deg"][0][0]) + 0.05
        )
        for st in (state1, state2)
    )
    passed = kin_ok and state2_placed_ok and consistency_ok

    record: dict[str, Any] = {
        "task": "t08",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "door_geometry": kin.to_dict(),
        "state1": state1,
        "state2": state2,
        "provenance": provenance,
        "reference": (
            f"orig_door_angle={kin.orig_angle_deg:.2f} deg; "
            f"state1_contact={state1['first_contact_angle_1dp_deg']}; "
            f"state2_contact={state2['first_contact_angle_1dp_deg']}, "
            f"state2_overlaps={state2['overlap_intervals_1dp_deg']}"
        ),
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "t08_acceptance_failed",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
