"""D1 end-to-end smoke driver: io -> facts -> frame/openings -> scripted/replay Agent -> report."""

from __future__ import annotations

import json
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
from aigeo.io import RawScene, extract_official_glb, load_glb
from aigeo.spatial_map import (
    RoomFrame,
    WallOpening,
    build_room_frame,
    detect_wall_openings,
    door_distance_m,
    load_roles_file,
    place_part_at_uv,
    resolve_roles,
)
from aigeo.tasks.report import verify_report_provenance


@dataclass
class D1Session:
    """Mutable session container for the D1 foundation smoke run."""

    scene: RawScene
    facts: SceneFacts
    frame: RoomFrame
    door_opening: WallOpening
    chair_id: str


class _MeasureDoorPosParams(BaseModel):
    target_u_m: float = Field(..., ge=0.0, le=10.0)
    target_v_m: float = Field(..., ge=0.0, le=10.0)
    label: str = Field(default="pos")


class _FrameInfoParams(BaseModel):
    pass


def _build_d1_tools() -> list[AgentTool]:
    def _exec_frame(_params: _FrameInfoParams, sess: D1Session) -> ToolOutput:
        f = sess.frame
        d = sess.door_opening
        details: dict[str, Any] = {
            "net_width_m": round(f.net_width_m, 6),
            "net_depth_m": round(f.net_depth_m, 6),
            "wall_height_m": round(f.wall_height_m, 6),
            "door_width_m": round(d.width_m, 6),
            "door_height_m": round(d.height_m, 6),
            "threshold_u_m": round(d.threshold_p0_uv[0], 6),
            "threshold_v_min_m": round(d.threshold_p0_uv[1], 6),
            "threshold_v_max_m": round(d.threshold_p1_uv[1], 6),
        }
        return ToolOutput(
            content=(
                f"Room net_width={f.net_width_m:.3f}m, net_depth={f.net_depth_m:.3f}m, "
                f"wall_height={f.wall_height_m:.3f}m; "
                f"door threshold u={d.threshold_p0_uv[0]:.3f}m, "
                f"v=[{d.threshold_p0_uv[1]:.3f}, {d.threshold_p1_uv[1]:.3f}]m"
            ),
            details=details,
        )

    def _exec_measure(params: _MeasureDoorPosParams, sess: D1Session) -> ToolOutput:
        chair = sess.scene.get(sess.chair_id)
        placed = place_part_at_uv(chair, sess.frame, params.target_u_m, params.target_v_m)
        dist = door_distance_m(placed, sess.door_opening, sess.frame)
        details = {
            "label": params.label,
            "target_u_m": params.target_u_m,
            "target_v_m": params.target_v_m,
            "door_distance_m": round(dist, 6),
        }
        return ToolOutput(
            content=(
                f"{params.label} (u={params.target_u_m:.2f}m, v={params.target_v_m:.2f}m): "
                f"door_distance_m={dist:.4f}m"
            ),
            details=details,
        )

    return [
        AgentTool(
            name="get_room_frame",
            label="Get Room Frame",
            description="Return room net dimensions and door threshold segment.",
            params=_FrameInfoParams,
            execute=_exec_frame,
        ),
        AgentTool(
            name="measure_chair_door_distance",
            label="Measure Chair Door Distance",
            description="Place chair copy at (target_u_m, target_v_m) and measure door distance.",
            params=_MeasureDoorPosParams,
            execute=_exec_measure,
        ),
        make_finish_tool(),
    ]


