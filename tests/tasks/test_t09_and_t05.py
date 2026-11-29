"""Task 09 (D3) & Task 05 (D4) regression + paired B2 vs Ours evaluation tests."""

from __future__ import annotations

import json
import math
from pathlib import Path

from aigeo.eval import (
    build_narrow_room_scene,
    inject_floating_thin_frame,
    merge_parts_into_one,
    run_b2_t05,
    run_b2_t09,
)
from aigeo.facts import extract_scene_facts
from aigeo.io import RawScene, load_glb, part_signature
from aigeo.kernel import LEN_TOL
from aigeo.tasks.t05 import STANDARD_POSITIONS, run_t05_agent
from aigeo.tasks.t09 import identify_room_pure_geometry, run_t09

REPO_ROOT = Path(__file__).resolve().parents[2]
ZIP_PATH = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"
FIXTURE_LABELS = REPO_ROOT / "tests" / "fixtures" / "c_labels.json"


def test_t09_standard_matches_fixtures_3_seeds_and_replay(
    official_glb_path: Path,
    tmp_path: Path,
) -> None:
    """D3-S3 & D3-S4: 14 Room C parts match ground-truth across 3 seeds + V1 + replay."""
    fixture = json.loads(FIXTURE_LABELS.read_text(encoding="utf-8"))["parts_by_signature"]

    results_by_seed: list[dict[str, tuple[str, str | None]]] = []
    first_dir = tmp_path / "t09_seed42"
    for seed in (42, 101, 2026):
        scene = load_glb(official_glb_path, seed=seed)
        out_dir = first_dir if seed == 42 else (tmp_path / f"t09_seed{seed}")
        rec = run_t09(scene=scene, out_dir=out_dir, variant="standard", seed=seed, no_vision=True)
        assert rec["passed_acceptance"] is True
        assert (out_dir / "spatial_map.json").exists()
        assert (out_dir / "room_params.json").exists()
        assert (out_dir / "views" / "v1_perspective.png").exists()
        assert (out_dir / "views" / "v1_topview.png").exists()

        # Verify room_params ±1 mm (4.8 / 4.0 / 3.0 / 0.2 / door 1.0x2.1 / window 1.4x1.4)
        rp = json.loads((out_dir / "room_params.json").read_text(encoding="utf-8"))
        assert abs(rp["net_width_m"] - 4.800) <= LEN_TOL
        assert abs(rp["net_depth_m"] - 4.000) <= LEN_TOL
        assert abs(rp["wall_height_m"] - 3.000) <= LEN_TOL
        assert abs(rp["wall_thickness_m"] - 0.200) <= LEN_TOL
        assert abs(rp["door_openings"][0]["width_m"] - 1.000) <= LEN_TOL
        assert abs(rp["door_openings"][0]["height_m"] - 2.100) <= LEN_TOL
        assert abs(rp["window_openings"][0]["width_m"] - 1.400) <= LEN_TOL
        assert abs(rp["window_openings"][0]["height_m"] - 1.400) <= LEN_TOL

        # Map identifications by geometric signature (seed-independent)
        sig_to_pred: dict[str, tuple[str, str | None]] = {}
        for item in rec["identifications"]:
            sig = part_signature(scene.get(item["source_part_id"]))
            sig_to_pred[sig] = (item["role"], item["host_wall_side"])
        results_by_seed.append(sig_to_pred)

        # Compare every part against D3-S0 ground-truth fixture (offline test only!)
        assert set(sig_to_pred.keys()) == set(fixture.keys())
        for sig, expected in fixture.items():
            pred_role, pred_host = sig_to_pred[sig]
            assert pred_role == expected["role"], (
                f"Role mismatch for {sig}: {pred_role} != {expected['role']}"
            )
            if expected["host_wall"] is not None:
                exp_side = expected["host_wall"].removesuffix("_wall")
                assert pred_host == exp_side

    # 3/3 seed consistency
    assert results_by_seed[0] == results_by_seed[1] == results_by_seed[2]

    # Replay check on seed 42
    scene42 = load_glb(official_glb_path, seed=42)
    rep = run_t09(
        scene=scene42,
        out_dir=tmp_path / "t09_replay",
        variant="standard",
        seed=42,
        replay_trace=first_dir / "trace.jsonl",
        no_vision=True,
    )
    assert rep["passed_acceptance"] is True


