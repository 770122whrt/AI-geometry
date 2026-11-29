"""Unit tests for Pillow software renderer, isolated visual_check, and D6-S2 vision suite."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from aigeo.agent.llm import ScriptedProvider
from aigeo.agent.tools import RoomSession
from aigeo.agent.types import AssistantMessage, Context, ImageContent, TextContent, UserMessage
from aigeo.agent.vision import make_vision_tools, visual_check_claims
from aigeo.eval.vision_injection import build_vision_injection_suite, evaluate_vision_suite
from aigeo.facts import SceneFacts
from aigeo.io import RawScene
from aigeo.spatial_map import (
    BranchStore,
    RoomFrame,
    WallOpening,
    build_room_frame,
    detect_wall_openings,
    load_roles_file,
    resolve_roles,
    translate_part_uv,
)
from aigeo.spatial_map.render import (
    RenderArrow2D,
    assign_neutral_colors,
    render_room_v1_views,
    render_topview_evidence_png,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEV_ROLES_PATH = REPO_ROOT / "inputs" / "dev_roles.json"


def _assert_valid_nonblank_png(path: Path) -> None:
    assert path.exists(), f"Missing PNG: {path}"
    assert path.stat().st_size > 1024, f"PNG suspiciously small: {path}"
    with Image.open(path) as img:
        assert img.format == "PNG"
        assert img.width >= 200 and img.height >= 200
        arr = np.asarray(img.convert("RGB"), dtype=np.uint8)
        # Non-blank check: pixels must have meaningful variance and multiple colors
        assert float(arr.std()) > 5.0, f"PNG appears blank/flat: {path}"


def _build_official_room_context(
    official_scene: RawScene,
    official_facts: SceneFacts,
) -> tuple[RoomFrame, dict[str, list[str]], tuple[WallOpening, ...]]:
    roles = resolve_roles(official_scene, load_roles_file(DEV_ROLES_PATH))
    up = np.asarray(official_facts.up_axis, dtype=np.float64)
    floor = official_scene.get(roles["floor"][0])
    walls = [official_scene.get(pid) for pid in roles["wall"]]
    frame = build_room_frame(floor, walls, up)

    openings: list[WallOpening] = []
    for side, wid in (
        ("left", frame.left_wall_id),
        ("right", frame.right_wall_id),
        ("back", frame.back_wall_id),
        ("front", frame.front_wall_id),
    ):
        if wid is not None:
            openings.extend(detect_wall_openings(official_scene.get(wid), side, frame))
    return frame, roles, tuple(openings)


def test_render_v1_views_and_v2_evidence_png(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """Verify pure Pillow V1 (perspective + topview) and V2 evidence PNG rendering."""
    frame, roles, openings = _build_official_room_context(official_scene, official_facts)

    # Neutral palette must be deterministic and order-invariant
    room_group = next(g for g in official_facts.groups if roles["floor"][0] in g.part_ids)
    room_parts = [official_scene.get(pid) for pid in room_group.part_ids]
    c1 = assign_neutral_colors(room_parts)
    c2 = assign_neutral_colors(list(reversed(room_parts)))
    assert c1 == c2

    v1_paths = render_room_v1_views(room_parts, frame, tmp_path / "v1", prefix="room")
    assert set(v1_paths.keys()) == {"perspective", "topview"}
    assert v1_paths["perspective"].name == "room_perspective.png"
    assert v1_paths["topview"].name == "room_topview.png"
    _assert_valid_nonblank_png(v1_paths["perspective"])
    _assert_valid_nonblank_png(v1_paths["topview"])

    walls = [official_scene.get(pid) for pid in roles["wall"]]
    chairs = [official_scene.get(pid) for pid in roles["chair"]]
    doors = [o for o in openings if o.touches_floor]
    repaired = translate_part_uv(chairs[0], frame, 0.60, 0.0)

    v2_path = render_topview_evidence_png(
        frame,
        walls,
        doors,
        chairs,
        tmp_path / "v2" / "evidence.png",
        door_clearance_m=1.0,
        title="Unit Test V2 Evidence",
        arrows=[RenderArrow2D((0.70, 1.62), (1.30, 1.62), "+0.60m")],
        extra_furniture=[(repaired, "#16a34a", "repaired")],
    )
    assert v2_path == tmp_path / "v2" / "evidence.png"
    _assert_valid_nonblank_png(v2_path)


class _SpyProvider(ScriptedProvider):
    """Captures every Context sent by visual_check_claims to verify strict isolation."""

    def __init__(self, responses: list[AssistantMessage]) -> None:
        super().__init__(responses)
        self.captured_contexts: list[Context] = []

    def complete(self, model: str, ctx: Context) -> AssistantMessage:
        self.captured_contexts.append(ctx)
        return super().complete(model, ctx)


def test_visual_check_claims_skipped_and_scripted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify visual_check_claims skips cleanly without key and parses verdicts with provider."""
    sample_png = tmp_path / "sample.png"
    Image.new("RGB", (64, 64), (200, 205, 210)).save(sample_png, format="PNG")

    # Without DEEPSEEK_API_KEY (and isolated cwd without .env), returns skipped cleanly
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    skipped = visual_check_claims(sample_png, ["+u points right"])
    assert skipped == {
        "status": "skipped",
        "reason": "no_vision_api_key",
        "verdicts": [],
    }

    # With injected provider: verify isolated Context (1 UserMessage with Text + Image, 0 tools)
    payload = {
        "verdicts": [
            {
                "claim": "+u points right",
                "verdict": "agree",
                "reason": "Red +u arrow points rightward along floor edge.",
            },
            {
                "claim": "Chair is outside floor",
                "verdict": "disagree",
                "reason": "Chair footprint lies inside floor rectangle.",
            },
        ]
    }
    spy = _SpyProvider([AssistantMessage(text=json.dumps(payload), model="scripted-vision")])
    res = visual_check_claims(
        sample_png,
        ["+u points right", "Chair is outside floor"],
        model="scripted-vision",
        provider=spy,
    )
    assert res["status"] == "ok"
    assert res["model"] == "scripted-vision"
    assert len(res["verdicts"]) == 2
    assert res["verdicts"][0]["verdict"] == "agree"
    assert res["verdicts"][1]["verdict"] == "disagree"

    assert len(spy.captured_contexts) == 1
    ctx = spy.captured_contexts[0]
    assert ctx.tools == []
    assert len(ctx.messages) == 1
    msg = ctx.messages[0]
    assert isinstance(msg, UserMessage)
    assert any(isinstance(b, TextContent) for b in msg.content)
    assert any(isinstance(b, ImageContent) for b in msg.content)


