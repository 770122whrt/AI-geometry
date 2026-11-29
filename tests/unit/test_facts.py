"""Unit tests for facts layer: spatial grouping, up-axis inference, summary budget (D1-S4)."""

from __future__ import annotations

import math

import numpy as np
from scipy.spatial.transform import Rotation

from aigeo.facts import SceneFacts, infer_up_axis, partition_scene
from aigeo.io import RawPart, RawScene


def _rotate_scene(scene: RawScene, rot: Rotation) -> RawScene:
    r_mat = rot.as_matrix()
    rotated = []
    for p in scene.parts:
        verts = (p.vertices @ r_mat.T).astype(np.float64)
        verts.setflags(write=False)
        rotated.append(RawPart(part_id=p.part_id, vertices=verts, faces=p.faces))
    return RawScene(parts=tuple(rotated), source_format=scene.source_format)


def test_facts_partition_and_up_inference(official_facts: SceneFacts) -> None:
    facts = official_facts

    # 1. Three spatial groups with counts 2 / 2 / 14
    sizes = sorted(len(g.part_ids) for g in facts.groups)
    assert sizes == [2, 2, 14]

    # 2. Inferred up within 0.1 deg of glTF +Y
    up = np.asarray(facts.up_axis, dtype=np.float64)
    cos_ang = float(np.clip(np.dot(up, np.array([0.0, 1.0, 0.0])), -1.0, 1.0))
    ang_deg = math.degrees(math.acos(cos_ang))
    assert ang_deg <= 0.1, f"Inferred up deviated by {ang_deg:.4f} deg: {up}"

    # 3. list_parts summary well under 4k tokens (~16k chars)
    summary = facts.list_parts_summary()
    assert len(summary) < 8000, f"Summary too long: {len(summary)} chars"


def test_facts_up_invariance_under_33deg_yaw_and_z_up(official_scene: RawScene) -> None:
    # 33 deg yaw around +Y: inferred up must stay +Y (<= 0.1 deg)
    rot_yaw = Rotation.from_euler("y", 33.0, degrees=True)
    scene_yaw = _rotate_scene(official_scene, rot_yaw)
    groups_yaw = partition_scene(scene_yaw)
    up_yaw, _ = infer_up_axis(scene_yaw, groups_yaw)
    ang_yaw = math.degrees(math.acos(float(np.clip(np.dot(up_yaw, [0.0, 1.0, 0.0]), -1.0, 1.0))))
    assert ang_yaw <= 0.1

    # Full 90 deg X rotation (Y-up -> Z-up): inferred up must track rotated +Z!
    rot_zup = Rotation.from_euler("x", 90.0, degrees=True)
    scene_zup = _rotate_scene(official_scene, rot_zup)
    groups_zup = partition_scene(scene_zup)
    up_zup, _ = infer_up_axis(scene_zup, groups_zup)
    expected_up = rot_zup.apply(np.array([0.0, 1.0, 0.0]))
    ang_zup = math.degrees(math.acos(float(np.clip(np.dot(up_zup, expected_up), -1.0, 1.0))))
    assert ang_zup <= 0.1
    assert sorted(len(g.part_ids) for g in groups_zup) == [2, 2, 14]
