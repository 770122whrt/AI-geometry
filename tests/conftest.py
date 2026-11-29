"""Shared pytest fixtures for fast, read-only access to the official GLB."""

from __future__ import annotations

from pathlib import Path

import pytest

from aigeo.facts import SceneFacts, extract_scene_facts
from aigeo.io import RawScene, extract_official_glb, load_glb

REPO_ROOT = Path(__file__).resolve().parents[1]
ZIP_PATH = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"


@pytest.fixture(scope="session")
def official_glb_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Extract official GLB once per test session into temporary sandbox."""
    out_dir = tmp_path_factory.mktemp("models")
    return extract_official_glb(ZIP_PATH, out_dir)


@pytest.fixture(scope="session")
def official_scene(official_glb_path: Path) -> RawScene:
    """Load desensitized official GLB once with fixed seed 42."""
    return load_glb(official_glb_path, seed=42)


@pytest.fixture(scope="session")
def official_facts(official_scene: RawScene) -> SceneFacts:
    """Extract semantic-free facts for official scene once per test session."""
    return extract_scene_facts(official_scene)
