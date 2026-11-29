"""Analytic unit tests for Model A kernel ops: volume, horizontal section, box raise, cut/cap."""

from __future__ import annotations

import math

import numpy as np
import trimesh

from aigeo.io import RawPart
from aigeo.kernel import (
    LEN_TOL,
    cut_and_cap_horizontal,
    find_section_height_for_area,
    horizontal_section_area,
    ideal_sphere_cut_metrics,
    ideal_sphere_metrics,
    ideal_sphere_section_height,
    mesh_volume_and_area,
    raise_box_top,
)


def _part_from_trimesh(part_id: str, mesh: trimesh.Trimesh) -> RawPart:
    v = np.array(mesh.vertices, dtype=np.float64, copy=True)
    f = np.array(mesh.faces, dtype=np.int64, copy=True)
    v.setflags(write=False)
    f.setflags(write=False)
    return RawPart(part_id=part_id, vertices=v, faces=f)


def test_analytic_volume_and_ideal_sphere_formulas() -> None:
    box = trimesh.creation.box(extents=(2.5, 2.5, 2.5))
    m = mesh_volume_and_area(np.asarray(box.vertices), np.asarray(box.faces))
    assert m["watertight"] is True
    assert math.isclose(float(m["volume_m3"]), 15.625, abs_tol=1e-9)
    assert math.isclose(float(m["surface_area_m2"]), 37.5, abs_tol=1e-9)

    ideal = ideal_sphere_metrics(1.0)
    assert math.isclose(ideal["volume_m3"], 4.0 * math.pi / 3.0, abs_tol=1e-9)
    assert math.isclose(ideal_sphere_section_height(1.0, 1.0), 0.174350, abs_tol=1e-5)
    assert math.isclose(ideal_sphere_section_height(1.0, 1.2), 0.213847, abs_tol=1e-5)

    cut05 = ideal_sphere_cut_metrics(1.0, 0.5)
    assert math.isclose(cut05["cap_area_m2"], 2.356194, abs_tol=1e-5)
    assert math.isclose(cut05["retained_volume_m3"], 3.534292, abs_tol=1e-5)

    cut075 = ideal_sphere_cut_metrics(1.0, 0.75)
    assert math.isclose(cut075["cap_area_m2"], 2.945243, abs_tol=1e-5)
    assert math.isclose(cut075["retained_volume_m3"], 2.863431, abs_tol=1e-5)


def test_analytic_section_raise_and_cut_along_z_up() -> None:
    # Verify zero hardcoded Y-up assumption: test with Z-up!
    up_z = np.array([0.0, 0.0, 1.0], dtype=np.float64)

    cube = _part_from_trimesh("p_cube", trimesh.creation.box(extents=(2.5, 2.5, 2.5)))
    raised = raise_box_top(cube, 0.5, up_z)
    m_raised = mesh_volume_and_area(raised.vertices, raised.faces)
    assert m_raised["watertight"] is True
    assert math.isclose(float(m_raised["volume_m3"]), 18.75, abs_tol=1e-6)
    # Bottom z stayed at -1.25; top z moved from +1.25 to +1.75
    assert math.isclose(float(raised.vertices[:, 2].min()), -1.25, abs_tol=1e-9)
    assert math.isclose(float(raised.vertices[:, 2].max()), 1.75, abs_tol=1e-9)

    # Analytic icosphere cut & horizontal section along Z-up
    sph = _part_from_trimesh("p_sph", trimesh.creation.icosphere(subdivisions=4, radius=1.0))
    h_sol = find_section_height_for_area(sph.vertices, sph.faces, up_z, 1.0)
    assert abs(h_sol - 0.17435) <= 2e-3
    area_check = horizontal_section_area(sph.vertices, sph.faces, up_z, h_sol)
    assert abs(area_check - 1.0) <= 1e-4

    cut = cut_and_cap_horizontal(sph, 0.5, up_z)
    m_cut = mesh_volume_and_area(cut.vertices, cut.faces)
    assert m_cut["watertight"] is True
    assert abs(float(cut.vertices[:, 2].min()) - (-0.5)) <= LEN_TOL
    assert abs(float(m_cut["volume_m3"]) - 3.53429) / 3.53429 < 0.01
