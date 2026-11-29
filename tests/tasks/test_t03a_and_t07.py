"""Task 03-A & Task 07 regression tests (D5-S2..S5): volumes, sections, GLB subprocess reload."""

from __future__ import annotations

import math
from pathlib import Path

from aigeo.io import RawScene
from aigeo.tasks.t03a import run_t03a
from aigeo.tasks.t07 import run_t07


def test_t03a_standard_and_1_2m2_variant_and_replay(
    official_scene: RawScene, tmp_path: Path
) -> None:
    std_dir = tmp_path / "t03a_std"
    rec = run_t03a(scene=official_scene, out_dir=std_dir, target_area_m2=1.0, variant="standard")
    assert rec["passed_acceptance"] is True
    assert math.isclose(rec["cube_volume_m3"], 15.625, abs_tol=1e-3)
    assert rec["sphere_vol_rel_err_pct"] < 0.3
    assert math.isclose(rec["section_ideal_height_m"], 0.17435, abs_tol=1e-4)
    assert abs(rec["section_mesh_height_m"] - 0.17435) <= 1e-3

    # Replay verifies local re-execution matches recorded details_hash
    rep_dir = tmp_path / "t03a_rep"
    rep = run_t03a(
        scene=official_scene,
        out_dir=rep_dir,
        target_area_m2=1.0,
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True

    # Variant: 1.2 m^2 section height -> ideal 0.21385 m
    var_dir = tmp_path / "t03a_1_2"
    var = run_t03a(scene=official_scene, out_dir=var_dir, target_area_m2=1.2, variant="area_1_2")
    assert var["passed_acceptance"] is True
    assert math.isclose(var["section_ideal_height_m"], 0.21385, abs_tol=1e-4)
    assert abs(var["section_mesh_height_m"] - 0.21385) <= 1e-3


def test_t07_standard_0_5m_and_variant_0_75m_with_subprocess_reload(
    official_scene: RawScene, tmp_path: Path
) -> None:
    std_dir = tmp_path / "t07_std"
    rec = run_t07(scene=official_scene, out_dir=std_dir, cut_height_m=0.5, variant="standard")
    assert rec["passed_acceptance"] is True
    assert (std_dir / "cube_raised.glb").exists()
    assert (std_dir / "sphere_cut.glb").exists()

    cube = rec["cube_reloaded"]
    assert cube["watertight"] is True
    assert cube["boundary_edges"] == 0
    assert cube["duplicate_faces"] == 0
    assert math.isclose(cube["volume_m3"], 18.750, abs_tol=1e-3)
    assert math.isclose(cube["height_span_m"], 3.000, abs_tol=1e-3)
    assert cube["bottom_shift_m"] <= 1e-6

    sph = rec["sphere_reloaded"]
    assert sph["watertight"] is True
    assert sph["boundary_edges"] == 0
    assert sph["duplicate_faces"] == 0
    assert sph["max_upper_vertex_disp_m"] <= 1e-6
    assert sph["volume_rel_err_pct"] < 0.3
    assert math.isclose(sph["ideal_cap_area_m2"], 2.35619, abs_tol=1e-4)
    assert math.isclose(sph["ideal_volume_m3"], 3.53429, abs_tol=1e-4)
    assert abs(sph["mesh_cap_area_m2"] - sph["orig_mesh_section_area_m2"]) <= 1e-3

    # Replay verifies subprocess reload produces identical details_hash
    rep_dir = tmp_path / "t07_rep"
    rep = run_t07(
        scene=official_scene,
        out_dir=rep_dir,
        cut_height_m=0.5,
        variant="standard",
        replay_trace=std_dir / "trace.jsonl",
    )
    assert rep["passed_acceptance"] is True

    # Variant: cut height = 0.75 m -> ideal cap 2.94524 m^2, ideal vol 2.86343 m^3
    var_dir = tmp_path / "t07_075"
    var = run_t07(scene=official_scene, out_dir=var_dir, cut_height_m=0.75, variant="cut_0_75")
    assert var["passed_acceptance"] is True
    sph75 = var["sphere_reloaded"]
    assert sph75["watertight"] is True
    assert sph75["boundary_edges"] == 0
    assert sph75["duplicate_faces"] == 0
    assert sph75["max_upper_vertex_disp_m"] <= 1e-6
    assert sph75["volume_rel_err_pct"] < 0.3
    assert math.isclose(sph75["ideal_cap_area_m2"], 2.94524, abs_tol=1e-4)
    assert math.isclose(sph75["ideal_volume_m3"], 2.86343, abs_tol=1e-4)