def test_make_vision_tools_render_and_check(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
) -> None:
    """Verify render_view and visual_check AgentTools are read-only and executable."""
    frame, roles, openings = _build_official_room_context(official_scene, official_facts)
    session = RoomSession(
        scene=official_scene,
        facts=official_facts,
        branches=BranchStore(official_scene),
        roles=roles,
        frame=frame,
        openings=openings,
    )
    scripted = ScriptedProvider(
        [
            AssistantMessage(
                text=json.dumps(
                    {
                        "verdicts": [
                            {
                                "claim": "+u points toward right wall",
                                "verdict": "agree",
                                "reason": "Confirmed on perspective view.",
                            }
                        ]
                    }
                ),
                model="scripted-vision",
            )
        ]
    )
    tools = make_vision_tools(out_dir=tmp_path / "views", vision_provider=scripted)
    by_name = {t.name: t for t in tools}
    assert set(by_name.keys()) == {"render_view", "visual_check"}
    assert all(not t.mutates for t in tools)

    render_tool = by_name["render_view"]
    r_params = render_tool.params.model_validate({"branch_id": "main", "view": "v1_all"})
    r_out = render_tool.execute(r_params, session)
    persp = Path(r_out.details["paths"]["perspective"])
    _assert_valid_nonblank_png(persp)

    check_tool = by_name["visual_check"]
    c_params = check_tool.params.model_validate(
        {"image_path": str(persp), "claims": ["+u points toward right wall"]}
    )
    c_out = check_tool.execute(c_params, session)
    assert c_out.details["status"] == "ok"
    assert c_out.details["verdicts"][0]["verdict"] == "agree"


def test_build_and_evaluate_vision_injection_suite(
    official_scene: RawScene,
    official_facts: SceneFacts,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify D6-S2 generates 12 valid non-blank PNGs (6 error + 6 clean) and evaluates cleanly."""
    frame, roles, openings = _build_official_room_context(official_scene, official_facts)
    suite_dir = tmp_path / "d6_s2"
    cases = build_vision_injection_suite(official_scene, frame, roles, openings, suite_dir)

    assert len(cases) == 12
    categories = {c["category"] for c in cases}
    assert categories == {"u_axis_mirror", "swapped_labels", "reversed_arrow"}
    assert sum(1 for c in cases if c["injected_error"]) == 6
    assert sum(1 for c in cases if not c["injected_error"]) == 6

    for cat in categories:
        cat_cases = [c for c in cases if c["category"] == cat]
        assert len(cat_cases) == 4
        assert sum(1 for c in cat_cases if c["injected_error"]) == 2
        assert sum(1 for c in cat_cases if not c["injected_error"]) == 2

    seen_paths: set[Path] = set()
    for case in cases:
        img_p = Path(case["image_path"])
        assert img_p not in seen_paths
        seen_paths.add(img_p)
        assert case["claims"]
        _assert_valid_nonblank_png(img_p)

    # Evaluate with an oracle ScriptedProvider: 1 false negative + 1 false positive to test math
    responses: list[AssistantMessage] = []
    err_seen = 0
    clean_seen = 0
    for case in cases:
        if case["injected_error"]:
            err_seen += 1
            verdict = "agree" if err_seen == 1 else "disagree"  # 5/6 detected
        else:
            clean_seen += 1
            verdict = "disagree" if clean_seen == 1 else "agree"  # 1/6 false positive
        payload = {
            "verdicts": [
                {"claim": c, "verdict": verdict, "reason": "scripted"} for c in case["claims"]
            ]
        }
        responses.append(AssistantMessage(text=json.dumps(payload), model="scripted-d6"))

    summary = evaluate_vision_suite(cases, provider=ScriptedProvider(responses))
    assert summary["total_cases"] == 12
    assert summary["evaluated_cases"] == 12
    assert summary["skipped_count"] == 0
    assert summary["true_positives"] == 5
    assert summary["false_negatives"] == 1
    assert summary["false_positives"] == 1
    assert summary["true_negatives"] == 5
    assert abs(summary["detection_rate"] - (5.0 / 6.0)) < 1e-9
    assert abs(summary["false_positive_rate"] - (1.0 / 6.0)) < 1e-9

    # Also verify skipped evaluation when no key is available
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    skipped_summary = evaluate_vision_suite(cases, provider=None)
    assert skipped_summary["skipped_count"] == 12
    assert skipped_summary["evaluated_cases"] == 0
    assert skipped_summary["detection_rate"] is None
    assert skipped_summary["false_positive_rate"] is None
