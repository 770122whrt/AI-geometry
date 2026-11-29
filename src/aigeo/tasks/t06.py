"""Task 06 driver: parametric room widening, equal-area circular window, and continuous re-widening.

Implements a reusable ``ParametricRoomModel`` driven by ``(net_width_m, window_shape)`` in room
local ``(u, v, up)`` coordinates (derived purely from geometry via ``RoomFrame``). All edits run
continuously on ONE forked branch (FAQ #1) and are verified both geometrically and via independent
subprocess GLB reload (``validate_glb_batch_in_subprocess``).
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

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
from aigeo.io import GLTF_UP_AXIS, RawPart, RawScene, extract_official_glb, load_glb
from aigeo.kernel import (
    LEN_TOL,
    export_part_glb,
    export_parts_glb,
    validate_glb_batch_in_subprocess,
)
from aigeo.spatial_map import (
    BranchStore,
    RoomFrame,
    WallOpening,
    load_spatial_map,
)
from aigeo.spatial_map.motion import DEFAULT_CIRCULAR_SEGMENTS, ParametricEnclosureModel
from aigeo.spatial_map.motion import EnclosureBaselineSpec as RoomBaselineSpec
from aigeo.tasks.report import verify_report_provenance
from aigeo.tasks.t09 import identify_room_pure_geometry

WindowShape = Literal["square", "circle"]


def _fmt_width_tag(width_m: float) -> str:
    """Format a width in meters for clean GLB filenames (e.g. 6.0 -> '6_0', 5.4 -> '5_4')."""
    if abs(width_m * 10.0 - round(width_m * 10.0)) < 1e-6:
        return f"{width_m:.1f}".replace(".", "_")
    return f"{width_m:.3f}".rstrip("0").rstrip(".").replace(".", "_")


@dataclass(frozen=True)
class ParametricRoomState:
    """Generated geometry snapshot for a given (net_width_m, window_shape) parameter vector."""

    net_width_m: float
    window_shape: WindowShape
    parts: dict[str, RawPart]
    updated_part_ids: tuple[str, ...]


class ParametricRoomModel:
    """Expose the parametric enclosure through the task's square/circle interface."""

    def __init__(
        self,
        *,
        baseline_frame: RoomFrame,
        baseline_parts: dict[str, RawPart],
        spec: RoomBaselineSpec,
        circular_segments: int = DEFAULT_CIRCULAR_SEGMENTS,
    ) -> None:
        self._enclosure = ParametricEnclosureModel(
            baseline_frame=baseline_frame,
            baseline_parts=baseline_parts,
            spec=spec,
            circular_segments=circular_segments,
        )
        self.baseline_frame = self._enclosure.baseline_frame
        self.baseline_parts = self._enclosure.baseline_parts
        self.spec = self._enclosure.spec
        self.circular_segments = self._enclosure.circular_segments
        self._current_width_m: float = spec.net_width_m
        self._current_window_shape: WindowShape = "square"
        self._history: list[dict[str, Any]] = [
            {
                "step": "baseline",
                "net_width_m": round(spec.net_width_m, 6),
                "window_shape": "square",
            }
        ]

    @property
    def current_net_width_m(self) -> float:
        return self._current_width_m

    @property
    def current_window_shape(self) -> WindowShape:
        return self._current_window_shape

    @property
    def history(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._history)

    @classmethod
    def from_scene(
        cls,
        scene: RawScene,
        frame: RoomFrame,
        openings: Sequence[WallOpening],
        roles: dict[str, list[str]],
        *,
        circular_segments: int = DEFAULT_CIRCULAR_SEGMENTS,
    ) -> ParametricRoomModel:
        """Build the reusable geometry model from measured room parts."""
        geometry = ParametricEnclosureModel.from_scene(
            scene, frame, roles, openings, circular_segments=circular_segments
        )
        return cls(
            baseline_frame=geometry.baseline_frame,
            baseline_parts=geometry.baseline_parts,
            spec=geometry.spec,
            circular_segments=geometry.circular_segments,
        )

    def validate_parameters(self, net_width_m: float, window_shape: WindowShape) -> None:
        """Validate the task's parameter names and the room constraints."""
        if window_shape not in ("square", "circle"):
            raise ValueError(f"window_shape must be 'square' or 'circle', got {window_shape!r}")
        self._enclosure.validate_parameters(net_width_m, window_shape)

    def generate(
        self,
        net_width_m: float,
        window_shape: WindowShape = "square",
    ) -> ParametricRoomState:
        """Generate the requested room geometry with the task's parameter labels."""
        self.validate_parameters(net_width_m, window_shape)
        state = self._enclosure.generate(net_width_m, window_shape)
        return ParametricRoomState(
            net_width_m=state.net_width_m,
            window_shape=window_shape,
            parts=state.parts,
            updated_part_ids=state.updated_part_ids,
        )

    def update(
        self,
        *,
        net_width_m: float | None = None,
        window_shape: WindowShape | None = None,
        step_label: str = "update",
    ) -> ParametricRoomState:
        """Continuously update one or both parameters, preserving unspecified parameters."""
        new_w = self._current_width_m if net_width_m is None else float(net_width_m)
        new_shape: WindowShape = (
            self._current_window_shape if window_shape is None else window_shape
        )
        state = self.generate(new_w, new_shape)
        self._current_width_m = new_w
        self._current_window_shape = new_shape
        self._history.append(
            {
                "step": step_label,
                "net_width_m": round(new_w, 6),
                "window_shape": new_shape,
                "window_center_u_m": round(0.5 * new_w, 6),
            }
        )
        return state

    def apply_to_branch(
        self,
        branches: BranchStore,
        branch_id: str,
        state: ParametricRoomState,
    ) -> None:
        """Write generated room parts onto the continuous working branch (never mutates 'main')."""
        for pid in state.updated_part_ids:
            branches.set_part(branch_id, state.parts[pid])

    def verify_branch_state(
        self,
        branches: BranchStore,
        branch_id: str,
        *,
        expected_width_m: float,
        expected_shape: WindowShape,
    ) -> dict[str, Any]:
        """Verify the room geometry and retain the task's shape names in its report."""
        result = self._enclosure.verify_branch_state(
            branches, branch_id, expected_width_m=expected_width_m, expected_shape=expected_shape
        )
        result["window_shape"] = expected_shape
        return result

    def to_spec_dict(self) -> dict[str, Any]:
        """Serialize complete parametric room specification & coupling equations."""
        s = self.spec
        return {
            "model_class": "aigeo.tasks.t06.ParametricRoomModel",
            "parameters": {
                "net_width_m": {
                    "type": "float",
                    "unit": "m",
                    "baseline": round(s.net_width_m, 6),
                    "current": round(self._current_width_m, 6),
                },
                "window_shape": {
                    "type": "enum['square', 'circle']",
                    "baseline": "square",
                    "current": self._current_window_shape,
                },
                "circular_segments": self.circular_segments,
                "circle_geometry": self._enclosure.to_spec_dict()["parameters"]["circle_geometry"],
            },
            "baseline_measurements": s.to_dict(),
            "coupling_rules": {
                "left_wall": "Fixed at u = 0 (unchanged, door opening & assembly preserved).",
                "chair": "Fixed relative to left wall and floor (0.0 m displacement).",
                "floor": "u in [floor_u0, floor_u1 + delta_w], depth & thickness preserved.",
                "right_wall": (
                    "Translated rigidly by +delta_w along +u; inner face at u = net_width_m."
                ),
                "picture_assembly": (
                    "Translated rigidly by +delta_w along +u to stay flush on right wall."
                ),
                "back_wall": (
                    "u in [back_u0, back_u1 + delta_w]; "
                    "window opening centered at u = net_width_m / 2."
                ),
                "window_opening": (
                    "Square preserves (w, h). Circle uses an equal-area polygon of N vertices "
                    "with radius sqrt(2 * area / (N * sin(2 * pi / N)))."
                ),
                "window_frame_and_glass": (
                    "Square translates by +delta_w / 2. Circle seats the full-area glass disc "
                    "against a concentric watertight annular frame."
                ),
            },
            "continuous_branch_history": list(self._history),
        }


