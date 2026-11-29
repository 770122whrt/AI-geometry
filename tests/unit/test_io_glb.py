"""Unit tests for io.glb loading and strict desensitization (D1-S3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from aigeo.io import extract_official_glb, load_glb, part_signature

REPO_ROOT = Path(__file__).resolve().parents[2]
ZIP_PATH = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"


def _official_glb(tmp_path: Path) -> Path:
    return extract_official_glb(ZIP_PATH, tmp_path / "models")


def test_glb_desensitization_zero_metadata_leak(tmp_path: Path) -> None:
    scene = load_glb(_official_glb(tmp_path), seed=42)
    serialized = scene.to_json()
    for forbidden in ("A00", "B00", "C0", "M_", "G_"):
        assert forbidden not in serialized, f"Leaked token {forbidden!r} in RawScene"


def test_glb_seed_invariance_by_geometric_signature(tmp_path: Path) -> None:
    glb = _official_glb(tmp_path)
    scene_a = load_glb(glb, seed=42)
    scene_b = load_glb(glb, seed=2026)

    sigs_a_raw = [part_signature(p) for p in scene_a.parts]
    sigs_b_raw = [part_signature(p) for p in scene_b.parts]
    # Different seeds should produce different ordering
    assert sigs_a_raw != sigs_b_raw

    sorted_a = sorted(scene_a.parts, key=part_signature)
    sorted_b = sorted(scene_b.parts, key=part_signature)
    assert [part_signature(p) for p in sorted_a] == [part_signature(p) for p in sorted_b]
    for pa, pb in zip(sorted_a, sorted_b, strict=True):
        assert np.allclose(pa.vertices, pb.vertices, atol=1e-9)
        assert np.array_equal(pa.faces, pb.faces)


def test_glb_face_count_and_watertight(tmp_path: Path) -> None:
    scene = load_glb(_official_glb(tmp_path), seed=7)
    assert len(scene.parts) == 18
    assert scene.total_faces == 18402
    for part in scene.parts:
        assert part.to_trimesh().is_watertight, f"{part.part_id} is not watertight"
