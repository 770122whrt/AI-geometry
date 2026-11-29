"""B2 deterministic rule baseline (uses the exact same kernel & spatial_map as Agent)."""

from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path
from typing import Any

import numpy as np

from aigeo.facts import (
    analyze_wall_attachment,
    extract_scene_facts,
)
from aigeo.io import RawPart, RawScene, extract_official_glb, load_glb
from aigeo.kernel import LEN_TOL, footprint_center_uv, mesh_surface_distance, project_mesh_footprint
from aigeo.spatial_map import (
    BranchStore,
    WallOpening,
    build_room_frame,
    check_all_room_rules,
    detect_wall_openings,
    export_room_params,
    place_part_at_uv,
    translate_part_uv,
)
from aigeo.tasks.svg import render_topview_svg
from aigeo.tasks.t04 import prepare_room_session
from aigeo.tasks.t05 import STANDARD_POSITIONS
from aigeo.tasks.t09 import _obb_extents_of, _select_room_group, identify_room_pure_geometry

# B2 only matches the fixed official template phrasing (meters); rewrites fail to parse
_B2_DOOR_TEMPLATE_RE = re.compile(r"至少为\s*(\d+(?:\.\d+)?)\s*m\b")


def parse_b2_t04_threshold(prompt_text: str | None) -> tuple[float | None, str]:
    """Fixed-template parameter extractor for B2 baseline on Task 04."""
    if prompt_text is None:
        return 1.0, "default_template"
    match = _B2_DOOR_TEMPLATE_RE.search(prompt_text)
    if match is None:
        return None, "template_parse_failed"
    return float(match.group(1)), "template_matched"


