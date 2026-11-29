"""Isolated visual verification tool and render_view / visual_check AgentTools (§6.5)."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from aigeo.agent.llm import DeepSeekProvider, LLMProvider, _read_env_key
from aigeo.agent.tools import RoomSession
from aigeo.agent.types import AgentTool, Context, ImageContent, TextContent, ToolOutput, UserMessage
from aigeo.io import RawPart
from aigeo.spatial_map.render import render_room_v1_views, render_topview_evidence_png

VISION_SYSTEM_PROMPT = (
    "You are an independent visual verification checker for neutral 3D geometry renders.\n"
    "Rules:\n"
    "1. Inspect ONLY the attached image and evaluate each listed claim qualitatively.\n"
    "2. Never calculate or output numeric measurements; classify each claim strictly as "
    "'agree', 'disagree', or 'unsure'.\n"
    "3. Respond ONLY with valid JSON of the form:\n"
    '{"verdicts": [{"claim": "<claim text>", "verdict": "agree|disagree|unsure", '
    '"reason": "<concise visual reason>"}]}'
)

_VALID_VERDICTS = frozenset({"agree", "disagree", "unsure"})


def _guess_mime_type(image_path: Path) -> str:
    suffix = image_path.suffix.lower()
    if suffix in (".jpg", ".jpeg"):
        return "image/jpeg"
    if suffix == ".webp":
        return "image/webp"
    return "image/png"


def _extract_json_payload(raw_text: str) -> Any:
    """Parse raw JSON or fenced ```json ... ``` blocks from LLM output."""
    text = raw_text.strip()
    if not text:
        raise ValueError("Empty vision model response.")
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Fallback: locate first top-level JSON object or array
        for open_ch, close_ch in (("{", "}"), ("[", "]")):
            start = text.find(open_ch)
            end = text.rfind(close_ch)
            if start != -1 and end > start:
                return json.loads(text[start : end + 1])
        raise


def _parse_verdicts(raw_text: str, claims: Sequence[str]) -> tuple[list[dict[str, str]], bool]:
    """Normalize parsed JSON verdicts into [{claim, verdict, reason}, ...]."""
    try:
        payload = _extract_json_payload(raw_text)
    except (ValueError, json.JSONDecodeError):
        fallback = [
            {
                "claim": c,
                "verdict": "unsure",
                "reason": "unparseable_vision_response",
            }
            for c in claims
        ]
        return fallback, False

    raw_items: list[Any]
    if isinstance(payload, dict) and isinstance(payload.get("verdicts"), list):
        raw_items = payload["verdicts"]
    elif isinstance(payload, list):
        raw_items = payload
    else:
        fallback = [
            {
                "claim": c,
                "verdict": "unsure",
                "reason": "unexpected_vision_json_schema",
            }
            for c in claims
        ]
        return fallback, False

    parsed: list[dict[str, str]] = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        default_claim = claims[idx] if idx < len(claims) else ""
        claim_text = str(item.get("claim") or default_claim)
        raw_verdict = str(item.get("verdict", "unsure")).strip().lower()
        verdict = raw_verdict if raw_verdict in _VALID_VERDICTS else "unsure"
        reason = str(item.get("reason", "")).strip()
        parsed.append({"claim": claim_text, "verdict": verdict, "reason": reason})

    if not parsed:
        fallback = [
            {
                "claim": c,
                "verdict": "unsure",
                "reason": "empty_verdicts_list",
            }
            for c in claims
        ]
        return fallback, False

    return parsed, True


def visual_check_claims(
    image_path: Path | str,
    claims: Sequence[str],
    *,
    model: str = "deepseek-chat",
    provider: LLMProvider | None = None,
) -> dict[str, Any]:
    """Run an isolated one-shot multimodal check of qualitative claims against an image.

    Uses a fresh Context containing ONLY VISION_SYSTEM_PROMPT and a single UserMessage
    (TextContent + ImageContent), with zero main conversation history (§6.5).
    Returns status='skipped' cleanly when no DEEPSEEK_API_KEY and no provider are available.
    """
    claim_list = [str(c) for c in claims]
    img_p = Path(image_path)

    active_provider = provider
    active_model = model
    if active_provider is None:
        vision_key = _read_env_key("VISION_API_KEY")
        vision_base_url = _read_env_key("VISION_BASE_URL")
        vision_model_env = _read_env_key("VISION_MODEL")
        api_key = vision_key or _read_env_key("DEEPSEEK_API_KEY")
        if vision_model_env and model == "deepseek-chat":
            active_model = vision_model_env
        if not api_key:
            return {
                "status": "skipped",
                "reason": "no_vision_api_key",
                "verdicts": [],
            }
        try:
            active_provider = DeepSeekProvider(
                api_key=api_key,
                base_url=vision_base_url or None,
                thinking=False,
            )
        except Exception as exc:
            return {
                "status": "skipped",
                "reason": f"vision_provider_init_error:{type(exc).__name__}",
                "verdicts": [],
            }

    if not img_p.exists():
        raise FileNotFoundError(f"Rendered image not found for visual_check: {img_p}")

    if not claim_list:
        return {
            "status": "ok",
            "model": model,
            "image_path": str(img_p),
            "verdicts": [],
        }

    numbered = "\n".join(f"{i}. {c}" for i, c in enumerate(claim_list, start=1))
    prompt = (
        f"Inspect the attached image and return JSON verdicts for each claim below:\n{numbered}"
    )

    # Strictly isolated single-turn Context: ZERO main conversation history and ZERO tools.
    isolated_ctx = Context(
        system_prompt=VISION_SYSTEM_PROMPT,
        messages=[
            UserMessage(
                content=(
                    TextContent(text=prompt),
                    ImageContent(path=str(img_p), mime_type=_guess_mime_type(img_p)),
                )
            )
        ],
        tools=[],
    )

    try:
        resp = active_provider.complete(active_model, isolated_ctx)
    except Exception as exc:
        if provider is None:
            return {
                "status": "skipped",
                "reason": f"vision_provider_error:{type(exc).__name__}",
                "verdicts": [],
            }
        raise

    verdicts, parsed_ok = _parse_verdicts(resp.text, claim_list)
    return {
        "status": "ok" if parsed_ok else "parse_error",
        "model": resp.model,
        "image_path": str(img_p),
        "verdicts": verdicts,
        "usage": resp.usage.to_dict(),
        "latency_ms": round(resp.latency_ms, 2),
    }


ViewKind = Literal["v1_all", "v1_perspective", "v1_topview", "v2_topview"]


class RenderViewParams(BaseModel):
    """Parameters for render_view software rendering tool (no OpenGL)."""

    branch_id: str = Field(default="main", description="Geometry branch identifier to render")
    view: ViewKind = Field(
        default="v1_all",
        description="View: v1_all (perspective+topview), v1_perspective, v1_topview, v2_topview",
    )
    annotate: bool = Field(
        default=True,
        description="Draw anonymous part_id labels and frame axes on V1 views",
    )
    prefix: str = Field(default="", description="Optional filename prefix for output PNG(s)")
    door_clearance_m: float = Field(
        default=1.0,
        gt=0.0,
        le=20.0,
        description="Door clearance radius in meters for v2_topview evidence PNG",
    )
    out_dir: str | None = Field(
        default=None,
        description="Optional output directory override for rendered PNG files",
    )


class VisualCheckParams(BaseModel):
    """Parameters for isolated visual_check verification tool (§6.5)."""

    image_path: str = Field(..., min_length=1, description="Path to a rendered PNG image")
    claims: list[str] = Field(
        ...,
        min_length=1,
        description="List of qualitative spatial claims to verify visually against the image",
    )
    model: str | None = Field(
        default=None,
        description="Optional vision model identifier override",
    )


def _select_room_parts(session: RoomSession, branch_id: str) -> list[RawPart]:
    """Pick room spatial-group parts if identifiable via frame/facts, else all branch parts."""
    all_parts = list(session.branches.parts_of(branch_id))
    frame = session.frame
    if frame is None:
        return all_parts

    seed_ids = [
        pid
        for pid in (
            frame.left_wall_id,
            frame.right_wall_id,
            frame.back_wall_id,
            frame.front_wall_id,
            *(session.roles.get("floor", [])),
        )
        if pid is not None
    ]
    if seed_ids and session.facts is not None:
        for group in session.facts.groups:
            gset = set(group.part_ids)
            if any(sid in gset for sid in seed_ids):
                return [p for p in all_parts if p.part_id in gset]
    return all_parts


def make_vision_tools(
    *,
    out_dir: Path | str | None = None,
    vision_provider: LLMProvider | None = None,
    vision_model: str = "deepseek-chat",
) -> list[AgentTool]:
    """Create read-only render_view and visual_check AgentTools (mutates=False)."""

    def _execute_render_view(params: RenderViewParams, session: RoomSession) -> ToolOutput:
        if session.frame is None:
            raise ValueError("RoomFrame is not initialized on session; build frame first.")
        if params.branch_id not in session.branches.branch_ids():
            raise KeyError(f"Unknown branch_id: {params.branch_id!r}")

        target_dir = (
            Path(params.out_dir)
            if params.out_dir
            else (
                Path(out_dir)
                if out_dir is not None
                else Path(getattr(session, "views_dir", "outputs/views"))
            )
        )
        prefix = params.prefix or f"{params.branch_id}_v1"

        if params.view == "v2_topview":
            out_path = target_dir / f"{params.prefix or params.branch_id}_v2_topview.png"
            rendered = render_topview_evidence_png(
                session.frame,
                session.role_parts(params.branch_id, "wall"),
                [o for o in session.openings if o.touches_floor],
                session.role_parts(params.branch_id, "chair"),
                out_path,
                door_clearance_m=params.door_clearance_m,
                title=f"V2 Evidence Top-View ({params.branch_id})",
            )
            details = {
                "branch_id": params.branch_id,
                "view": params.view,
                "paths": {"topview": str(rendered)},
                "primary_path": str(rendered),
            }
            return ToolOutput(
                content=f"Rendered v2_topview PNG: {rendered}",
                details=details,
            )

        parts = _select_room_parts(session, params.branch_id)
        views = render_room_v1_views(
            parts,
            session.frame,
            target_dir,
            prefix=prefix,
            annotate=params.annotate,
        )
        if params.view == "v1_perspective":
            primary = views["perspective"]
            selected = {"perspective": str(primary)}
        elif params.view == "v1_topview":
            primary = views["topview"]
            selected = {"topview": str(primary)}
        else:
            primary = views["perspective"]
            selected = {k: str(v) for k, v in views.items()}

        details = {
            "branch_id": params.branch_id,
            "view": params.view,
            "paths": selected,
            "primary_path": str(primary),
            "part_count": len(parts),
        }
        paths_str = ", ".join(f"{k}={v}" for k, v in selected.items())
        return ToolOutput(
            content=f"Rendered V1 views ({params.view}): {paths_str}",
            details=details,
        )

    def _execute_visual_check(params: VisualCheckParams, _session: Any) -> ToolOutput:
        result = visual_check_claims(
            params.image_path,
            params.claims,
            model=params.model or vision_model,
            provider=vision_provider,
        )
        if result["status"] == "skipped":
            content = f"visual_check skipped ({result.get('reason', 'unavailable')})."
            return ToolOutput(content=content, details=result)

        lines = [f"visual_check ({result['status']}, model={result.get('model')}):"]
        has_disagree = False
        for item in result.get("verdicts", []):
            v = item["verdict"]
            if v == "disagree":
                has_disagree = True
            lines.append(f"- [{v}] {item['claim']} ({item['reason']})")
        if has_disagree:
            lines.append(
                "Note: visual disagreement detected; re-verify with geometry tools "
                "(geometry remains authoritative)."
            )
        return ToolOutput(content="\n".join(lines), details=result)

    return [
        AgentTool(
            name="render_view",
            label="Render View",
            description=(
                "Render neutral-colored V1 (perspective/topview) or V2 evidence top-view PNGs "
                "using the pure Pillow software renderer (no OpenGL, no material colors)."
            ),
            params=RenderViewParams,
            execute=_execute_render_view,
            mutates=False,
        ),
        AgentTool(
            name="visual_check",
            label="Visual Check",
            description=(
                "Verify qualitative spatial claims against a rendered PNG in an isolated "
                "one-shot multimodal call (returns agree/disagree/unsure or skipped)."
            ),
            params=VisualCheckParams,
            execute=_execute_visual_check,
            mutates=False,
        ),
    ]