@dataclass
class T06Session:
    """Mutable session for Task 06 continuous parametric edits and subprocess GLB validation."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    model: ParametricRoomModel
    out_dir: Path
    exported_part_glbs: list[dict[str, str]] = field(default_factory=list)
    exported_room_glbs: list[dict[str, str]] = field(default_factory=list)
    step_results: dict[str, dict[str, Any]] = field(default_factory=dict)


class _ForkBranchParams(BaseModel):
    src: str = Field(default="main")
    dst: str = Field(..., min_length=1)
    note: str = Field(default="")


class _ApplyParametricUpdateParams(BaseModel):
    branch_id: str = Field(..., min_length=1)
    step_id: str = Field(..., min_length=1)
    net_width_m: float | None = Field(default=None, gt=0.5, lt=50.0)
    window_shape: WindowShape | None = Field(default=None)
    export_room_name: str = Field(..., min_length=1)
    export_individual_parts: list[str] = Field(default_factory=list)


class _ValidateExportsParams(BaseModel):
    pass


def _make_t06_tools() -> list[AgentTool]:
    def _exec_fork(params: _ForkBranchParams, sess: T06Session) -> ToolOutput:
        sess.branches.fork(params.src, params.dst, note=params.note)
        base = sess.model.spec.to_dict()
        details: dict[str, Any] = {
            "src": params.src,
            "dst": params.dst,
            "baseline_net_width_m": base["net_width_m"],
            "baseline_net_depth_m": base["net_depth_m"],
            "baseline_wall_height_m": base["wall_height_m"],
            "baseline_wall_thickness_m": base["wall_thickness_m"],
            "baseline_floor_thickness_m": base["floor_thickness_m"],
            "baseline_window_width_m": base["window_width_m"],
            "baseline_window_height_m": base["window_height_m"],
            "baseline_window_area_m2": base["window_area_m2"],
            "baseline_window_center_u_m": base["window_center_u_m"],
            "baseline_window_center_h_m": base["window_center_h_m"],
            "baseline_chair_u_m": (
                None if base["chair_baseline_uv_m"] is None else base["chair_baseline_uv_m"][0]
            ),
            "baseline_chair_v_m": (
                None if base["chair_baseline_uv_m"] is None else base["chair_baseline_uv_m"][1]
            ),
            "baseline_chair_door_dist_m": base["chair_baseline_door_dist_m"],
        }
        return ToolOutput(
            content=(
                f"Forked continuous branch '{params.dst}' from '{params.src}'. "
                f"Baseline room: {base['net_width_m']:.3f}x{base['net_depth_m']:.3f}x"
                f"{base['wall_height_m']:.3f} m, window={base['window_width_m']:.3f}x"
                f"{base['window_height_m']:.3f} m ({base['window_area_m2']:.4f} m^2)."
            ),
            details=details,
        )

    def _exec_update(params: _ApplyParametricUpdateParams, sess: T06Session) -> ToolOutput:
        state = sess.model.update(
            net_width_m=params.net_width_m,
            window_shape=params.window_shape,
            step_label=params.step_id,
        )
        sess.model.apply_to_branch(sess.branches, params.branch_id, state)

        # Export combined room GLB (all room parts on current continuous branch)
        room_parts = [
            sess.branches.get_part(params.branch_id, pid) for pid in sess.model.spec.room_part_ids
        ]
        up = sess.model.baseline_frame.up_axis
        room_path = sess.out_dir / params.export_room_name
        export_parts_glb(sorted(room_parts, key=lambda p: p.part_id), room_path, up_axis=up)
        sess.exported_room_glbs.append(
            {
                "step_id": params.step_id,
                "export_name": params.export_room_name,
                "glb_path": str(room_path),
            }
        )

        # Export requested individual edited parts for strict per-mesh watertight validation
        role_to_pid = {
            "floor": sess.model.spec.floor_id,
            "back_wall": sess.model.spec.back_wall_id,
            "right_wall": sess.model.spec.right_wall_id,
            "window_frame": (
                sess.model.spec.window_frame_ids[0] if sess.model.spec.window_frame_ids else ""
            ),
            "window_glass": (
                sess.model.spec.window_glass_ids[0] if sess.model.spec.window_glass_ids else ""
            ),
        }
        exported_part_names: list[str] = []
        for role_key in params.export_individual_parts:
            pid = role_to_pid.get(role_key, "")
            if not pid:
                continue
            fname = f"{role_key}_{params.step_id}.glb"
            p_path = export_part_glb(
                sess.branches.get_part(params.branch_id, pid),
                sess.out_dir / fname,
                up_axis=up,
            )
            exported_part_names.append(fname)
            sess.exported_part_glbs.append(
                {
                    "step_id": params.step_id,
                    "role": role_key,
                    "export_name": fname,
                    "glb_path": str(p_path),
                }
            )

        metrics = sess.model.verify_branch_state(
            sess.branches,
            params.branch_id,
            expected_width_m=state.net_width_m,
            expected_shape=state.window_shape,
        )
        metrics["step_id"] = params.step_id
        metrics["export_room_name"] = params.export_room_name
        metrics["exported_part_names"] = exported_part_names
        sess.step_results[params.step_id] = metrics

        return ToolOutput(
            content=(
                f"{params.step_id}: width={metrics['net_width_m']:.3f} m, "
                f"shape={metrics['window_shape']}, "
                f"win_center_u={metrics['window_center_u_m']:.4f} m "
                f"(err={metrics['window_centering_err_m']:.6f} m), "
                f"win_area={metrics['window_area_m2']:.6f} m^2 "
                f"(err={metrics['area_rel_err_pct']:.4f}%), "
                f"pic_gap={metrics['picture_wall_gap_m']:.6f} m, "
                f"all_checks_pass={metrics['all_checks_pass']}."
            ),
            details=metrics,
        )

    def _exec_validate(_params: _ValidateExportsParams, sess: T06Session) -> ToolOutput:
        if not sess.exported_part_glbs or not sess.exported_room_glbs:
            raise ValueError("No exported GLBs available to validate.")

        up_list = list(GLTF_UP_AXIS)
        batch_specs: list[dict[str, Any]] = []
        batch_meta: list[tuple[str, dict[str, str]]] = []

        for item in sess.exported_part_glbs:
            batch_specs.append({"glb_path": item["glb_path"], "up_axis": up_list})
            batch_meta.append(("part", item))
        for item in sess.exported_room_glbs:
            batch_specs.append({"glb_path": item["glb_path"], "up_axis": up_list})
            batch_meta.append(("room", item))

        reloaded = validate_glb_batch_in_subprocess(batch_specs)

        part_reports: dict[str, dict[str, Any]] = {}
        room_reports: dict[str, dict[str, Any]] = {}
        all_parts_ok = True
        all_rooms_ok = True
        expected_room_parts = len(sess.model.spec.room_part_ids)
        expected_room_h = sess.model.spec.wall_height_m + sess.model.spec.floor_thickness_m

        for (kind, meta), rep in zip(batch_meta, reloaded, strict=True):
            # Strip absolute glb_path from details so ReplayProvider hashes match across out_dirs
            clean_rep = {k: v for k, v in rep.items() if k != "glb_path"}
            clean_rep["export_name"] = meta["export_name"]
            clean_rep["step_id"] = meta["step_id"]
            if kind == "part":
                clean_rep["role"] = meta["role"]
                ok = (
                    bool(clean_rep["watertight"])
                    and int(clean_rep["boundary_edges"]) == 0
                    and int(clean_rep["non_manifold_edges"]) == 0
                    and int(clean_rep["duplicate_faces"]) == 0
                )
                clean_rep["passed"] = ok
                all_parts_ok = all_parts_ok and ok
                part_reports[meta["export_name"]] = clean_rep
            else:
                reloaded_scene = load_glb(meta["glb_path"], seed=42)
                n_parts = len(reloaded_scene.parts)
                clean_rep["reloaded_part_count"] = n_parts
                ok = (
                    n_parts == expected_room_parts
                    and int(clean_rep["boundary_edges"]) == 0
                    and int(clean_rep["duplicate_faces"]) == 0
                    and abs(float(clean_rep["height_span_m"]) - expected_room_h) <= LEN_TOL
                )
                clean_rep["passed"] = ok
                all_rooms_ok = all_rooms_ok and ok
                room_reports[meta["export_name"]] = clean_rep

        details = {
            "total_validated_glbs": len(reloaded),
            "validated_part_count": len(part_reports),
            "validated_room_count": len(room_reports),
            "all_edited_parts_watertight": all_parts_ok,
            "all_room_glbs_valid": all_rooms_ok,
            "part_reports": part_reports,
            "room_reports": room_reports,
        }
        return ToolOutput(
            content=(
                f"Independent subprocess reload validated {len(reloaded)} GLBs: "
                f"all_edited_parts_watertight={all_parts_ok} ({len(part_reports)} parts), "
                f"all_room_glbs_valid={all_rooms_ok} ({len(room_reports)} rooms)."
            ),
            details=details,
        )

    return [
        AgentTool(
            name="fork_working_branch",
            label="Fork Continuous Branch",
            description="Fork a single continuous working branch from 'main' (FAQ #1).",
            params=_ForkBranchParams,
            execute=_exec_fork,
            mutates=True,
        ),
        AgentTool(
            name="apply_parametric_update",
            label="Apply Parametric Update",
            description=(
                "Update ParametricRoomModel parameters on the continuous branch, export GLBs, "
                "and verify room dimensions, centering, equal area, and static invariants."
            ),
            params=_ApplyParametricUpdateParams,
            execute=_exec_update,
            mutates=True,
        ),
        AgentTool(
            name="validate_exported_glbs",
            label="Validate Exported GLBs",
            description=(
                "Batch-reload all exported room and edited part GLBs in ONE fresh subprocess "
                "to verify watertightness, boundary/non-manifold edges, and duplicate faces."
            ),
            params=_ValidateExportsParams,
            execute=_exec_validate,
            mutates=False,
        ),
        make_finish_tool(),
    ]


def run_t06(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    spatial_map_path: Path | None = None,
    widths: tuple[float, float] = (6.0, 5.4),
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
) -> dict[str, Any]:
    """Run Task 06 parametric widening -> equal-area circular window -> continuous re-widening."""
    t0 = time.perf_counter()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    w1, w2 = float(widths[0]), float(widths[1])

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)

    facts = extract_scene_facts(scene)
    if spatial_map_path is not None:
        frame, openings, roles, _raw = load_spatial_map(spatial_map_path)
    else:
        frame, openings, _idents, roles = identify_room_pure_geometry(scene, facts)

    model = ParametricRoomModel.from_scene(scene, frame, openings, roles)
    session = T06Session(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        model=model,
        out_dir=out_dir,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    room_s1_name = f"room_step1_w{_fmt_width_tag(w1)}_square.glb"
    room_s2_name = f"room_step2_w{_fmt_width_tag(w1)}_round.glb"
    room_s3_name = f"room_step3_w{_fmt_width_tag(w2)}_round.glb"

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t06_tools()

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:

        class _DynamicT06Provider:
            def __init__(self) -> None:
                self._step = 0

            def complete(self, _model: str, ctx_in: Context) -> AssistantMessage:
                self._step += 1
                if self._step == 1:
                    return AssistantMessage(
                        text="Forking ONE continuous working branch from main (FAQ #1).",
                        tool_calls=(
                            ToolCall(
                                call_id="c1",
                                name="fork_working_branch",
                                arguments={
                                    "src": "main",
                                    "dst": "parametric_branch",
                                    "note": "Task 06 continuous parametric room modification",
                                },
                            ),
                        ),
                        model="scripted-t06",
                    )
                if self._step == 2:
                    return AssistantMessage(
                        text=f"Step 1: Widening room rightward to {w1:.2f} m (square window).",
                        tool_calls=(
                            ToolCall(
                                call_id="c2",
                                name="apply_parametric_update",
                                arguments={
                                    "branch_id": "parametric_branch",
                                    "step_id": "step1",
                                    "net_width_m": w1,
                                    "window_shape": "square",
                                    "export_room_name": room_s1_name,
                                    "export_individual_parts": [
                                        "floor",
                                        "back_wall",
                                        "right_wall",
                                        "window_frame",
                                        "window_glass",
                                    ],
                                },
                            ),
                        ),
                        model="scripted-t06",
                    )
                if self._step == 3:
                    return AssistantMessage(
                        text="Step 2: Converting square window to equal-area circular window.",
                        tool_calls=(
                            ToolCall(
                                call_id="c3",
                                name="apply_parametric_update",
                                arguments={
                                    "branch_id": "parametric_branch",
                                    "step_id": "step2",
                                    "window_shape": "circle",
                                    "export_room_name": room_s2_name,
                                    "export_individual_parts": [
                                        "back_wall",
                                        "window_frame",
                                        "window_glass",
                                    ],
                                },
                            ),
                        ),
                        model="scripted-t06",
                    )
                if self._step == 4:
                    return AssistantMessage(
                        text=(
                            f"Step 3: Updating only net_width_m={w2:.2f} m on same branch "
                            "to verify automatic circular window centering."
                        ),
                        tool_calls=(
                            ToolCall(
                                call_id="c4",
                                name="apply_parametric_update",
                                arguments={
                                    "branch_id": "parametric_branch",
                                    "step_id": "step3",
                                    "net_width_m": w2,
                                    "export_room_name": room_s3_name,
                                    "export_individual_parts": [
                                        "floor",
                                        "back_wall",
                                        "right_wall",
                                        "window_frame",
                                        "window_glass",
                                    ],
                                },
                            ),
                        ),
                        model="scripted-t06",
                    )
                if self._step == 5:
                    return AssistantMessage(
                        text="Validating all exported GLBs in one independent subprocess.",
                        tool_calls=(
                            ToolCall(call_id="c5", name="validate_exported_glbs", arguments={}),
                        ),
                        model="scripted-t06",
                    )

                det_map = {
                    m.call_id: m.details
                    for m in ctx_in.messages
                    if hasattr(m, "call_id") and hasattr(m, "details")
                }
                b = det_map["c1"]
                s1 = det_map["c2"]
                s2 = det_map["c3"]
                s3 = det_map["c4"]
                v = det_map["c5"]

                report_md = (
                    f"# Task 06 参数化房间加宽与圆窗自动居中验证报告（{variant}）\n\n"
                    "## 0. 基准房间实测参数（左墙内侧固定为基准面）\n"
                    f"- 原始净宽 {float(b['baseline_net_width_m']):.3f} m、"
                    f"净深 {float(b['baseline_net_depth_m']):.3f} m、"
                    f"墙高 {float(b['baseline_wall_height_m']):.3f} m、"
                    f"墙厚 {float(b['baseline_wall_thickness_m']):.3f} m、"
                    f"地板厚 {float(b['baseline_floor_thickness_m']):.3f} m [#c1]\n"
                    f"- 原始后墙窗洞 {float(b['baseline_window_width_m']):.3f} x "
                    f"{float(b['baseline_window_height_m']):.3f} m"
                    f"（面积 {float(b['baseline_window_area_m2']):.4f} m²），"
                    f"中心 u={float(b['baseline_window_center_u_m']):.3f} m，"
                    f"h={float(b['baseline_window_center_h_m']):.3f} m [#c1]\n"
                    f"- 原始椅子中心 u={float(b['baseline_chair_u_m']):.3f} m，"
                    f"距门洞底边 {float(b['baseline_chair_door_dist_m']):.3f} m [#c1]\n\n"
                    "## 1. 第一步：向右加宽房间（方形窗保持左右居中）\n"
                    f"- 参数更新：`net_width_m` → {float(s1['net_width_m']):.3f} m，"
                    f"净深 {float(s1['net_depth_m']):.3f} m，"
                    f"墙高 {float(s1['wall_height_m']):.3f} m，"
                    f"墙厚 {float(s1['wall_thickness_m']):.3f} m [#c2]\n"
                    f"- 同步联动：左墙内面 u={float(s1['left_wall_inner_u_m']):.4f} m，"
                    f"右墙内面 u={float(s1['right_wall_inner_u_m']):.3f} m，"
                    f"后墙外跨 {float(s1['back_wall_outer_span_m']):.3f} m，"
                    f"地板面积 {float(s1['floor_area_m2']):.3f} m² [#c2]\n"
                    f"- 方形窗居中：开口 {float(s1['window_width_m']):.3f} x "
                    f"{float(s1['window_height_m']):.3f} m，"
                    f"中心 u={float(s1['window_center_u_m']):.4f} m"
                    f"（偏差 {float(s1['window_centering_err_m']):.6f} m），"
                    f"左右边距 {float(s1['window_left_margin_m']):.4f} m / "
                    f"{float(s1['window_right_margin_m']):.4f} m [#c2]\n"
                    f"- 保持不变项：画框贴合右墙间隙 {float(s1['picture_wall_gap_m']):.6f} m，"
                    f"门及椅子等静态部件最大位移 {float(s1['max_static_part_disp_m']):.6f} m"
                    f"（椅子 u={float(s1['chair_center_u_m']):.3f} m，"
                    f"距门 {float(s1['chair_door_dist_m']):.3f} m） [#c2]\n\n"
                    "## 2. 第二步：同一连续分支将方形窗洞改为等面积圆形窗洞\n"
                    f"- 理想等面积圆半径 {float(s2['ideal_circle_radius_m']):.6f} m、"
                    f"直径 {float(s2['ideal_circle_diameter_m']):.6f} m，"
                    f"实测圆洞跨度 {float(s2['window_width_m']):.6f} x "
                    f"{float(s2['window_height_m']):.6f} m [#c3]\n"
                    f"- 实测圆洞面积 {float(s2['window_area_m2']):.6f} m² vs "
                    f"目标 {float(s2['target_window_area_m2']):.4f} m²，"
                    f"相对偏差 {float(s2['area_rel_err_pct']):.4f}%"
                    f"（< {float(s2['rel_tol_pct']):.2f}%），"
                    f"圆度 {float(s2['window_circularity']):.5f} [#c3]\n"
                    f"- 中心保持：u={float(s2['window_center_u_m']):.4f} m、"
                    f"h={float(s2['window_center_h_m']):.4f} m；"
                    f"环形窗框与圆形玻璃同心误差 {float(s2['window_frame_center_err_m']):.6f} m / "
                    f"{float(s2['window_glass_center_err_m']):.6f} m [#c3]\n\n"
                    "## 3. 第三步：同一连续分支仅修改房间净宽验证圆窗自动居中\n"
                    f"- 仅更新 `net_width_m` → {float(s3['net_width_m']):.3f} m，"
                    f"净深 {float(s3['net_depth_m']):.3f} m，"
                    f"墙高 {float(s3['wall_height_m']):.3f} m，"
                    f"墙厚 {float(s3['wall_thickness_m']):.3f} m，"
                    f"右墙内面 u={float(s3['right_wall_inner_u_m']):.3f} m [#c4]\n"
                    f"- 圆窗自动居中：中心 u={float(s3['window_center_u_m']):.4f} m"
                    f"（偏差 {float(s3['window_centering_err_m']):.6f} m），"
                    f"左右边距 {float(s3['window_left_margin_m']):.4f} m / "
                    f"{float(s3['window_right_margin_m']):.4f} m"
                    f"（差值 {float(s3['window_margin_diff_m']):.6f} m） [#c4]\n"
                    f"- 圆窗面积 {float(s3['window_area_m2']):.6f} m²"
                    f"（偏差 {float(s3['area_rel_err_pct']):.4f}%），"
                    f"画框贴右墙间隙 {float(s3['picture_wall_gap_m']):.6f} m，"
                    f"椅子 u={float(s3['chair_center_u_m']):.3f} m、"
                    f"距门 {float(s3['chair_door_dist_m']):.3f} m，"
                    f"静态部件位移 {float(s3['max_static_part_disp_m']):.6f} m [#c4]\n\n"
                    "## 4. 独立子进程 GLB 重读拓扑验收\n"
                    f"- 共校验 {int(v['total_validated_glbs'])} 份 GLB"
                    f"（{int(v['validated_part_count'])} 份独立编辑部件 + "
                    f"{int(v['validated_room_count'])} 份完整房间场景）："
                    f"独立部件全部水密 watertight={v['all_edited_parts_watertight']}，"
                    f"完整房间重读校验通过={v['all_room_glbs_valid']} [#c5]\n"
                )
                return AssistantMessage(
                    text="Submitting verified Task 06 report.",
                    tool_calls=(
                        ToolCall(
                            call_id="c6",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t06 ({variant}): "
                                    f"w1={float(s1['net_width_m']):.2f}m square -> "
                                    f"round(A={float(s2['window_area_m2']):.4f}m2) -> "
                                    f"w2={float(s3['net_width_m']):.2f}m round "
                                    f"(center_u={float(s3['window_center_u_m']):.3f}m)"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t06",
                )

        provider = _DynamicT06Provider()
        mode_label = "scripted"

    ctx = Context(
        system_prompt=(
            "You are AI-Geometry Agent. Execute Task 06 continuous parametric room widening, "
            "equal-area circular window conversion, and re-widening on ONE branch, then verify "
            "all exported GLBs in an independent subprocess."
        ),
        messages=[
            UserMessage.from_text(
                f"Widen room to {w1}m (square), convert window to equal-area circle, "
                f"then update net_width_m to {w2}m and verify auto-centering and watertightness."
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
        raise RuntimeError(f"Task 06 failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    spec_dict = model.to_spec_dict()
    (out_dir / "parametric_spec.json").write_text(
        json.dumps(spec_dict, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    val_det = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "validate_exported_glbs"
    )
    step1 = session.step_results["step1"]
    step2 = session.step_results["step2"]
    step3 = session.step_results["step3"]

    passed = (
        bool(step1["all_checks_pass"])
        and bool(step2["all_checks_pass"])
        and bool(step3["all_checks_pass"])
        and bool(val_det["all_edited_parts_watertight"])
        and bool(val_det["all_room_glbs_valid"])
    )
    record = {
        "task": "t06",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "widths_m": [w1, w2],
        "baseline": model.spec.to_dict(),
        "steps": {
            "step1": step1,
            "step2": step2,
            "step3": step3,
        },
        "exported_glbs": {
            "rooms": [x["export_name"] for x in session.exported_room_glbs],
            "parts": [x["export_name"] for x in session.exported_part_glbs],
        },
        "subprocess_validation": val_det,
        "provenance": provenance,
        "reference": (
            f"w1={w1:.2f}m square -> round(R={step2['ideal_circle_radius_m']:.6f}m, "
            f"A={step2['target_window_area_m2']:.2f}m2) -> "
            f"w2={w2:.2f}m round(center_u={0.5 * w2:.3f}m)"
        ),
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "t06_parametric_or_reload_validation_failed",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
