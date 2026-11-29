"""Background demo script (B0 hardcoded baseline failure vs Ours, for Plan §5 video slide).

Demonstrates why naive hardcoded geometry scripts (relying on node names like 'C040' or
assuming world +X/-Z axes) fail immediately under anonymization, 33-deg yaw, or Z-up conversion,
while our pure-geometry frame & facts layer remains exact (0.0000 m error).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from aigeo.eval import rigid_transform_scene
from aigeo.facts import extract_scene_facts
from aigeo.io import RawPart, RawScene, extract_official_glb, load_glb
from aigeo.spatial_map import door_distance_m
from aigeo.tasks.t09 import identify_room_pure_geometry

REPO_ROOT = Path(__file__).resolve().parents[1]
ZIP_PATH = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"
OUT_PATH = REPO_ROOT / "outputs" / "probes" / "b0_vs_ours_demo.json"


def _b0_hardcoded_door_distance(scene: RawScene) -> tuple[float | None, str]:
    """Naive B0 script: looks up 'C040' by name and assumes world X = u + 4.6, Z = 2.0 - v."""
    try:
        chair = scene.get("C040")
    except KeyError:
        return None, "CRASH: KeyError('C040') under anonymous deserialization"
    x_min = float(chair.vertices[:, 0].min())
    return x_min - 4.60, "hardcoded_world_x"


def _b0_hardcoded_axis_only(chair: RawPart) -> float:
    """Even if given the chair object directly, assuming world X = u + 4.6 breaks under yaw/Z-up."""
    return float(chair.vertices[:, 0].min()) - 4.60


def main() -> int:
    glb = extract_official_glb(ZIP_PATH, REPO_ROOT / "outputs" / "models")
    scene = load_glb(glb, seed=42)
    facts = extract_scene_facts(scene)
    frame, openings, _idents, roles = identify_room_pure_geometry(scene, facts)
    door = next(o for o in openings if o.touches_floor)
    chair = scene.get(roles["chair"][0])
    d_ours_orig = door_distance_m(chair, door, frame)

    # Perturbation 1: 33 deg yaw + translation (5, -2, 3)
    scene_yaw = rigid_transform_scene(
        scene, yaw_deg=33.0, up_axis=np.asarray(facts.up_axis), translation=(5.0, -2.0, 3.0)
    )
    facts_yaw = extract_scene_facts(scene_yaw)
    frame_yaw, ops_yaw, _id_yaw, roles_yaw = identify_room_pure_geometry(scene_yaw, facts_yaw)
    door_yaw = next(o for o in ops_yaw if o.touches_floor)
    chair_yaw = scene_yaw.get(roles_yaw["chair"][0])
    d_ours_yaw = door_distance_m(chair_yaw, door_yaw, frame_yaw)
    d_b0_yaw = _b0_hardcoded_axis_only(chair_yaw)

    # Perturbation 2: full Z-up conversion (Rx 90 deg)
    rot_zup = Rotation.from_euler("x", 90.0, degrees=True).as_matrix()
    zup_parts = []
    for p in scene.parts:
        v = (p.vertices @ rot_zup.T).astype(np.float64)
        v.setflags(write=False)
        zup_parts.append(RawPart(part_id=p.part_id, vertices=v, faces=p.faces))
    scene_zup = RawScene(parts=tuple(zup_parts), source_format="usd_sim_zup")
    facts_zup = extract_scene_facts(scene_zup)
    frame_zup, ops_zup, _id_zup, roles_zup = identify_room_pure_geometry(scene_zup, facts_zup)
    door_zup = next(o for o in ops_zup if o.touches_floor)
    chair_zup = scene_zup.get(roles_zup["chair"][0])
    d_ours_zup = door_distance_m(chair_zup, door_zup, frame_zup)

    b0_val, b0_msg = _b0_hardcoded_door_distance(scene)
    summary = {
        "reference_door_distance_m": 0.4700,
        "b0_anonymous_lookup": {"value_m": b0_val, "status": b0_msg},
        "b0_world_axis_under_33deg_yaw_m": round(d_b0_yaw, 4),
        "ours_original_m": round(d_ours_orig, 6),
        "ours_33deg_yaw_translated_m": round(d_ours_yaw, 6),
        "ours_z_up_converted_m": round(d_ours_zup, 6),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
