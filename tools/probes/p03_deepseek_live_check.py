"""D2-S4 & D2-S7 live probe: DeepSeek text tool-calling, thinking mode, and vision input.

Requires DEEPSEEK_API_KEY in environment or .env. Exits cleanly with instructions if key is missing.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw
from pydantic import BaseModel, Field

from aigeo.agent import (
    AgentTool,
    Context,
    DeepSeekProvider,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    has_api_key,
    make_finish_tool,
    visual_check_claims,
)
from aigeo.agent.llm import _read_env_key

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "outputs" / "probes" / "p03_deepseek_live"


class _EchoDistParams(BaseModel):
    value_m: float = Field(..., gt=0.0, description="Sample positive distance in meters")


def main() -> int:
    if not has_api_key("DEEPSEEK_API_KEY"):
        print("SKIPPED: DEEPSEEK_API_KEY not found in environment or .env.")
        return 0

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    model = _read_env_key("DEEPSEEK_MODEL") or "deepseek-chat"
    provider = DeepSeekProvider(thinking=False)

    # 1. D2-S4 live tool-calling test (non-thinking)
    tool = AgentTool(
        name="echo_distance",
        label="Echo Distance",
        description="Return exact measured distance for provenance test.",
        params=_EchoDistParams,
        execute=lambda p, _s: ToolOutput(
            content=f"measured_m={p.value_m:.4f}",
            details={"measured_m": round(p.value_m, 6)},
        ),
    )
    trace_path = OUT_DIR / "live_tool_trace.jsonl"
    writer = TraceWriter(trace_path)
    ctx = Context(
        system_prompt=(
            "Call echo_distance with value_m=0.47, then call finish alone citing [#call_id]."
        ),
        messages=[UserMessage.from_text("Run echo_distance(0.47) and finish.")],
        tools=[tool, make_finish_tool()],
    )
    res = agent_loop(ctx, provider, {}, model=model, max_turns=5, emit=writer.emit)
    print("D2-S4 live tool call:", {"finished": res.finished, "turns": res.turns, "model": model})

    # 1b. D2-S4 live thinking-mode tool-calling test (verifies reasoning_content echo)
    think_res_summary: dict[str, object]
    try:
        think_provider = DeepSeekProvider(thinking=True)
        think_trace = OUT_DIR / "live_thinking_trace.jsonl"
        think_writer = TraceWriter(think_trace)
        think_ctx = Context(
            system_prompt=(
                "Call echo_distance with value_m=1.25, then call finish alone citing [#call_id]."
            ),
            messages=[UserMessage.from_text("Run echo_distance(1.25) and finish.")],
            tools=[tool, make_finish_tool()],
        )
        t_res = agent_loop(
            think_ctx, think_provider, {}, model=model, max_turns=5, emit=think_writer.emit
        )
        think_res_summary = {"status": "ok", "finished": t_res.finished, "turns": t_res.turns}
    except Exception as exc:  # noqa: BLE001
        think_res_summary = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
    print("D2-S4 thinking mode:", think_res_summary)

    # 2. D2-S7 live vision test on a simple geometric diagram
    img_path = OUT_DIR / "vision_test.png"
    img = Image.new("RGB", (320, 200), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 140, 140], fill=(220, 60, 60), outline=(0, 0, 0), width=3)
    draw.ellipse([180, 50, 280, 150], fill=(60, 100, 220), outline=(0, 0, 0), width=3)
    img.save(img_path)

    v_res = visual_check_claims(
        img_path,
        [
            "There is a red square on the left side of the image.",
            "There is a blue circle on the right side of the image.",
        ],
        model=model,
    )
    summary = {
        "model": model,
        "tool_call_check": {"finished": res.finished, "turns": res.turns},
        "thinking_check": think_res_summary,
        "vision_check": v_res,
    }
    (OUT_DIR / "probe_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("D2-S7 live vision result:", v_res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
