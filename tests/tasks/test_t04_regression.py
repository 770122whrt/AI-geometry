"""Task 04 regression tests: B2 baseline, Scripted+Replay Agent parity, SVG & provenance."""

from __future__ import annotations

import math
from pathlib import Path

from aigeo.agent import load_trace
from aigeo.eval import generate_summary_markdown, run_b2_t04
from aigeo.tasks.t04 import run_t04_agent

REPO_ROOT = Path(__file__).resolve().parents[2]
ZIP_PATH = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"
DEV_ROLES = REPO_ROOT / "inputs" / "dev_roles.json"
REWRITES_DIR = REPO_ROOT / "eval" / "rewrites"


def test_t04_b2_and_agent_replay_parity(tmp_path: Path) -> None:
    b2_dir = tmp_path / "t04_b2"
    b2 = run_b2_t04(zip_path=ZIP_PATH, roles_path=DEV_ROLES, out_dir=b2_dir)

    assert b2["passed_acceptance"] is True
    assert b2["statuses"] == {
        "furniture_count": "pass",
        "footprint_in_floor": "pass",
        "door_clearance": "fail",
        "wall_penetration": "pass",
    }
    assert math.isclose(b2["door_distance_m"], 0.4700, abs_tol=1e-3)
    assert (b2_dir / "topview.svg").exists()
    assert (b2_dir / "report.md").exists()

    # Scripted Agent run (offline) + full provenance check + error recovery in trace
    ag_dir = tmp_path / "t04_agent"
    ag = run_t04_agent(
        zip_path=ZIP_PATH,
        roles_path=DEV_ROLES,
        out_dir=ag_dir,
        allow_scripted_fallback=True,
    )
    assert ag["passed_acceptance"] is True
    assert ag["statuses"] == b2["statuses"]
    assert math.isclose(ag["door_distance_m"], b2["door_distance_m"], abs_tol=1e-6)
    assert (ag_dir / "topview.svg").exists()

    events = load_trace(ag_dir / "trace.jsonl")
    err_events = [
        e for e in events if e["type"] == "tool_execution_end" and e["payload"].get("is_error")
    ]
    assert len(err_events) >= 1, "Expected at least one recovered tool error in trace"

    # Replay run MUST locally re-execute tools and match details hashes
    rep_dir = tmp_path / "t04_replay"
    rep = run_t04_agent(
        zip_path=ZIP_PATH,
        roles_path=DEV_ROLES,
        out_dir=rep_dir,
        replay_trace=ag_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True
    assert rep["statuses"] == b2["statuses"]

    # Summary table generation works cleanly
    summary_path = generate_summary_markdown(tmp_path)
    text = summary_path.read_text(encoding="utf-8")
    assert "`t04` / `standard`" in text


def test_t04_b2_honestly_fails_non_template_rewrites(tmp_path: Path) -> None:
    for p in sorted(REWRITES_DIR.glob("t04_*.txt")):
        rec = run_b2_t04(
            zip_path=ZIP_PATH,
            roles_path=DEV_ROLES,
            out_dir=tmp_path / f"b2_{p.stem}",
            prompt_text=p.read_text(encoding="utf-8"),
            variant=p.stem,
        )
        assert rec["passed_acceptance"] is False
        assert rec["failure_reason"] == "template_parse_failed"
