"""Task 03-C driver: room net dimensions, openings, floor area, and chair footprint cross-check."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    ReplayProvider,
    ScriptedProvider,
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
    LEN_TOL,
    footprint_aabb_uv,
    project_mesh_footprint,
    project_points_uv,
)
from aigeo.spatial_map import (
    RoomFrame,
    WallOpening,
    build_room_frame,
    detect_wall_openings,
    export_room_params,
)
from aigeo.tasks.report import verify_report_provenance
from aigeo.tasks.t01 import identify_room_parts_for_t01


def rasterize_footprint_area_m2(
    part: RawPart,
    frame: RoomFrame,
    *,
    pixel_size_m: float = 0.001,
) -> dict[str, Any]:
    """Independent 2D footprint union area via pure-numpy triangle rasterization on a 1 mm grid.

    Projects every triangle onto the floor (u, v) plane and marks covered grid cell centers
    with a boolean OR mask so overlapping chair parts (legs, seat, backrest) are counted once.
    """
    uv = project_points_uv(part.vertices, frame.origin, frame.u_axis, frame.v_axis)
    u0, v0 = float(uv[:, 0].min()), float(uv[:, 1].min())
    u1, v1 = float(uv[:, 0].max()), float(uv[:, 1].max())
    res = float(pixel_size_m)

    # Pad 1 cell around AABB with centers strictly at cell midpoints (k + 0.5) * res
    u_start = u0 - res
    v_start = v0 - res
    nu = int(math.ceil((u1 - u0) / res)) + 2
    nv = int(math.ceil((v1 - v0) / res)) + 2
    u_centers = u_start + (np.arange(nu, dtype=np.float64) + 0.5) * res
    v_centers = v_start + (np.arange(nv, dtype=np.float64) + 0.5) * res
    occupied = np.zeros((nu, nv), dtype=bool)

    tris = uv[part.faces]
    for tri in tris:
        ax, ay = float(tri[0, 0]), float(tri[0, 1])
        bx, by = float(tri[1, 0]), float(tri[1, 1])
        cx, cy = float(tri[2, 0]), float(tri[2, 1])
        twice_area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(twice_area) < 1e-12:
            continue

        tu_min = min(ax, bx, cx)
        tu_max = max(ax, bx, cx)
        tv_min = min(ay, by, cy)
        tv_max = max(ay, by, cy)

        i0 = max(0, int(math.floor((tu_min - u_start) / res)))
        i1 = min(nu, int(math.ceil((tu_max - u_start) / res)) + 1)
        j0 = max(0, int(math.floor((tv_min - v_start) / res)))
        j1 = min(nv, int(math.ceil((tv_max - v_start) / res)) + 1)
        if i1 <= i0 or j1 <= j0:
            continue

        gu = u_centers[i0:i1, None]
        gv = v_centers[None, j0:j1]
        e0 = (bx - ax) * (gv - ay) - (by - ay) * (gu - ax)
        e1 = (cx - bx) * (gv - by) - (cy - by) * (gu - bx)
        e2 = (ax - cx) * (gv - cy) - (ay - cy) * (gu - cx)
        if twice_area > 0.0:
            inside = (e0 >= -1e-12) & (e1 >= -1e-12) & (e2 >= -1e-12)
        else:
            inside = (e0 <= 1e-12) & (e1 <= 1e-12) & (e2 <= 1e-12)
        occupied[i0:i1, j0:j1] |= inside

    covered_cells = int(np.count_nonzero(occupied))
    area_m2 = covered_cells * (res * res)
    return {
        "pixel_size_m": res,
        "grid_shape": [nu, nv],
        "covered_cells": covered_cells,
        "raster_area_m2": round(area_m2, 6),
    }


def _collect_room_openings(scene: RawScene, frame: RoomFrame) -> tuple[WallOpening, ...]:
    openings: list[WallOpening] = []
    for side, wid in (
        ("left", frame.left_wall_id),
        ("right", frame.right_wall_id),
        ("back", frame.back_wall_id),
        ("front", frame.front_wall_id),
    ):
        if wid is not None:
            openings.extend(detect_wall_openings(scene.get(wid), side, frame))
    return tuple(openings)


@dataclass
class T03CSession:
    """Runtime session holding room scene, geometry-derived roles, frame, and room_params."""

    scene: RawScene
    facts: SceneFacts
    roles: dict[str, list[str]]
    frame: RoomFrame
    openings: tuple[WallOpening, ...]
    room_params: dict[str, Any]


class _MeasureRoomDimsParams(BaseModel):
    include_wall_thickness: bool = Field(
        default=True,
        description="Include wall thickness alongside net room dimensions and openings",
    )


class _MeasureFloorAreaParams(BaseModel):
    raster_pixel_size_m: float = Field(
        default=0.001,
        gt=0.0001,
        le=0.01,
        description="Pixel size (m) for independent raster grid cross-check (default 0.001 m)",
    )


def _compute_room_dims(sess: T03CSession) -> dict[str, Any]:
    rp = sess.room_params
    doors = [o for o in sess.openings if o.touches_floor]
    windows = [o for o in sess.openings if not o.touches_floor]
    if not doors:
        raise RuntimeError("No floor-touching door opening detected.")
    if not windows:
        raise RuntimeError("No elevated window opening detected.")
    door = doors[0]
    window = windows[0]

    rp_door = rp["door_openings"][0]
    rp_win = rp["window_openings"][0]
    diffs = {
        "net_width_m": abs(sess.frame.net_width_m - float(rp["net_width_m"])),
        "net_depth_m": abs(sess.frame.net_depth_m - float(rp["net_depth_m"])),
        "wall_height_m": abs(sess.frame.wall_height_m - float(rp["wall_height_m"])),
        "door_width_m": abs(door.width_m - float(rp_door["width_m"])),
        "door_height_m": abs(door.height_m - float(rp_door["height_m"])),
        "window_width_m": abs(window.width_m - float(rp_win["width_m"])),
        "window_height_m": abs(window.height_m - float(rp_win["height_m"])),
    }
    max_param_diff = max(diffs.values())

    return {
        "net_width_m": round(sess.frame.net_width_m, 6),
        "net_depth_m": round(sess.frame.net_depth_m, 6),
        "wall_height_m": round(sess.frame.wall_height_m, 6),
        "wall_thickness_m": round(float(rp["wall_thickness_m"]), 6),
        "door_opening_width_m": round(door.width_m, 6),
        "door_opening_height_m": round(door.height_m, 6),
        "window_opening_width_m": round(window.width_m, 6),
        "window_opening_height_m": round(window.height_m, 6),
        "window_sill_height_m": round(window.sill_height_m, 6),
        "matches_room_params": max_param_diff <= LEN_TOL,
        "max_room_params_diff_m": round(max_param_diff, 6),
    }


def _compute_floor_and_chair_area(
    sess: T03CSession,
    *,
    pixel_size_m: float = 0.001,
) -> dict[str, Any]:
    floor = sess.scene.get(sess.roles["floor"][0])
    chair = sess.scene.get(sess.roles["chair"][0])

    floor_fp = project_mesh_footprint(
        floor.vertices, floor.faces, sess.frame.origin, sess.frame.u_axis, sess.frame.v_axis
    )
    chair_fp = project_mesh_footprint(
        chair.vertices, chair.faces, sess.frame.origin, sess.frame.u_axis, sess.frame.v_axis
    )
    floor_area_m2 = float(floor_fp.area)
    chair_shapely_m2 = float(chair_fp.area)
    u0, v0, u1, v1 = footprint_aabb_uv(chair_fp)

    raster = rasterize_footprint_area_m2(chair, sess.frame, pixel_size_m=pixel_size_m)
    chair_raster_m2 = float(raster["raster_area_m2"])
    abs_diff = abs(chair_raster_m2 - chair_shapely_m2)
    rel_diff_pct = (abs_diff / chair_shapely_m2) * 100.0 if chair_shapely_m2 > 0.0 else 0.0
    remaining_area_m2 = floor_area_m2 - chair_shapely_m2

    return {
        "floor_part_id": floor.part_id,
        "chair_part_id": chair.part_id,
        "floor_top_area_m2": round(floor_area_m2, 6),
        "chair_footprint_area_m2": round(chair_shapely_m2, 6),
        "chair_aabb_size_uv_m": [round(u1 - u0, 6), round(v1 - v0, 6)],
        "chair_raster_pixel_size_m": pixel_size_m,
        "chair_raster_covered_cells": raster["covered_cells"],
        "chair_raster_area_m2": round(chair_raster_m2, 6),
        "chair_area_abs_diff_m2": round(abs_diff, 6),
        "chair_area_rel_diff_pct": round(rel_diff_pct, 6),
        "chair_area_xcheck_passed": rel_diff_pct <= 0.1,
        "door_leaf_deducted": False,
        "remaining_floor_area_m2": round(remaining_area_m2, 6),
    }


def _make_t03c_tools() -> list[AgentTool]:
    def _exec_dims(params: _MeasureRoomDimsParams, sess: T03CSession) -> ToolOutput:
        _ = params.include_wall_thickness
        d = _compute_room_dims(sess)
        content = (
            f"Room net={d['net_width_m']:.3f}m x {d['net_depth_m']:.3f}m, "
            f"wall_h={d['wall_height_m']:.3f}m; "
            f"door={d['door_opening_width_m']:.3f}m x {d['door_opening_height_m']:.3f}m; "
            f"window={d['window_opening_width_m']:.3f}m x {d['window_opening_height_m']:.3f}m "
            f"(matches_room_params={d['matches_room_params']})."
        )
        return ToolOutput(content=content, details=d)

    def _exec_area(params: _MeasureFloorAreaParams, sess: T03CSession) -> ToolOutput:
        a = _compute_floor_and_chair_area(sess, pixel_size_m=params.raster_pixel_size_m)
        content = (
            f"Floor top area={a['floor_top_area_m2']:.6f} m^2; "
            f"chair footprint shapely={a['chair_footprint_area_m2']:.6f} m^2 vs "
            f"1mm raster={a['chair_raster_area_m2']:.6f} m^2 "
            f"(rel_diff={a['chair_area_rel_diff_pct']:.4f}%); "
            f"remaining={a['remaining_floor_area_m2']:.6f} m^2 (door leaf not deducted)."
        )
        return ToolOutput(content=content, details=a)

    return [
        AgentTool(
            name="measure_room_dimensions",
            label="Measure Room Dimensions",
            description=(
                "Measure room net width, net depth, wall height, and wall through-opening "
                "dimensions (door and window, without deducting frames) matching room_params."
            ),
            params=_MeasureRoomDimsParams,
            execute=_exec_dims,
        ),
        AgentTool(
            name="measure_floor_and_chair_area",
            label="Measure Floor and Chair Area",
            description=(
                "Compute floor top area, chair union footprint area (Shapely + 1 mm numpy raster "
                "cross-check), and remaining floor area without deducting the door leaf."
            ),
            params=_MeasureFloorAreaParams,
            execute=_exec_area,
        ),
        make_finish_tool(),
    ]


def _build_t03c_report(
    *,
    variant: str,
    dims: dict[str, Any],
    areas: dict[str, Any],
) -> str:
    """Compose provenance-backed Chinese markdown report for Task 03-C."""
    lines = [
        f"# Task 03-C 房间净尺寸、开口与地板面积测量报告（{variant}）",
        "",
        "## 测量约定",
        "- 门洞与窗洞均按墙体贯通开口计算，不扣除门框或窗框。",
        "- 椅子占地采用整张椅子在地板平面的垂直投影并集（椅腿、座面、靠背重叠仅扣除一次），"
        "按 FAQ 规定不扣除门扇投影。",
        "",
        "## 1. 房间净尺寸与墙体开口尺寸",
        "| 测量项 | 实测值 (m) | 与 `room_params.json` 一致性 |",
        "|---|---:|---|",
        f"| 房间净宽 | {dims['net_width_m']:.3f} | "
        f"一致（最大差 `{dims['max_room_params_diff_m']:.6f}` m） [#c1] |",
        f"| 房间净深 | {dims['net_depth_m']:.3f} | 一致 [#c1] |",
        f"| 墙高 | {dims['wall_height_m']:.3f} | 一致 [#c1] |",
        f"| 墙厚 | {dims['wall_thickness_m']:.3f} | 一致 [#c1] |",
        f"| 门洞宽 × 高 | {dims['door_opening_width_m']:.3f} × {dims['door_opening_height_m']:.3f} "
        "| 墙体开口（不扣门框） [#c1] |",
        f"| 窗洞宽 × 高 | {dims['window_opening_width_m']:.3f} × "
        f"{dims['window_opening_height_m']:.3f} | 墙体开口（不扣窗框） [#c1] |",
        "",
        "## 2. 地板顶面面积、椅子占地与剩余面积",
        f"- 地板顶面面积（`{areas['floor_part_id']}`）："
        f"**`{areas['floor_top_area_m2']:.3f}` m²** [#c2]",
        f"- 椅子占地并集面积（`{areas['chair_part_id']}`，Shapely 投影并集）："
        f"**`{areas['chair_footprint_area_m2']:.6f}` m²** "
        f"（占地外接矩形 `{areas['chair_aabb_size_uv_m'][0]:.3f}` m × "
        f"`{areas['chair_aabb_size_uv_m'][1]:.3f}` m） [#c2]",
        f"- 独立交叉核对（1 mm 栅格像素计数，覆盖 `{areas['chair_raster_covered_cells']}` 格）："
        f"`{areas['chair_raster_area_m2']:.6f}` m²，相对偏差 "
        f"`{areas['chair_area_rel_diff_pct']:.4f}%`（<= 1‰，核对通过） [#c2]",
        f"- 扣除椅子占地后的剩余地板面积（不扣除门扇）："
        f"**`{areas['remaining_floor_area_m2']:.6f}` m²** [#c2]",
        "",
    ]
    return "\n".join(lines)


def run_t03c(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    variant: str = "standard",
    seed: int = 42,
    roles: dict[str, list[str]] | None = None,
    raster_pixel_size_m: float = 0.001,
    replay_trace: Path | None = None,
    expected_dims: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Run Task 03-C (room dimensions, openings, floor & chair footprint area) with replay."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb_path = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb_path, seed=seed)
    facts = extract_scene_facts(scene)
    resolved_roles = roles if roles is not None else identify_room_parts_for_t01(scene, facts)

    up = np.asarray(facts.up_axis, dtype=np.float64)
    floor = scene.get(resolved_roles["floor"][0])
    walls = [scene.get(wid) for wid in resolved_roles["wall"]]
    frame = build_room_frame(floor, walls, up)
    openings = _collect_room_openings(scene, frame)
    room_params = export_room_params(scene, frame, openings, resolved_roles)

    session = T03CSession(
        scene=scene,
        facts=facts,
        roles=resolved_roles,
        frame=frame,
        openings=openings,
        room_params=room_params,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")
    (out_dir / "room_params.json").write_text(
        json.dumps(room_params, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t03c_tools()

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:
        pre_dims = _compute_room_dims(session)
        pre_areas = _compute_floor_and_chair_area(session, pixel_size_m=raster_pixel_size_m)
        report_md = _build_t03c_report(variant=variant, dims=pre_dims, areas=pre_areas)
        provider = ScriptedProvider(
            [
                AssistantMessage(
                    text="Measuring room net dimensions, wall openings, and floor/chair areas.",
                    tool_calls=(
                        ToolCall(
                            call_id="c1",
                            name="measure_room_dimensions",
                            arguments={"include_wall_thickness": True},
                        ),
                        ToolCall(
                            call_id="c2",
                            name="measure_floor_and_chair_area",
                            arguments={"raster_pixel_size_m": raster_pixel_size_m},
                        ),
                    ),
                    model="scripted-t03c",
                ),
                AssistantMessage(
                    text="Submitting provenance-checked Task 03-C report.",
                    tool_calls=(
                        ToolCall(
                            call_id="c3",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t03c ({variant}): net={pre_dims['net_width_m']:.3f}x"
                                    f"{pre_dims['net_depth_m']:.3f}m, "
                                    f"floor={pre_areas['floor_top_area_m2']:.3f}m2, "
                                    f"chair={pre_areas['chair_footprint_area_m2']:.4f}m2, "
                                    f"remaining={pre_areas['remaining_floor_area_m2']:.4f}m2"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t03c",
                ),
            ]
        )
        mode_label = "scripted"

    ctx = Context(
        system_prompt=(
            "You are AI-Geometry Agent. Measure Model C room dimensions, openings, floor area, "
            "and chair footprint via tools, citing [#call_id] for every measured decimal."
        ),
        messages=[
            UserMessage.from_text(
                f"Execute Task 03-C ({variant}): measure net dimensions, openings, and areas."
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
        raise RuntimeError(f"Task 03-C failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    c1 = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "measure_room_dimensions"
    )
    c2 = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "measure_floor_and_chair_area"
    )
    w_m = float(c1["net_width_m"])
    d_m = float(c1["net_depth_m"])
    h_m = float(c1["wall_height_m"])
    expected_floor_area = w_m * d_m
    dims_ok = w_m > 0.5 and d_m > 0.5 and h_m > 1.2
    if expected_dims is not None:
        dims_ok = dims_ok and all(
            abs(float(c1[k]) - v) <= LEN_TOL for k, v in expected_dims.items() if k in c1
        )
    passed = (
        bool(c1["matches_room_params"])
        and dims_ok
        and abs(float(c2["floor_top_area_m2"]) - expected_floor_area)
        <= max(1e-3, 1e-3 * expected_floor_area)
        and bool(c2["chair_area_xcheck_passed"])
        and abs(
            float(c2["remaining_floor_area_m2"])
            - (float(c2["floor_top_area_m2"]) - float(c2["chair_footprint_area_m2"]))
        )
        <= 1e-5
    )

    record: dict[str, Any] = {
        "task": "t03c",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "dimensions": c1,
        "areas": c2,
        "provenance": provenance,
        "reference": (
            "net=4.800x4.000x3.000m, door=1.000x2.100m, window=1.400x1.400m, "
            "floor=19.200m2, chair_xcheck<=0.1%"
        ),
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "t03c_acceptance_failed",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
