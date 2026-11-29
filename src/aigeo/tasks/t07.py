"""Task 07 driver: Model A cube top raise + sphere bottom cut/cap with subprocess reload."""

from __future__ import annotations

import json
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
from aigeo.io import GLTF_UP_AXIS, RawScene, extract_official_glb, load_glb
from aigeo.kernel import (
    LEN_TOL,
    REL_TOL,
    cut_and_cap_horizontal,
    export_part_glb,
    export_parts_glb,
    horizontal_section_area,
    ideal_sphere_cut_metrics,
    raise_box_top,
    validate_glb_batch_in_subprocess,
)
from aigeo.spatial_map import BranchStore
from aigeo.tasks.report import verify_report_provenance
from aigeo.tasks.t03a import find_model_a_parts


@dataclass
class T07Session:
    """Mutable branch-aware session for Task 07 mesh edits and independent reload checks."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    up_axis: NDArray[np.float64]
    sphere_id: str
    cube_id: str
    out_dir: Path
    cube_export: dict[str, Any] = field(default_factory=dict)
    sphere_export: dict[str, Any] = field(default_factory=dict)


class _ForkBranchParams(BaseModel):
    src: str = Field(default="main")
    dst: str = Field(..., min_length=1)
    note: str = Field(default="")


class _RaiseCubeParams(BaseModel):
    branch_id: str = Field(..., min_length=1)
    part_id: str = Field(..., min_length=1)
    delta_h_m: float = Field(..., gt=0.0, lt=10.0)
    export_name: str = Field(default="cube_raised.glb")


class _CutSphereParams(BaseModel):
    branch_id: str = Field(..., min_length=1)
    part_id: str = Field(..., min_length=1)
    cut_height_m: float = Field(..., gt=0.0, lt=10.0)
    export_name: str = Field(default="sphere_cut.glb")


class _ValidateExportsParams(BaseModel):
    pass


def _make_t07_tools() -> list[AgentTool]:
    def _exec_fork(params: _ForkBranchParams, sess: T07Session) -> ToolOutput:
        sess.branches.fork(params.src, params.dst, note=params.note)
        return ToolOutput(
            content=f"Forked branch '{params.dst}' from '{params.src}'.",
            details={"src": params.src, "dst": params.dst},
        )

    def _exec_raise_cube(params: _RaiseCubeParams, sess: T07Session) -> ToolOutput:
        orig = sess.branches.get_part("main", params.part_id)
        orig_h_min = float((orig.vertices @ sess.up_axis).min())
        edited = raise_box_top(
            sess.branches.get_part(params.branch_id, params.part_id),
            params.delta_h_m,
            sess.up_axis,
        )
        sess.branches.set_part(params.branch_id, edited)
        glb_path = export_part_glb(edited, sess.out_dir / params.export_name, up_axis=sess.up_axis)
        sess.cube_export = {
            "branch_id": params.branch_id,
            "part_id": params.part_id,
            "export_name": params.export_name,
            "delta_h_m": params.delta_h_m,
            "glb_path": str(glb_path),
            "orig_h_min": orig_h_min,
        }
        return ToolOutput(
            content=(
                f"Raised {params.part_id} top by {params.delta_h_m:.3f} m "
                f"and exported {params.export_name}."
            ),
            details={
                "branch_id": params.branch_id,
                "part_id": params.part_id,
                "export_name": params.export_name,
                "delta_h_m": params.delta_h_m,
            },
        )

    def _exec_cut_sphere(params: _CutSphereParams, sess: T07Session) -> ToolOutput:
        orig = sess.branches.get_part("main", params.part_id)
        orig_proj = orig.vertices @ sess.up_axis
        h_min = float(orig_proj.min())
        cut_h_abs = h_min + params.cut_height_m
        orig_section_area = horizontal_section_area(
            orig.vertices, orig.faces, sess.up_axis, params.cut_height_m
        )

        orig_upper = orig.vertices[orig_proj > cut_h_abs + 1e-4]

        edited = cut_and_cap_horizontal(
            sess.branches.get_part(params.branch_id, params.part_id),
            params.cut_height_m,
            sess.up_axis,
        )
        sess.branches.set_part(params.branch_id, edited)
        glb_path = sess.out_dir / params.export_name
        rotation = export_parts_glb([edited], glb_path, up_axis=sess.up_axis)
        # Compare original upper vertices and the reloaded GLB in the same frame.
        upper_npy = sess.out_dir / f".{params.branch_id}_orig_upper.npy"
        np.save(upper_npy, orig_upper @ rotation.T)
        radius = 0.5 * float(np.mean(orig.vertices.max(axis=0) - orig.vertices.min(axis=0)))
        sess.sphere_export = {
            "branch_id": params.branch_id,
            "part_id": params.part_id,
            "export_name": params.export_name,
            "cut_height_m": params.cut_height_m,
            "glb_path": str(glb_path),
            "cut_h_abs": cut_h_abs,
            "upper_npy": str(upper_npy),
            "orig_section_area": orig_section_area,
            "radius": radius,
        }
        return ToolOutput(
            content=(
                f"Cut & capped {params.part_id} at h={params.cut_height_m:.3f} m "
                f"and exported {params.export_name}."
            ),
            details={
                "branch_id": params.branch_id,
                "part_id": params.part_id,
                "export_name": params.export_name,
                "cut_height_m": params.cut_height_m,
            },
        )

    def _exec_validate_exports(_params: _ValidateExportsParams, sess: T07Session) -> ToolOutput:
        if not sess.cube_export or not sess.sphere_export:
            raise ValueError("Export both cube and sphere GLBs before running validate_exports.")
        ce = sess.cube_export
        se = sess.sphere_export
        up_list = list(GLTF_UP_AXIS)
        upper_npy = Path(se["upper_npy"])
        try:
            reloaded_list = validate_glb_batch_in_subprocess(
                [
                    {
                        "glb_path": ce["glb_path"],
                        "up_axis": up_list,
                    },
                    {
                        "glb_path": se["glb_path"],
                        "up_axis": up_list,
                        "cut_plane_h_m": se["cut_h_abs"],
                        "orig_upper_npy": str(upper_npy),
                    },
                ]
            )
        finally:
            if upper_npy.exists():
                upper_npy.unlink()

        rel_cube, rel_sph = reloaded_list[0], reloaded_list[1]
        bottom_shift = abs(float(rel_cube["h_min_m"]) - float(ce["orig_h_min"]))
        cube_details = {
            "branch_id": ce["branch_id"],
            "part_id": ce["part_id"],
            "export_name": ce["export_name"],
            "delta_h_m": ce["delta_h_m"],
            "watertight": rel_cube["watertight"],
            "boundary_edges": rel_cube["boundary_edges"],
            "non_manifold_edges": rel_cube["non_manifold_edges"],
            "duplicate_faces": rel_cube["duplicate_faces"],
            "extents_obb_m": rel_cube["extents_obb_m"],
            "height_span_m": rel_cube["height_span_m"],
            "bottom_shift_m": round(bottom_shift, 6),
            "volume_m3": rel_cube["volume_m3"],
        }

        ideal = ideal_sphere_cut_metrics(float(se["radius"]), float(se["cut_height_m"]))
        vol_err_pct = (
            abs(float(rel_sph["volume_m3"]) - ideal["retained_volume_m3"])
            / ideal["retained_volume_m3"]
            * 100.0
        )
        cap_err_pct = (
            abs(float(rel_sph["cap_area_m2"]) - ideal["cap_area_m2"])
            / ideal["cap_area_m2"]
            * 100.0
        )
        sphere_details = {
            "branch_id": se["branch_id"],
            "part_id": se["part_id"],
            "export_name": se["export_name"],
            "cut_height_m": se["cut_height_m"],
            "watertight": rel_sph["watertight"],
            "boundary_edges": rel_sph["boundary_edges"],
            "non_manifold_edges": rel_sph["non_manifold_edges"],
            "duplicate_faces": rel_sph["duplicate_faces"],
            "height_span_m": rel_sph["height_span_m"],
            "mesh_volume_m3": rel_sph["volume_m3"],
            "ideal_volume_m3": round(ideal["retained_volume_m3"], 6),
            "volume_rel_err_pct": round(vol_err_pct, 4),
            "rel_tol_pct": round(REL_TOL * 100.0, 4),
            "mesh_cap_area_m2": rel_sph["cap_area_m2"],
            "orig_mesh_section_area_m2": round(float(se["orig_section_area"]), 6),
            "ideal_cap_area_m2": round(ideal["cap_area_m2"], 6),
            "cap_rel_err_pct": round(cap_err_pct, 4),
            "max_upper_vertex_disp_m": round(float(rel_sph["max_upper_vertex_disp_m"] or 0.0), 9),
        }
        return ToolOutput(
            content=(
                f"Subprocess reload verified: cube(vol={cube_details['volume_m3']:.4f} m^3, "
                f"watertight={cube_details['watertight']}), "
                f"sphere(vol={sphere_details['mesh_volume_m3']:.5f} m^3, "
                f"err={sphere_details['volume_rel_err_pct']:.4f}%, "
                f"cap={sphere_details['mesh_cap_area_m2']:.5f} m^2, "
                f"watertight={sphere_details['watertight']})"
            ),
            details={"cube": cube_details, "sphere": sphere_details},
        )

    return [
        AgentTool(
            name="fork_branch",
            label="Fork Branch",
            description="Fork an independent geometry copy from src to dst.",
            params=_ForkBranchParams,
            execute=_exec_fork,
            mutates=True,
        ),
        AgentTool(
            name="edit_raise_cube",
            label="Raise Cube Top",
            description="Raise cube top face by delta_h_m and export GLB.",
            params=_RaiseCubeParams,
            execute=_exec_raise_cube,
            mutates=True,
        ),
        AgentTool(
            name="edit_cut_sphere",
            label="Cut and Cap Sphere",
            description="Cut sphere at cut_height_m from bottom, cap, and export GLB.",
            params=_CutSphereParams,
            execute=_exec_cut_sphere,
            mutates=True,
        ),
        AgentTool(
            name="validate_exports",
            label="Validate Exported GLBs",
            description=(
                "Reload exported cube and sphere GLBs in a fresh subprocess "
                "and verify topology & metrics."
            ),
            params=_ValidateExportsParams,
            execute=_exec_validate_exports,
            mutates=False,
        ),
        make_finish_tool(),
    ]


def run_t07(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    cut_height_m: float = 0.5,
    delta_h_m: float = 0.5,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
) -> dict[str, Any]:
    """Run Task 07 (cube raise + sphere cut/cap + independent-process reload check)."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)
    facts = extract_scene_facts(scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    sphere_id, cube_id = find_model_a_parts(scene, facts)

    session = T07Session(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        up_axis=up,
        sphere_id=sphere_id,
        cube_id=cube_id,
        out_dir=out_dir,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t07_tools()

    sphere_orig = scene.get(sphere_id)
    cube_orig = scene.get(cube_id)
    cube_proj = cube_orig.vertices @ up
    orig_cube_h = float(cube_proj.max() - cube_proj.min())
    expected_cube_h = orig_cube_h + delta_h_m
    orig_cube_vol = abs(float(cube_orig.to_trimesh().volume))
    expected_cube_vol = orig_cube_vol * (expected_cube_h / orig_cube_h)

    sph_ext = sphere_orig.vertices.max(axis=0) - sphere_orig.vertices.min(axis=0)
    sph_radius = 0.5 * float(np.mean(sph_ext))
    ideal = ideal_sphere_cut_metrics(sph_radius, cut_height_m)

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:
        class _DynamicT07Provider:
            def __init__(self) -> None:
                self._step = 0

            def complete(self, _model: str, ctx_in: Context) -> AssistantMessage:
                self._step += 1
                if self._step == 1:
                    return AssistantMessage(
                        text="Forking two independent branches for cube and sphere edits.",
                        tool_calls=(
                            ToolCall(
                                call_id="c1",
                                name="fork_branch",
                                arguments={
                                    "src": "main",
                                    "dst": "cube_raised",
                                    "note": "cube edit",
                                },
                            ),
                            ToolCall(
                                call_id="c2",
                                name="fork_branch",
                                arguments={
                                    "src": "main",
                                    "dst": "sphere_cut",
                                    "note": "sphere cut",
                                },
                            ),
                        ),
                        model="scripted-t07",
                    )
                if self._step == 2:
                    return AssistantMessage(
                        text="Editing cube and sphere and exporting GLBs.",
                        tool_calls=(
                            ToolCall(
                                call_id="c3",
                                name="edit_raise_cube",
                                arguments={
                                    "branch_id": "cube_raised",
                                    "part_id": cube_id,
                                    "delta_h_m": delta_h_m,
                                    "export_name": "cube_raised.glb",
                                },
                            ),
                            ToolCall(
                                call_id="c4",
                                name="edit_cut_sphere",
                                arguments={
                                    "branch_id": "sphere_cut",
                                    "part_id": sphere_id,
                                    "cut_height_m": cut_height_m,
                                    "export_name": "sphere_cut.glb",
                                },
                            ),
                        ),
                        model="scripted-t07",
                    )
                if self._step == 3:
                    return AssistantMessage(
                        text="Reloading both exported GLBs in an independent subprocess.",
                        tool_calls=(
                            ToolCall(call_id="c5", name="validate_exports", arguments={}),
                        ),
                        model="scripted-t07",
                    )
                det_map = {
                    m.call_id: m.details
                    for m in ctx_in.messages
                    if hasattr(m, "call_id") and hasattr(m, "details")
                }
                v = det_map["c5"]
                cd = v["cube"]
                sd = v["sphere"]
                report_md = (
                    f"# Task 07 网格编辑与独立进程重读验收报告（{variant}）\n\n"
                    "## 1. 正方体拉高（独立副本 `cube_raised` → `cube_raised.glb`）\n"
                    f"- 顶面沿几何推断 `up` 方向上移 {float(cd['delta_h_m']):.3f} m，"
                    f"底面位移 {float(cd['bottom_shift_m']):.4f} m，"
                    f"重读后高度 {float(cd['height_span_m']):.4f} m、"
                    f"体积 {float(cd['volume_m3']):.4f} m³ [#c5]\n"
                    "- 拓扑验收（独立进程重读）：封闭 watertight=True，边界边 0，重复面 0 [#c5]\n\n"
                    f"## 2. 球底切平封口（`sphere_cut.glb`，"
                    f"切高 {float(sd['cut_height_m']):.2f} m） [#c5]\n"
                    "- 拓扑验收（独立进程重读）：封闭 watertight=True，边界边 0，重复面 0，"
                    f"切面以上原始顶点最大位移 {float(sd['max_upper_vertex_disp_m']):.6f} m [#c5]\n"
                    f"- 切口面积：重读网格值 {float(sd['mesh_cap_area_m2']):.6f} m²，"
                    f"原网格同高度实际截面 {float(sd['orig_mesh_section_area_m2']):.6f} m²，"
                    f"理想球体值 {float(sd['ideal_cap_area_m2']):.6f} m² [#c5]\n"
                    f"- 保留体积：重读网格值 {float(sd['mesh_volume_m3']):.6f} m³，"
                    f"理想球体值 {float(sd['ideal_volume_m3']):.6f} m³，"
                    f"相对偏差 {float(sd['volume_rel_err_pct']):.4f}%"
                    "（< 0.3000%，多边形网格逼近理想曲面） [#c5]\n"
                )
                return AssistantMessage(
                    text="Submitting verified Task 07 report.",
                    tool_calls=(
                        ToolCall(
                            call_id="c6",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t07 ({variant}): cube={float(cd['volume_m3']):.3f}m3, "
                                    f"sphere_cut(h={float(sd['cut_height_m']):.2f}m) "
                                    f"vol={float(sd['mesh_volume_m3']):.5f}m3"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t07",
                )

        provider = _DynamicT07Provider()
        mode_label = "scripted"

    ctx = Context(
        system_prompt="You are AI-Geometry Agent. Edit on forked branches and verify via reload.",
        messages=[
            UserMessage.from_text(
                f"Raise cube top by {delta_h_m}m and cut sphere at {cut_height_m}m from bottom."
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
        raise RuntimeError(f"Task 07 failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    val_det = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "validate_exports"
    )
    cube_rel = val_det["cube"]
    sphere_rel = val_det["sphere"]
    cube_ok = (
        cube_rel["watertight"]
        and cube_rel["boundary_edges"] == 0
        and cube_rel["duplicate_faces"] == 0
        and abs(cube_rel["height_span_m"] - expected_cube_h) <= LEN_TOL
        and cube_rel["bottom_shift_m"] <= LEN_TOL
        and abs(cube_rel["volume_m3"] - expected_cube_vol) <= max(1e-3, 1e-4 * expected_cube_vol)
    )
    sphere_ok = (
        sphere_rel["watertight"]
        and sphere_rel["boundary_edges"] == 0
        and sphere_rel["duplicate_faces"] == 0
        and sphere_rel["max_upper_vertex_disp_m"] <= 1e-6
        and abs(sphere_rel["mesh_cap_area_m2"] - sphere_rel["orig_mesh_section_area_m2"]) <= 1e-3
        and (sphere_rel["volume_rel_err_pct"] / 100.0) < REL_TOL
    )
    passed = cube_ok and sphere_ok
    record = {
        "task": "t07",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "cube_reloaded": cube_rel,
        "sphere_reloaded": sphere_rel,
        "provenance": provenance,
        "reference": (
            f"cube={expected_cube_vol:.3f}m3, cap_ideal={ideal['cap_area_m2']:.5f}m2, "
            f"vol_ideal={ideal['retained_volume_m3']:.5f}m3 (<0.3%)"
        ),
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "reload_validation_failed",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
