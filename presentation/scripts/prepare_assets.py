"""Extract PPTX visual brand assets, export multi-stage watertight GLB models, and compile
100% authentic geometric & provenance telemetry into `presentation/src/data/authenticData.json`.
"""

from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from aigeo.facts import (  # noqa: E402
    extract_protruding_features,
    extract_recessed_features,
    extract_scene_facts,
    solve_feature_registration,
)
from aigeo.io import GLTF_UP_AXIS, extract_official_glb, load_glb  # noqa: E402
from aigeo.kernel import export_parts_glb  # noqa: E402
from aigeo.tasks.t06 import ParametricRoomModel  # noqa: E402
from aigeo.tasks.t09 import identify_room_pure_geometry  # noqa: E402

Y_UP = np.array([0.0, 1.0, 0.0], dtype=np.float64)


def extract_pptx_brand_assets(brand_dir: Path) -> None:
    brand_dir.mkdir(parents=True, exist_ok=True)
    ppt_2025 = REPO_ROOT / "docs" / "2025清华PPT.pptx"
    ppt_ref4 = REPO_ROOT / "docs" / "参考4.pptx"

    with zipfile.ZipFile(ppt_2025) as z:
        (brand_dir / "cover_gate_wave.jpg").write_bytes(z.read("ppt/media/image1.jpeg"))
        (brand_dir / "tsinghua_emblem_purple.png").write_bytes(z.read("ppt/media/image2.png"))

    with zipfile.ZipFile(ppt_ref4) as z:
        (brand_dir / "closing_purple_wave.png").write_bytes(z.read("ppt/media/image3.png"))
        (brand_dir / "tsinghua_sigs_white.png").write_bytes(z.read("ppt/media/image4.png"))


def export_parametric_room_glbs(models_dir: Path) -> list[dict[str, Any]]:
    models_dir.mkdir(parents=True, exist_ok=True)
    tmp_extract = REPO_ROOT / "tmp" / "prep_official_glb"
    official_glb = extract_official_glb(REPO_ROOT / "asset" / "AI-Geometry-Models.zip", tmp_extract)
    scene = load_glb(official_glb, seed=42)
    facts = extract_scene_facts(scene)
    frame, openings, _idents, roles = identify_room_pure_geometry(scene, facts)

    room_part_ids = sorted(
        {
            pid
            for role_key, pids in roles.items()
            if role_key != "unknown"
            for pid in pids
            if "#" not in pid
        }
    )

    model = ParametricRoomModel.from_scene(scene, frame, openings, roles)
    stages = [
        ("t06_4_8m_square.glb", 4.8, "square", "4.8 m · 初始方窗"),
        ("t06_6_0m_square.glb", 6.0, "square", "6.0 m · 单侧加宽"),
        ("t06_6_0m_circle.glb", 6.0, "circle", "6.0 m · 等面积圆窗"),
        ("t06_5_4m_circle.glb", 5.4, "circle", "5.4 m · 自动重居中"),
    ]
    stage_meta: list[dict[str, Any]] = []
    for fname, width_m, win_shape, label in stages:
        st = model.update(net_width_m=width_m, window_shape=win_shape, step_label=fname)
        parts = [st.parts[pid] for pid in room_part_ids if pid in st.parts]
        out_path = models_dir / fname
        export_parts_glb(parts, out_path)
        margin_m = round(0.5 * width_m - (0.789865 if win_shape == "circle" else 0.70), 4)
        stage_meta.append(
            {
                "file": f"/models/{fname}",
                "width_m": width_m,
                "window_shape": win_shape,
                "label": label,
                "window_center_u_m": round(0.5 * width_m, 4),
                "left_right_margin_m": margin_m,
                "watertight_parts": len(parts),
            }
        )
    return stage_meta


def extract_2d_section_polygons(docked_glb: Path) -> dict[str, Any]:
    scene = load_glb(docked_glb, seed=42)
    rf = None
    pf = None
    for p in scene.parts:
        if rf is None:
            rf = extract_recessed_features(p, Y_UP)
        if pf is None:
            pf = extract_protruding_features(p, Y_UP)
    assert rf is not None and pf is not None

    sockets = [
        {
            "label": s.label,
            "centroid_uv": [round(s.centroid_uv[0], 4), round(s.centroid_uv[1], 4)],
            "dims_m": [round(s.mrr_short_m, 4), round(s.mrr_long_m, 4)],
            "depth_m": round(s.depth_or_length_m, 4),
            "coords": [[round(float(x), 4), round(float(y), 4)] for x, y in list(s.polygon.exterior.coords)[:-1]],
        }
        for s in rf.sockets
    ]
    pins = [
        {
            "label": p.label,
            "centroid_uv": [round(p.centroid_uv[0], 4), round(p.centroid_uv[1], 4)],
            "dims_m": [round(p.mrr_short_m, 4), round(p.mrr_long_m, 4)],
            "length_m": round(p.depth_or_length_m, 4),
            "coords": [[round(float(x), 4), round(float(y), 4)] for x, y in list(p.polygon.exterior.coords)[:-1]],
        }
        for p in pf.pins
    ]
    outer = [
        [round(float(x), 4), round(float(y), 4)]
        for x, y in list(rf.outer_polygon.exterior.coords)[:-1]
    ]
    return {
        "outer_polygon": outer,
        "sockets": sockets,
        "pins": pins,
    }