def run_d1_demo(
    *,
    zip_path: Path,
    roles_path: Path,
    out_dir: Path,
    seed: int = 42,
    replay_trace: Path | None = None,
) -> Path:
    """Run D1 end-to-end foundation pipeline and write artifacts into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    glb_path = extract_official_glb(zip_path, out_dir.parent / "models")
    scene = load_glb(glb_path, seed=seed)
    facts = extract_scene_facts(scene)

    roles_by_sig = load_roles_file(roles_path)
    resolved = resolve_roles(scene, roles_by_sig)
    floor = scene.get(resolved["floor"][0])
    walls = [scene.get(pid) for pid in resolved["wall"]]
    chair_id = resolved["chair"][0]

    frame = build_room_frame(floor, walls, np.asarray(facts.up_axis, dtype=np.float64))
    if frame.left_wall_id is None:
        raise RuntimeError("No left wall found in room frame.")
    left_openings = detect_wall_openings(scene.get(frame.left_wall_id), "left", frame)
    if not left_openings:
        raise RuntimeError("No door opening detected on left wall.")

    session = D1Session(
        scene=scene,
        facts=facts,
        frame=frame,
        door_opening=left_openings[0],
        chair_id=chair_id,
    )

    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")
    (out_dir / "spatial_map.json").write_text(
        json.dumps(
            {
                "frame": frame.to_dict(),
                "door_opening": left_openings[0].to_dict(),
                "roles_source": "explicit_--roles",
                "resolved_roles": resolved,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _build_d1_tools()

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        model_name = "replay-d1"
    else:
        # Scripted D1 smoke run: includes one intentional bad arg + recovery + isolated finish
        provider = ScriptedProvider(
            [
                AssistantMessage(
                    text="Inspecting room frame and measuring position 1 (with one bad arg test).",
                    tool_calls=(
                        ToolCall(call_id="c1", name="get_room_frame", arguments={}),
                        ToolCall(
                            call_id="c2",
                            name="measure_chair_door_distance",
                            arguments={"target_u_m": -5.0, "target_v_m": 1.62, "label": "bad"},
                        ),
                    ),
                    model="scripted-d1",
                ),
                AssistantMessage(
                    text="Corrected parameters; measuring positions 1, 2, 3.",
                    tool_calls=(
                        ToolCall(
                            call_id="c3",
                            name="measure_chair_door_distance",
                            arguments={"target_u_m": 0.70, "target_v_m": 1.62, "label": "pos1"},
                        ),
                        ToolCall(
                            call_id="c4",
                            name="measure_chair_door_distance",
                            arguments={"target_u_m": 1.60, "target_v_m": 1.62, "label": "pos2"},
                        ),
                        ToolCall(
                            call_id="c5",
                            name="measure_chair_door_distance",
                            arguments={"target_u_m": 1.20, "target_v_m": 2.40, "label": "pos3"},
                        ),
                    ),
                    model="scripted-d1",
                ),
                AssistantMessage(
                    text="Submitting verified D1 report.",
                    tool_calls=(
                        ToolCall(
                            call_id="c6",
                            name="finish",
                            arguments={
                                "summary": (
                                    "D1 foundation verified: "
                                    "pos1=0.4700, pos2=1.3700, pos3=1.1962 m"
                                ),
                                "report": (
                                    "# D1 Foundation Verification Report\n\n"
                                    "- Room net width: 4.800 m, net depth: 4.000 m, "
                                    "wall height: 3.000 m [#c1]\n"
                                    "- Door threshold: u = 0.000 m, v in [0.450, 1.450] m [#c1]\n"
                                    "- Position 1 (0.70, 1.62): door distance = 0.4700 m [#c3]\n"
                                    "- Position 2 (1.60, 1.62): door distance = 1.3700 m [#c4]\n"
                                    "- Position 3 (1.20, 2.40): door distance = 1.1962 m [#c5]\n"
                                ),
                            },
                        ),
                    ),
                    model="scripted-d1",
                ),
            ]
        )
        model_name = "scripted-d1"

    ctx = Context(
        system_prompt="You are AI-Geometry Agent. Never compute numbers mentally; cite [#call_id].",
        messages=[
            UserMessage.from_text("Verify room frame, door opening, and pos1/2/3 distances.")
        ],
        tools=tools,
    )
    res = agent_loop(
        ctx,
        provider,
        session,
        model=model_name,
        emit=writer.emit,
        verify_replay_hashes=verify_hashes,
    )
    if not res.finished or not res.finish_report:
        raise RuntimeError(f"D1 agent run did not finish cleanly: {res.stop_reason}")

    verify_report_provenance(res.finish_report, trace_path)
    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    return out_dir