def run_b2_t04(
    *,
    zip_path: Path,
    roles_path: Path | None = None,
    out_dir: Path,
    prompt_text: str | None = None,
    variant: str = "standard",
    seed: int = 42,
) -> dict[str, Any]:
    """Execute Task 04 B2 baseline in fixed rule order and write standard artifacts."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    session = prepare_room_session(
        zip_path=zip_path,
        roles_path=roles_path,
        models_dir=out_dir.parent / "models",
        seed=seed,
    )
    assert session.frame is not None

    (out_dir / "facts.json").write_text(session.facts.to_json(), encoding="utf-8")
    (out_dir / "spatial_map.json").write_text(
        json.dumps(
            {
                "frame": session.frame.to_dict(),
                "openings": [o.to_dict() for o in session.openings],
                "roles": session.roles,
                "roles_source": "explicit_--roles",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    threshold_m, parse_note = parse_b2_t04_threshold(prompt_text)
    if threshold_m is None:
        elapsed_s = time.perf_counter() - t0
        report = (
            "# Task 04 房间家具摆放规则检查报告（B2 规则基线）\n\n"
            f"- 模板解析失败（`{parse_note}`）：B2 仅识别标准模板 "
            "`至少为 <x> m`，无法解析改写题面。\n"
        )
        (out_dir / "report.md").write_text(report, encoding="utf-8")
        record = {
            "task": "t04",
            "variant": variant,
            "mode": "b2",
            "model": "b2-deterministic",
            "run_id": out_dir.name,
            "turns": 0,
            "elapsed_s": round(elapsed_s, 3),
            "statuses": {},
            "door_distance_m": None,
            "threshold_m": None,
            "reference": "prompt rewrite rule mapping",
            "passed_acceptance": False,
            "failure_reason": parse_note,
        }
        (out_dir / "result.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return record

    furniture = session.role_parts("main", "chair")
    floor = session.role_parts("main", "floor")[0]
    walls = session.role_parts("main", "wall")
    doors = [o for o in session.openings if o.touches_floor]

    results = check_all_room_rules(
        furniture=furniture,
        floor=floor,
        walls=walls,
        door_openings=doors,
        frame=session.frame,
        min_furniture=1,
        min_door_clearance_m=threshold_m,
    )

    lines = [
        "# Task 04 房间家具摆放规则检查报告（B2 规则基线）",
        "",
        f"- 房间净尺寸：`{session.frame.net_width_m:.3f} m × {session.frame.net_depth_m:.3f} m`",
        f"- 距门阈值：`{threshold_m:.3f} m`（解析模式：`{parse_note}`）",
        "",
        "| 检查项 | 结论 | 测量值 | 阈值 | 单位 | 说明 |",
        "|---|---|---:|---:|---|---|",
    ]
    for r in results:
        val_s = f"{r.value:.4f}" if isinstance(r.value, float) else str(r.value)
        thr_s = f"{r.threshold:.4f}" if isinstance(r.threshold, float) else str(r.threshold)
        lines.append(f"| `{r.rule}` | {r.status} | {val_s} | {thr_s} | {r.unit} | {r.why} |")
    (out_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    svg = render_topview_svg(
        frame=session.frame,
        walls=walls,
        door_openings=doors,
        furniture=furniture,
        door_clearance_m=threshold_m,
        title=f"Task 04 Top-View ({variant}, B2)",
    )
    (out_dir / "topview.svg").write_text(svg, encoding="utf-8")

    elapsed_s = time.perf_counter() - t0
    statuses = {r.rule: r.status for r in results}
    door_val = next((r.value for r in results if r.rule == "door_clearance"), None)
    record = {
        "task": "t04",
        "variant": variant,
        "mode": "b2",
        "model": "b2-deterministic",
        "run_id": out_dir.name,
        "turns": 0,
        "elapsed_s": round(elapsed_s, 3),
        "statuses": statuses,
        "door_distance_m": round(float(door_val), 6) if isinstance(door_val, float) else None,
        "threshold_m": threshold_m,
        "reference": "count=pass, footprint=pass, door=fail(0.4700m), wall=pass",
        "passed_acceptance": (
            statuses.get("furniture_count") == "pass"
            and statuses.get("footprint_in_floor") == "pass"
            and statuses.get("door_clearance") == "fail"
            and statuses.get("wall_penetration") == "pass"
            and isinstance(door_val, float)
            and abs(door_val - 0.4700) <= 1e-3
        ),
        "failure_reason": "",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record


def run_b2_t09(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    variant: str = "standard",
    seed: int = 42,
) -> dict[str, Any]:
    """B2 deterministic single-part rule identifier for Task 09 (no region splitting)."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)

    facts = extract_scene_facts(scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    room_gid = _select_room_group(facts)
    room_pfs = list(facts.parts_in_group(room_gid))
    room_parts = {pf.part_id: scene.get(pf.part_id) for pf in room_pfs}

    # Floor and walls by simple slab rules
    floor_pf = max(
        (
            pf
            for pf in room_pfs
            if pf.is_thin_slab
            and pf.dominant_normals
            and abs(float(np.dot(pf.dominant_normals[0].normal, up))) >= 0.98
        ),
        key=lambda pf: pf.dominant_normals[0].area_m2,
    )
    floor_part = room_parts[floor_pf.part_id]
    floor_top_h = float((floor_part.vertices @ up).max())

    wall_ids = [
        pf.part_id
        for pf in room_pfs
        if pf.part_id != floor_pf.part_id
        and pf.is_thin_slab
        and pf.dominant_normals
        and abs(float(np.dot(pf.dominant_normals[0].normal, up))) <= 0.15
        and pf.obb_extents_m[0] >= 2.5
        and pf.elev_span_m >= 2.2
    ]
    wall_parts = [room_parts[wid] for wid in wall_ids]
    frame = build_room_frame(floor_part, wall_parts, up)
    wall_side_by_id = {
        wid: side
        for side, wid in (
            ("left", frame.left_wall_id),
            ("right", frame.right_wall_id),
            ("back", frame.back_wall_id),
            ("front", frame.front_wall_id),
        )
        if wid is not None
    }
    openings: list[WallOpening] = []
    for wid, side in wall_side_by_id.items():
        openings.extend(detect_wall_openings(room_parts[wid], side, frame))

    # B2 assigns exactly ONE label per RawPart (cannot decompose merged multi-component meshes
    # and uses rigid shape fallback for elevated thin frames without requiring host wall)
    labels: list[dict[str, Any]] = [
        {"target_id": floor_part.part_id, "role": "floor", "host_wall_side": None}
    ]
    for wid in wall_ids:
        labels.append(
            {"target_id": wid, "role": f"{wall_side_by_id.get(wid)}_wall", "host_wall_side": None}
        )

    structural = {floor_part.part_id, *wall_ids}
    door_leaves: list[RawPart] = []
    deferred: list[RawPart] = []

    for pf in room_pfs:
        if pf.part_id in structural:
            continue
        part = room_parts[pf.part_id]
        ext = _obb_extents_of(part)
        h_min = float((part.vertices @ up).min()) - floor_top_h
        att = analyze_wall_attachment(part, wall_parts, up, attach_tol_m=0.08)

        if att.host_slab_id and att.behind_through_opening and att.opening_touches_bottom:
            role = (
                "door_leaf"
                if (ext[0] >= 1.7 and ext[1] >= 0.6 and not att.embedded_in_slab)
                else "door_frame"
            )
            if role == "door_leaf":
                door_leaves.append(part)
            labels.append(
                {
                    "target_id": part.part_id,
                    "role": role,
                    "host_wall_side": wall_side_by_id.get(att.host_slab_id),
                }
            )
        elif att.host_slab_id and att.behind_through_opening:
            role = "window_glass" if ext[2] <= 0.04 else "window_frame"
            labels.append(
                {
                    "target_id": part.part_id,
                    "role": role,
                    "host_wall_side": wall_side_by_id.get(att.host_slab_id),
                }
            )
        elif att.host_slab_id and h_min > 0.25:
            role = "picture_canvas" if ext[2] <= 0.035 else "picture_frame"
            labels.append(
                {
                    "target_id": part.part_id,
                    "role": role,
                    "host_wall_side": wall_side_by_id.get(att.host_slab_id),
                }
            )
        elif ext[0] >= 1.7 and ext[1] >= 0.6 and ext[2] <= 0.10 and h_min <= 0.05:
            door_leaves.append(part)
            labels.append(
                {"target_id": part.part_id, "role": "door_leaf", "host_wall_side": "left"}
            )
        else:
            deferred.append(part)

    for part in deferred:
        ext = _obb_extents_of(part)
        h_min = float((part.vertices @ up).min()) - floor_top_h
        if ext[0] <= 0.25 and any(
            mesh_surface_distance(part.vertices, part.faces, dl.vertices, dl.faces) <= 0.03
            for dl in door_leaves
        ):
            labels.append(
                {"target_id": part.part_id, "role": "door_handle", "host_wall_side": "left"}
            )
        elif abs(h_min) <= 0.02 and 0.35 <= ext[0] <= 1.5 and ext[2] >= 0.25:
            labels.append({"target_id": part.part_id, "role": "chair", "host_wall_side": None})
        elif ext[2] <= 0.10 and h_min > 0.30:
            # Rigid B2 fallback guesses picture_frame by shape alone without host-wall evidence
            labels.append(
                {"target_id": part.part_id, "role": "picture_frame", "host_wall_side": None}
            )
        else:
            labels.append({"target_id": part.part_id, "role": "unknown", "host_wall_side": None})

    roles_map: dict[str, list[str]] = {"floor": [floor_part.part_id], "wall": list(wall_ids)}
    for item in labels:
        if item["role"] not in ("floor", "left_wall", "right_wall", "back_wall", "front_wall"):
            roles_map.setdefault(item["role"], []).append(item["target_id"])

    room_params = export_room_params(scene, frame, openings, roles_map)
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")
    (out_dir / "room_params.json").write_text(
        json.dumps(room_params, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "spatial_map.json").write_text(
        json.dumps({"frame": frame.to_dict(), "labels": labels, "roles": roles_map}, indent=2),
        encoding="utf-8",
    )

    # Acceptance check per variant
    if variant == "merged_mesh":
        # Requires labeling BOTH window_frame and picture_frame sub-regions
        passed = bool(roles_map.get("window_frame")) and bool(roles_map.get("picture_frame"))
        fail_reason = "" if passed else "b2_no_region_splitting_for_merged_mesh"
    elif variant == "floating_unknown":
        # Requires labeling the floating thin frame as 'unknown'
        passed = len(roles_map.get("unknown", [])) >= 1
        fail_reason = "" if passed else "b2_misclassified_floating_frame_without_host_wall"
    else:
        passed = (
            len(labels) == 14
            and abs(room_params["net_width_m"] - 4.8) <= LEN_TOL
            and bool(roles_map.get("door_leaf"))
            and bool(roles_map.get("window_frame"))
            and bool(roles_map.get("picture_frame"))
            and bool(roles_map.get("chair"))
        )
        fail_reason = "" if passed else "b2_standard_identification_mismatch"

    record = {
        "task": "t09",
        "variant": variant,
        "mode": "b2",
        "model": "b2-deterministic",
        "run_id": out_dir.name,
        "turns": 0,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "identified_count": len(labels),
        "unknown_count": len(roles_map.get("unknown", [])),
        "roles": roles_map,
        "reference": f"t09 ({variant})",
        "passed_acceptance": passed,
        "failure_reason": fail_reason,
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return record


def run_b2_t05(
    *,
    scene: RawScene | None = None,
    roles_override: dict[str, list[str]] | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    positions: tuple[tuple[str, float, float], ...] = STANDARD_POSITIONS,
    min_door_clearance_m: float = 1.0,
    variant: str = "standard",
    seed: int = 42,
) -> dict[str, Any]:
    """B2 Task 05 rule baseline: fixed +u (right) repair shift without feasible-margin planning."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)

    facts = extract_scene_facts(scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)

    if roles_override is not None:
        floor_id = roles_override["floor"][0]
        wall_ids = tuple(roles_override["wall"])
        chair_id = roles_override["chair"][0]
        frame = build_room_frame(scene.get(floor_id), [scene.get(w) for w in wall_ids], up)
        ops: list[WallOpening] = []
        for side, wid in (
            ("left", frame.left_wall_id),
            ("right", frame.right_wall_id),
            ("back", frame.back_wall_id),
            ("front", frame.front_wall_id),
        ):
            if wid is not None:
                ops.extend(detect_wall_openings(scene.get(wid), side, frame))
        openings = tuple(ops)
    else:
        frame, openings, _idents, roles = identify_room_pure_geometry(scene, facts)
        floor_id = roles["floor"][0]
        wall_ids = tuple(roles["wall"])
        chair_id = roles["chair"][0]

    store = BranchStore(scene)
    floor = scene.get(floor_id)
    walls = [scene.get(wid) for wid in wall_ids]
    doors = [o for o in openings if o.touches_floor]
    orig_chair = scene.get(chair_id)
    orig_uv = footprint_center_uv(
        project_mesh_footprint(
            orig_chair.vertices, orig_chair.faces, frame.origin, frame.u_axis, frame.v_axis
        )
    )

    branch_checks: dict[str, dict[str, Any]] = {}
    repair_attempts = 0
    repairs_ok: list[bool] = []
    passing_candidates: list[tuple[str, float]] = []

    for pname, tu, tv in positions:
        store.fork("main", pname)
        placed = place_part_at_uv(store.get_part(pname, chair_id), frame, tu, tv)
        store.set_part(pname, placed)
        rules = check_all_room_rules(
            furniture=[placed],
            floor=floor,
            walls=walls,
            door_openings=doors,
            frame=frame,
            min_furniture=1,
            min_door_clearance_m=min_door_clearance_m,
        )
        all_pass = all(r.status == "pass" for r in rules)
        d_val = float(next(r for r in rules if r.rule == "door_clearance").value or 0.0)
        branch_checks[pname] = {"all_pass": all_pass, "door_distance_m": round(d_val, 6)}
        if all_pass:
            passing_candidates.append((pname, math.hypot(tu - orig_uv[0], tv - orig_uv[1])))
        else:
            # B2 fixed heuristic: always shift right (+u) by ceil((shortfall + 0.07)/0.05)*0.05
            shortfall = max(0.0, min_door_clearance_m - d_val)
            du_fix = round(math.ceil((shortfall + 0.07) / 0.05) * 0.05, 4)
            fix_branch = f"{pname}_fix"
            store.fork(pname, fix_branch)
            repaired = translate_part_uv(store.get_part(fix_branch, chair_id), frame, du_fix, 0.0)
            store.set_part(fix_branch, repaired)
            repair_attempts += 1
            rep_rules = check_all_room_rules(
                furniture=[repaired],
                floor=floor,
                walls=walls,
                door_openings=doors,
                frame=frame,
                min_furniture=1,
                min_door_clearance_m=min_door_clearance_m,
            )
            rep_pass = all(r.status == "pass" for r in rep_rules)
            rep_d = float(next(r for r in rep_rules if r.rule == "door_clearance").value or 0.0)
            branch_checks[fix_branch] = {
                "all_pass": rep_pass,
                "door_distance_m": round(rep_d, 6),
                "du_m": du_fix,
                "dv_m": 0.0,
            }
            repairs_ok.append(rep_pass)

    passed = len(repairs_ok) > 0 and all(repairs_ok)
    best_pos = min(passing_candidates, key=lambda x: x[1])[0] if passing_candidates else None
    record = {
        "task": "t05",
        "variant": variant,
        "mode": "b2",
        "model": "b2-deterministic",
        "run_id": out_dir.name,
        "turns": 0,
        "repair_attempts": repair_attempts,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "threshold_m": min_door_clearance_m,
        "best_initial_position": best_pos,
        "branch_checks": branch_checks,
        "reference": f"t05 ({variant}, thr={min_door_clearance_m:.2f}m): repairs pass",
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "b2_fixed_right_shift_violated_bounds_or_wall",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return record