def test_t09_variants_merged_and_floating_unknown_vs_b2(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """D3-S4 & D3-S5: Agent passes merged_mesh & floating_unknown; B2 fails both."""
    facts = extract_scene_facts(official_scene)
    frame, _ops, _ids, roles = identify_room_pure_geometry(official_scene, facts)

    # Variant 1: merge window frame + picture frame into a single mesh
    merged_scene = merge_parts_into_one(
        official_scene,
        [roles["window_frame"][0], roles["picture_frame"][0]],
        merged_id="p_merged",
    )
    ag_merged = run_t09(
        scene=merged_scene,
        out_dir=tmp_path / "t09_merged_ag",
        variant="merged_mesh",
        no_vision=True,
    )
    b2_merged = run_b2_t09(
        scene=merged_scene, out_dir=tmp_path / "t09_merged_b2", variant="merged_mesh"
    )
    assert ag_merged["passed_acceptance"] is True
    assert b2_merged["passed_acceptance"] is False

    # Variant 2: inject floating thin frame with no host wall -> must be 'unknown'
    float_scene = inject_floating_thin_frame(official_scene, frame, part_id="p_float")
    ag_float = run_t09(
        scene=float_scene,
        out_dir=tmp_path / "t09_float_ag",
        variant="floating_unknown",
        no_vision=True,
    )
    b2_float = run_b2_t09(
        scene=float_scene, out_dir=tmp_path / "t09_float_b2", variant="floating_unknown"
    )
    assert ag_float["passed_acceptance"] is True
    assert ag_float["unknown_count"] == 1
    unk = [i for i in ag_float["identifications"] if i["role"] == "unknown"][0]
    assert "宿主墙" in (unk["missing_info"] or "")
    assert b2_float["passed_acceptance"] is False


def test_t05_standard_1_30_and_narrow_room_vs_b2(
    official_scene: RawScene,
    tmp_path: Path,
) -> None:
    """D4-S3 & D4-S4: standard (pos2 optimal), 1.30 m, narrow room (B2 fails, Agent passes)."""
    # 1. Standard 1.00 m threshold + replay
    std_dir = tmp_path / "t05_std_ag"
    std_ag = run_t05_agent(
        scene=official_scene,
        out_dir=std_dir,
        positions=STANDARD_POSITIONS,
        min_door_clearance_m=1.0,
        variant="standard",
        no_vision=True,
    )
    assert std_ag["passed_acceptance"] is True
    assert std_ag["best_initial_position"] == "pos2"
    assert abs(std_ag["branch_checks"]["pos1"]["door_distance_m"] - 0.4700) <= LEN_TOL
    assert abs(std_ag["branch_checks"]["pos2"]["door_distance_m"] - 1.3700) <= LEN_TOL
    assert abs(std_ag["branch_checks"]["pos3"]["door_distance_m"] - 1.1962) <= LEN_TOL
    assert std_ag["branch_checks"]["pos1_fix"]["all_pass"] is True
    assert (std_dir / "topview.svg").exists()
    assert (std_dir / "views" / "topview_standard.png").exists()

    rep = run_t05_agent(
        scene=official_scene,
        out_dir=tmp_path / "t05_std_rep",
        positions=STANDARD_POSITIONS,
        min_door_clearance_m=1.0,
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
        no_vision=True,
    )
    assert rep["passed_acceptance"] is True

    # 2. Threshold 1.30 m: pos1 and pos3 both fail initially and pass on new fix branches
    t130_ag = run_t05_agent(
        scene=official_scene,
        out_dir=tmp_path / "t05_130_ag",
        positions=STANDARD_POSITIONS,
        min_door_clearance_m=1.30,
        variant="threshold_1_30",
        no_vision=True,
    )
    assert t130_ag["passed_acceptance"] is True
    assert t130_ag["branch_checks"]["pos1"]["all_pass"] is False
    assert t130_ag["branch_checks"]["pos2"]["all_pass"] is True
    assert t130_ag["branch_checks"]["pos3"]["all_pass"] is False
    assert t130_ag["branch_checks"]["pos1_fix"]["all_pass"] is True
    assert t130_ag["branch_checks"]["pos3_fix"]["all_pass"] is True

    # 3. Narrow room (1.20 m): B2 fails (right-shift exits room), Agent succeeds (inward +v)
    facts = extract_scene_facts(official_scene)
    frame, _ops, _ids, roles = identify_room_pure_geometry(official_scene, facts)
    chair = official_scene.get(roles["chair"][0])
    narrow_scene, narrow_roles = build_narrow_room_scene(chair, frame, net_width_m=1.20)
    pos_only1 = (("pos1", 0.70, 1.62),)

    b2_narrow = run_b2_t05(
        scene=narrow_scene,
        roles_override=narrow_roles,
        out_dir=tmp_path / "t05_narrow_b2",
        positions=pos_only1,
        min_door_clearance_m=1.0,
        variant="narrow_room",
    )
    ag_narrow = run_t05_agent(
        scene=narrow_scene,
        roles_override=narrow_roles,
        out_dir=tmp_path / "t05_narrow_ag",
        positions=pos_only1,
        min_door_clearance_m=1.0,
        variant="narrow_room",
        no_vision=True,
    )
    assert b2_narrow["passed_acceptance"] is False
    assert b2_narrow["repair_attempts"] == 1
    assert ag_narrow["passed_acceptance"] is True
    assert ag_narrow["repair_attempts"] == 1
    assert ag_narrow["branch_checks"]["pos1_fix"]["all_pass"] is True
    assert math.isclose(
        ag_narrow["branch_checks"]["pos1_fix"]["door_distance_m"], 1.033, abs_tol=0.08
    )