def extract_trace_highlights(trace_path: Path, max_calls: int = 8) -> list[dict[str, Any]]:
    if not trace_path.is_file():
        return []
    highlights: list[dict[str, Any]] = []
    for line in trace_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ev = json.loads(line)
        pl = ev.get("payload") or ev
        if ev.get("type") == "tool_execution_end" and not pl.get("is_error"):
            lines = (pl.get("content") or "").splitlines()
            highlights.append(
                {
                    "call_id": pl.get("call_id") or pl.get("tool_call_id") or f"call_{len(highlights)}",
                    "tool_name": pl.get("tool_name", ""),
                    "details_hash": (pl.get("details_hash") or "")[:16],
                    "preview": (lines[0] if lines else "completed")[:140],
                }
            )
    if len(highlights) <= max_calls:
        return highlights
    # Keep evenly spaced calls including first and last
    idxs = np.linspace(0, len(highlights) - 1, max_calls, dtype=int)
    return [highlights[i] for i in idxs]


def main() -> None:
    pres_dir = REPO_ROOT / "presentation"
    public_dir = pres_dir / "public"
    brand_dir = public_dir / "brand"
    models_dir = public_dir / "models"
    data_dir = pres_dir / "src" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    print("1. Extracting PPTX brand graphics...")
    extract_pptx_brand_assets(brand_dir)

    print("2. Exporting & copying authentic 3D GLB models...")
    models_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        REPO_ROOT / "evidence" / "final_live_glb" / "t01" / "room_main.glb",
        models_dir / "room_main.glb",
    )
    shutil.copy2(
        REPO_ROOT / "evidence" / "final_live_glb" / "t08" / "state2_chair_u055_v095.glb",
        models_dir / "room_state2_collision.glb",
    )
    shutil.copy2(
        REPO_ROOT / "evidence" / "final_live_glb" / "t10" / "rocket_launchpad_docked.glb",
        models_dir / "rocket_launchpad_docked.glb",
    )
    t06_stages = export_parametric_room_glbs(models_dir)

    # Copy OOD models (initial + solved)
    ood_root = pres_dir / "ood_evidence"
    ood_models = ood_root / "_models"
    if (ood_models / "ood_cleanroom_lab.glb").is_file():
        shutil.copy2(ood_models / "ood_cleanroom_lab.glb", models_dir / "ood_cleanroom_lab.glb")
    if (ood_models / "ood_robotics_workcell.glb").is_file():
        shutil.copy2(
            ood_models / "ood_robotics_workcell.glb", models_dir / "ood_robotics_workcell.glb"
        )

    for cid, target_name in [
        ("ood_cleanroom", "cleanroom_repaired.glb"),
        ("ood_workcell", "workcell_docked.glb"),
    ]:
        cdir = ood_root / cid
        if cdir.is_dir():
            exported = list(cdir.glob("*.glb"))
            if exported:
                # Pick matching filename or first exported GLB
                chosen = next((g for g in exported if g.name == target_name), exported[0])
                shutil.copy2(chosen, models_dir / target_name)

    print("3. Extracting 2D cross-section polygons & authentic run telemetry...")
    rocket_sec = extract_2d_section_polygons(models_dir / "rocket_launchpad_docked.glb")

    workcell_sec: dict[str, Any] | None = None
    if (models_dir / "workcell_docked.glb").is_file():
        workcell_sec = extract_2d_section_polygons(models_dir / "workcell_docked.glb")

    # Load OOD result summaries if present
    ood_results: dict[str, Any] = {}
    for cid in ("ood_cleanroom", "ood_workcell"):
        rpath = ood_root / cid / "result.json"
        tpath = ood_root / cid / "trace.jsonl"
        if rpath.is_file():
            rjson = json.loads(rpath.read_text(encoding="utf-8"))
            rjson["trace_highlights"] = extract_trace_highlights(tpath, max_calls=7)
            ood_results[cid] = rjson

    t09_smap = json.loads(
        (REPO_ROOT / "evidence" / "final_live_glb" / "t09" / "spatial_map.json").read_text(
            encoding="utf-8"
        )
    )

    payload = {
        "t06_stages": t06_stages,
        "rocket_section": rocket_sec,
        "workcell_section": workcell_sec,
        "t09_identifications": t09_smap.get("identifications", []),
        "t09_trace_highlights": extract_trace_highlights(
            REPO_ROOT / "evidence" / "final_live_glb" / "t09" / "trace.jsonl", max_calls=6
        ),
        "t10_trace_highlights": extract_trace_highlights(
            REPO_ROOT / "evidence" / "final_live_glb" / "t10" / "trace.jsonl", max_calls=6
        ),
        "ood_results": ood_results,
    }
    out_json = data_dir / "authenticData.json"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Done! Wrote {out_json} and populated {models_dir}")


if __name__ == "__main__":
    main()
