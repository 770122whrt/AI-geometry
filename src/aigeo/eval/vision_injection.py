"""D6-S2 vision error-injection dataset generator and evaluation harness."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from aigeo.agent.llm import LLMProvider
from aigeo.agent.vision import visual_check_claims
from aigeo.io import RawPart, RawScene
from aigeo.kernel import footprint_center_uv, project_mesh_footprint
from aigeo.spatial_map.frame import RoomFrame, translate_part_uv
from aigeo.spatial_map.openings import WallOpening
from aigeo.spatial_map.render import (
    RenderArrow2D,
    render_room_v1_views,
    render_topview_evidence_png,
)


def _select_room_parts(scene: RawScene, frame: RoomFrame) -> list[RawPart]:
    """Select scene parts whose centroids fall inside or adjacent to the room volume."""
    selected: list[RawPart] = []
    margin = 1.0
    for part in scene.parts:
        local = frame.world_to_local(part.vertices.mean(axis=0, keepdims=True))[0]
        u, v, h = float(local[0]), float(local[1]), float(local[2])
        if (
            -margin <= u <= frame.net_width_m + margin
            and -margin <= v <= frame.net_depth_m + margin
            and -0.5 <= h <= frame.wall_height_m + margin
        ):
            selected.append(part)
    return selected if selected else list(scene.parts)


def _infer_window_and_picture_ids(
    room_parts: Sequence[RawPart],
    frame: RoomFrame,
    roles: dict[str, list[str]],
) -> tuple[str, str]:
    """Resolve anonymous part_ids for window frame and picture frame (roles or geometry)."""
    win_id: str | None = None
    pic_id: str | None = None

    for key in ("window_frame", "window", "window_glass"):
        if roles.get(key):
            win_id = roles[key][0]
            break
    for key in ("picture_frame", "picture", "painting"):
        if roles.get(key):
            pic_id = roles[key][0]
            break

    excluded = set()
    for key in ("floor", "wall", "chair"):
        excluded.update(roles.get(key, []))
    for wid in (frame.left_wall_id, frame.right_wall_id, frame.back_wall_id, frame.front_wall_id):
        if wid is not None:
            excluded.add(wid)

    candidates = [p for p in room_parts if p.part_id not in excluded]

    if win_id is None and candidates:
        # Pick largest non-wall part mounted near back wall (v ~= net_depth_m) above floor
        back_scored: list[tuple[float, float, str]] = []
        for p in candidates:
            loc = frame.world_to_local(p.vertices)
            cen = loc.mean(axis=0)
            dv = abs(float(cen[1]) - frame.net_depth_m)
            if dv <= 0.35 and float(cen[2]) > 0.4:
                span = float(np.linalg.norm(loc.max(axis=0) - loc.min(axis=0)))
                back_scored.append((dv, -span, p.part_id))
        if back_scored:
            back_scored.sort()
            win_id = back_scored[0][2]

    if pic_id is None and candidates:
        # Pick largest non-wall part mounted near right wall (u ~= net_width_m) above floor
        right_scored: list[tuple[float, float, str]] = []
        for p in candidates:
            if p.part_id == win_id:
                continue
            loc = frame.world_to_local(p.vertices)
            cen = loc.mean(axis=0)
            du = abs(float(cen[0]) - frame.net_width_m)
            if du <= 0.35 and float(cen[2]) > 0.4:
                span = float(np.linalg.norm(loc.max(axis=0) - loc.min(axis=0)))
                right_scored.append((du, -span, p.part_id))
        if right_scored:
            right_scored.sort()
            pic_id = right_scored[0][2]

    if win_id is None:
        win_id = frame.back_wall_id or room_parts[0].part_id
    if pic_id is None:
        fallback = frame.right_wall_id or room_parts[-1].part_id
        pic_id = fallback if fallback != win_id else room_parts[0].part_id
    return win_id, pic_id


def build_vision_injection_suite(
    scene: RawScene,
    frame: RoomFrame,
    roles: dict[str, list[str]],
    openings: Sequence[WallOpening],
    out_dir: Path | str,
) -> list[dict[str, Any]]:
    """Generate the D6-S2 vision error-injection benchmark (12 cases: 6 error + 6 clean).

    Categories (2 error + 2 matched clean controls each):
      1. u_axis_mirror: flips frame.u_axis to -frame.u_axis on V1 views vs "+u points right".
      2. swapped_labels: swaps window_frame and picture_frame host-wall claims on V1 views.
      3. reversed_arrow: draws repair arrow pointing left (-u) vs "+u rightward" claim on V2 PNG.
    """
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    room_parts = _select_room_parts(scene, frame)
    win_id, pic_id = _infer_window_and_picture_ids(room_parts, frame, roles)
    mirrored_frame = replace(frame, u_axis=-frame.u_axis)

    cases: list[dict[str, Any]] = []

    # Render clean and mirrored V1 pairs once, then materialize distinct PNG per case_id
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        clean_v1 = render_room_v1_views(room_parts, frame, tmp_dir, prefix="clean")
        mirror_v1 = render_room_v1_views(room_parts, mirrored_frame, tmp_dir, prefix="mirror")

        def _copy_case_png(src: Path, case_id: str) -> Path:
            dst = out_root / f"{case_id}.png"
            shutil.copy2(src, dst)
            return dst

        # --- Category 1: u_axis_mirror (2 error + 2 clean) ---
        c1_persp_claims = [
            "The +u axis arrow points right from the left door wall toward the right wall.",
        ]
        c1_top_claims = [
            "In the top-down view, +u points toward the right wall and +v points toward back wall.",
        ]

        for case_id, src, injected, claims in (
            ("u_axis_mirror_err_01", mirror_v1["perspective"], True, c1_persp_claims),
            ("u_axis_mirror_err_02", mirror_v1["topview"], True, c1_top_claims),
            ("u_axis_mirror_clean_01", clean_v1["perspective"], False, c1_persp_claims),
            ("u_axis_mirror_clean_02", clean_v1["topview"], False, c1_top_claims),
        ):
            img_p = _copy_case_png(src, case_id)
            cases.append(
                {
                    "case_id": case_id,
                    "category": "u_axis_mirror",
                    "injected_error": injected,
                    "image_path": str(img_p),
                    "claims": list(claims),
                }
            )

        # --- Category 2: swapped_labels (2 error + 2 clean) ---
        c2_err_persp = [
            f"Part {win_id} (window frame) is mounted on the right wall.",
            f"Part {pic_id} (picture frame) is mounted in the back wall opening.",
        ]
        c2_clean_persp = [
            f"Part {win_id} (window frame) is mounted in the back wall opening.",
            f"Part {pic_id} (picture frame) is mounted on the right wall.",
        ]
        c2_err_top = [
            f"In top view, part {win_id} lies along the right wall and {pic_id} on the back wall.",
        ]
        c2_clean_top = [
            f"In top view, part {win_id} lies along the back wall and {pic_id} on the right wall.",
        ]

        for case_id, src, injected, claims in (
            ("swapped_labels_err_01", clean_v1["perspective"], True, c2_err_persp),
            ("swapped_labels_err_02", clean_v1["topview"], True, c2_err_top),
            ("swapped_labels_clean_01", clean_v1["perspective"], False, c2_clean_persp),
            ("swapped_labels_clean_02", clean_v1["topview"], False, c2_clean_top),
        ):
            img_p = _copy_case_png(src, case_id)
            cases.append(
                {
                    "case_id": case_id,
                    "category": "swapped_labels",
                    "injected_error": injected,
                    "image_path": str(img_p),
                    "claims": list(claims),
                }
            )

    # --- Category 3: reversed_arrow on V2 evidence PNG (2 error + 2 clean) ---
    walls = [scene.get(pid) for pid in roles.get("wall", []) if pid]
    chairs = [scene.get(pid) for pid in roles.get("chair", []) if pid]
    doors = [o for o in openings if o.touches_floor]

    if chairs:
        chair0 = chairs[0]
        fp0 = project_mesh_footprint(
            chair0.vertices, chair0.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        u0, v0 = footprint_center_uv(fp0)
    else:
        chair0 = None
        u0, v0 = 0.70, 1.62

    arrow_specs = (
        (
            "reversed_arrow_err_01",
            True,
            0.60,
            RenderArrow2D((u0, v0), (max(0.05, u0 - 0.60), v0), "0.60 m"),
            ["The displacement direction arrow points right (+u, away from the left door wall)."],
            "V2 Repair Arrow (0.60 m)",
        ),
        (
            "reversed_arrow_err_02",
            True,
            0.90,
            RenderArrow2D((u0 + 0.90, v0), (u0, v0), "0.90 m"),
            [
                "The repair displacement arrow points right (+u) from chair toward room interior.",
            ],
            "V2 Repair Arrow (0.90 m)",
        ),
        (
            "reversed_arrow_clean_01",
            False,
            0.60,
            RenderArrow2D((u0, v0), (u0 + 0.60, v0), "0.60 m"),
            ["The displacement direction arrow points right (+u, away from the left door wall)."],
            "V2 Repair Arrow (0.60 m)",
        ),
        (
            "reversed_arrow_clean_02",
            False,
            0.90,
            RenderArrow2D((u0, v0), (u0 + 0.90, v0), "0.90 m"),
            [
                "The repair displacement arrow points right (+u) from chair toward room interior.",
            ],
            "V2 Repair Arrow (0.90 m)",
        ),
    )

    for case_id, injected, shift_m, arrow, claims, title in arrow_specs:
        extra: list[tuple[RawPart, str, str]] = []
        if chair0 is not None:
            repaired = translate_part_uv(chair0, frame, shift_m, 0.0)
            extra.append((repaired, "#16a34a", "repaired"))

        img_p = render_topview_evidence_png(
            frame,
            walls,
            doors,
            chairs,
            out_root / f"{case_id}.png",
            door_clearance_m=1.0,
            title=title,
            arrows=[arrow],
            extra_furniture=extra,
        )
        cases.append(
            {
                "case_id": case_id,
                "category": "reversed_arrow",
                "injected_error": injected,
                "image_path": str(img_p),
                "claims": list(claims),
            }
        )

    return cases


def evaluate_vision_suite(
    cases: Sequence[dict[str, Any]],
    *,
    provider: LLMProvider | None = None,
    model: str = "deepseek-chat",
) -> dict[str, Any]:
    """Run visual_check_claims over all D6-S2 cases and compute detection & false-positive rates."""
    tp = 0
    fn = 0
    fp = 0
    tn = 0
    skipped = 0
    cat_counts: dict[str, dict[str, int]] = {}
    per_case: list[dict[str, Any]] = []

    for case in cases:
        cat = str(case["category"])
        injected = bool(case["injected_error"])
        bucket = cat_counts.setdefault(cat, {"tp": 0, "fn": 0, "fp": 0, "tn": 0, "skipped": 0})

        res = visual_check_claims(
            case["image_path"],
            case["claims"],
            model=model,
            provider=provider,
        )
        status = str(res.get("status", "skipped"))
        verdicts = list(res.get("verdicts", []))

        if status == "skipped":
            skipped += 1
            bucket["skipped"] += 1
            detected: bool | None = None
        else:
            detected = any(v.get("verdict") == "disagree" for v in verdicts)
            if injected:
                if detected:
                    tp += 1
                    bucket["tp"] += 1
                else:
                    fn += 1
                    bucket["fn"] += 1
            else:
                if detected:
                    fp += 1
                    bucket["fp"] += 1
                else:
                    tn += 1
                    bucket["tn"] += 1

        per_case.append(
            {
                "case_id": case["case_id"],
                "category": cat,
                "injected_error": injected,
                "status": status,
                "reason": res.get("reason", ""),
                "detected_disagreement": detected,
                "verdicts": verdicts,
            }
        )

    by_category: dict[str, dict[str, Any]] = {}
    for cat, c in cat_counts.items():
        err_eval = c["tp"] + c["fn"]
        clean_eval = c["fp"] + c["tn"]
        by_category[cat] = {
            **c,
            "detection_rate": (c["tp"] / err_eval) if err_eval > 0 else None,
            "false_positive_rate": (c["fp"] / clean_eval) if clean_eval > 0 else None,
        }

    err_total = tp + fn
    clean_total = fp + tn
    return {
        "total_cases": len(cases),
        "evaluated_cases": len(cases) - skipped,
        "skipped_count": skipped,
        "true_positives": tp,
        "false_negatives": fn,
        "false_positives": fp,
        "true_negatives": tn,
        "detection_rate": (tp / err_total) if err_total > 0 else None,
        "false_positive_rate": (fp / clean_total) if clean_total > 0 else None,
        "by_category": by_category,
        "results": per_case,
    }
