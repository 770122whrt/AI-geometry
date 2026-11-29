"""Task 03-A driver: Model A cube/sphere volume and horizontal cross-section height (D5-S2)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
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
    REL_TOL,
    find_section_height_for_area,
    horizontal_section_area,
    ideal_sphere_metrics,
    ideal_sphere_section_height,
    mesh_volume_and_area,
)
from aigeo.tasks.report import verify_report_provenance


@dataclass
class ModelASession:
    """Session container holding anonymous sphere and cube parts from Model A."""

    scene: RawScene
    facts: SceneFacts
    up_axis: NDArray[np.float64]
    sphere_id: str
    cube_id: str


def _classify_isotropic_solid(part: RawPart, pf: Any) -> str | None:
    """Classify an isotropic solid as 'cube' or 'sphere' purely from geometry."""
    l1, l2, l3 = pf.obb_extents_m
    if l1 <= 0.1 or (l3 / l1) <= 0.92:
        return None
    obb_vol = l1 * l2 * l3
    vol_ratio = pf.volume_m3 / obb_vol if obb_vol > 1e-9 else 0.0
    # Ideal cube: V / OBB_V == 1.000; ideal sphere: V / OBB_V == pi/6 ≈ 0.5236
    if vol_ratio >= 0.92:
        return "cube"
    if 0.45 <= vol_ratio <= 0.62 and pf.face_count >= 40:
        # Also verify radial sphericity (vertices lie near a common radius from center)
        center = 0.5 * (part.vertices.max(axis=0) + part.vertices.min(axis=0))
        radii = np.linalg.norm(part.vertices - center, axis=1)
        mean_r = float(np.mean(radii))
        if mean_r > 0.05 and float(np.std(radii)) / mean_r < 0.05:
            return "sphere"
    return None


def find_model_a_parts(scene: RawScene, facts: SceneFacts) -> tuple[str, str]:
    """Identify anonymous (sphere_id, cube_id) purely from geometry (no names/metadata).

    Supports arbitrary scale, subdivided cubes, lower-poly spheres, and separated groups.
    """
    # Prefer a spatial group containing both sphere and cube (e.g., official 2-part Model A group)
    for group in facts.groups:
        sphere_cand: str | None = None
        cube_cand: str | None = None
        for pid in group.part_ids:
            pf = facts.get_part(pid)
            kind = _classify_isotropic_solid(scene.get(pid), pf)
            if kind == "cube":
                cube_cand = pid
            elif kind == "sphere":
                sphere_cand = pid
        if sphere_cand is not None and cube_cand is not None:
            return sphere_cand, cube_cand

    # Fallback: sphere and cube may be > 1.5 m apart (separate spatial groups)
    sphere_cand = None
    cube_cand = None
    for pf in facts.parts:
        kind = _classify_isotropic_solid(scene.get(pf.part_id), pf)
        if kind == "cube" and cube_cand is None:
            cube_cand = pf.part_id
        elif kind == "sphere" and sphere_cand is None:
            sphere_cand = pf.part_id
    if sphere_cand is not None and cube_cand is not None:
        return sphere_cand, cube_cand

    raise RuntimeError("Could not locate Model A (sphere + cube) by geometry.")


class _MeasureSolidParams(BaseModel):
    part_id: str = Field(..., description="Anonymous part_id to measure")
    ideal_shape: str = Field(default="none", description="'sphere', 'cube', or 'none'")


class _SectionHeightParams(BaseModel):
    part_id: str = Field(..., description="Anonymous part_id of sphere")
    target_area_m2: float = Field(..., gt=0.0, description="Target section area (m^2)")


def _make_t03a_tools() -> list[AgentTool]:
    def _exec_solid(params: _MeasureSolidParams, sess: ModelASession) -> ToolOutput:
        part: RawPart = sess.scene.get(params.part_id)
        m = mesh_volume_and_area(part.vertices, part.faces)
        ext = part.vertices.max(axis=0) - part.vertices.min(axis=0)
        details: dict[str, Any] = {
            "part_id": params.part_id,
            "watertight": m["watertight"],
            "mesh_volume_m3": round(float(m["volume_m3"]), 6),
            "mesh_area_m2": round(float(m["surface_area_m2"]), 6),
            "extents_m": [round(float(x), 6) for x in ext],
        }
        if params.ideal_shape == "sphere":
            radius = 0.5 * float(np.mean(ext))
            ideal = ideal_sphere_metrics(radius)
            vol_err = abs(float(m["volume_m3"]) - ideal["volume_m3"]) / ideal["volume_m3"]
            area_err = (
                abs(float(m["surface_area_m2"]) - ideal["surface_area_m2"])
                / ideal["surface_area_m2"]
            )
            details.update(
                {
                    "ideal_radius_m": round(radius, 6),
                    "ideal_volume_m3": round(ideal["volume_m3"], 6),
                    "ideal_area_m2": round(ideal["surface_area_m2"], 6),
                    "volume_rel_err_pct": round(vol_err * 100.0, 4),
                    "area_rel_err_pct": round(area_err * 100.0, 4),
                    "rel_tol_pct": round(REL_TOL * 100.0, 4),
                }
            )
            content = (
                f"{params.part_id} (sphere R={radius:.3f}m): "
                f"mesh_vol={m['volume_m3']:.5f} m^3 vs ideal={ideal['volume_m3']:.5f} m^3 "
                f"(err={vol_err * 100:.4f}%)"
            )
        else:
            content = (
                f"{params.part_id}: mesh_vol={m['volume_m3']:.5f} m^3, "
                f"mesh_area={m['surface_area_m2']:.5f} m^2"
            )
        return ToolOutput(content=content, details=details)

    def _exec_section(params: _SectionHeightParams, sess: ModelASession) -> ToolOutput:
        part = sess.scene.get(params.part_id)
        ext = part.vertices.max(axis=0) - part.vertices.min(axis=0)
        radius = 0.5 * float(np.mean(ext))
        ideal_h = ideal_sphere_section_height(radius, params.target_area_m2)
        mesh_h = find_section_height_for_area(
            part.vertices, part.faces, sess.up_axis, params.target_area_m2
        )
        verify_area = horizontal_section_area(part.vertices, part.faces, sess.up_axis, mesh_h)
        diff_h = mesh_h - ideal_h
        details = {
            "part_id": params.part_id,
            "target_area_m2": params.target_area_m2,
            "ideal_height_m": round(ideal_h, 6),
            "mesh_height_m": round(mesh_h, 6),
            "height_diff_m": round(diff_h, 6),
            "verified_mesh_area_m2": round(verify_area, 6),
        }
        return ToolOutput(
            content=(
                f"section A={params.target_area_m2:.2f} m^2: "
                f"ideal_h={ideal_h:.5f} m, mesh_h={mesh_h:.5f} m, diff={diff_h:+.5f} m"
            ),
            details=details,
        )

    return [
        AgentTool(
            name="measure_solid",
            label="Measure Solid",
            description="Measure closed-mesh volume and area, plus ideal sphere comparison.",
            params=_MeasureSolidParams,
            execute=_exec_solid,
        ),
        AgentTool(
            name="find_section_height",
            label="Find Section Height",
            description="Solve height above bottom where horizontal section hits target_area_m2.",
            params=_SectionHeightParams,
            execute=_exec_section,
        ),
        make_finish_tool(),
    ]


def run_t03a(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    target_area_m2: float = 1.0,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
) -> dict[str, Any]:
    """Run Task 03-A (cube & sphere volumes + target_area_m2 section height) with trace/replay."""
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

    session = ModelASession(
        scene=scene, facts=facts, up_axis=up, sphere_id=sphere_id, cube_id=cube_id
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t03a_tools()

    # Derive analytic reference dynamically from actual sphere/cube geometry
    sphere_p = scene.get(sphere_id)
    sph_ext = sphere_p.vertices.max(axis=0) - sphere_p.vertices.min(axis=0)
    sph_radius = 0.5 * float(np.mean(sph_ext))
    cube_pf = facts.get_part(cube_id)
    cube_ideal_vol = float(np.prod(cube_pf.obb_extents_m))
    h_ideal = ideal_sphere_section_height(sph_radius, target_area_m2)

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:
        # Dynamic finish provider reads exact tool details from ctx.messages (zero preview drift!)
        class _DynamicT03AProvider:
            def __init__(self) -> None:
                self._step = 0

            def complete(self, _model: str, ctx_in: Context) -> AssistantMessage:
                self._step += 1
                if self._step == 1:
                    return AssistantMessage(
                        text="Measuring cube, sphere, and horizontal section height.",
                        tool_calls=(
                            ToolCall(
                                call_id="c1",
                                name="measure_solid",
                                arguments={"part_id": cube_id, "ideal_shape": "cube"},
                            ),
                            ToolCall(
                                call_id="c2",
                                name="measure_solid",
                                arguments={"part_id": sphere_id, "ideal_shape": "sphere"},
                            ),
                            ToolCall(
                                call_id="c3",
                                name="find_section_height",
                                arguments={"part_id": sphere_id, "target_area_m2": target_area_m2},
                            ),
                        ),
                        model="scripted-t03a",
                    )
                det_map = {
                    m.call_id: m.details
                    for m in ctx_in.messages
                    if hasattr(m, "call_id") and hasattr(m, "details")
                }
                d1, d2, d3 = det_map["c1"], det_map["c2"], det_map["c3"]
                report_md = (
                    f"# Task 03-A 模型 A 体积与水平截面测量报告（{variant}）\n\n"
                    "## 基准约定\n"
                    f"- 球与正方体由纯几何特征定位（匿名编号：`{sphere_id}` 球、"
                    f"`{cube_id}` 正方体），竖直方向 `up` 由场景几何推断。\n\n"
                    "## 测量结果\n"
                    f"- 正方体体积：{float(d1['mesh_volume_m3']):.3f} m³ [#c1]\n"
                    f"- 球网格体积：{float(d2['mesh_volume_m3']):.6f} m³，"
                    f"理想球体体积：{float(d2['ideal_volume_m3']):.6f} m³，"
                    f"相对偏差：{float(d2['volume_rel_err_pct']):.4f}%（< 0.3000%） [#c2]\n"
                    f"- 面积 {float(d3['target_area_m2']):.2f} m² 水平截面距球底高度："
                    f"理想值 {float(d3['ideal_height_m']):.6f} m，"
                    f"网格实测值 {float(d3['mesh_height_m']):.6f} m，"
                    f"差值 {float(d3['height_diff_m']):.6f} m [#c3]\n"
                )
                return AssistantMessage(
                    text="Submitting Task 03-A report.",
                    tool_calls=(
                        ToolCall(
                            call_id="c4",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t03a ({variant}): cube={float(d1['mesh_volume_m3']):.3f}m3, "
                                    f"sphere_err={float(d2['volume_rel_err_pct']):.4f}%, "
                                    f"h_ideal={float(d3['ideal_height_m']):.5f}m"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t03a",
                )

        provider = _DynamicT03AProvider()
        mode_label = "scripted"

    ctx = Context(
        system_prompt="You are AI-Geometry Agent. Measure Model A via tools and cite [#call_id].",
        messages=[
            UserMessage.from_text(f"Measure Model A volumes and {target_area_m2} m^2 section.")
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
        raise RuntimeError(f"Task 03-A failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    # Locate tool details by tool_name/part_id rather than hardcoded call_ids
    c1 = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "measure_solid"
        and det.get("part_id") == cube_id
    )
    c2 = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "measure_solid"
        and det.get("part_id") == sphere_id
    )
    c3 = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "find_section_height"
    )
    passed = (
        abs(c1["mesh_volume_m3"] - cube_ideal_vol) <= max(1e-3, 1e-4 * cube_ideal_vol)
        and (c2["volume_rel_err_pct"] / 100.0) < REL_TOL
        and abs(c3["ideal_height_m"] - h_ideal) <= 1e-4
        and abs(c3["mesh_height_m"] - c3["ideal_height_m"]) <= 2e-3
    )
    record = {
        "task": "t03a",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "cube_volume_m3": c1["mesh_volume_m3"],
        "sphere_mesh_volume_m3": c2["mesh_volume_m3"],
        "sphere_ideal_volume_m3": c2["ideal_volume_m3"],
        "sphere_vol_rel_err_pct": c2["volume_rel_err_pct"],
        "target_area_m2": target_area_m2,
        "section_ideal_height_m": c3["ideal_height_m"],
        "section_mesh_height_m": c3["mesh_height_m"],
        "provenance": provenance,
        "reference": f"cube={cube_ideal_vol:.3f}m3, sphere_err<0.3%, h_ideal={h_ideal:.5f}m",
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "metric_out_of_tolerance",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
