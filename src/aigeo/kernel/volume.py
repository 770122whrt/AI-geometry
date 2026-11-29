"""Closed-mesh volume/area measurements and ideal analytic reference formulas (SI: m, m^2, m^3)."""

from __future__ import annotations

import math

import numpy as np
import trimesh
from numpy.typing import NDArray


def mesh_volume_and_area(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
) -> dict[str, float | bool]:
    """Compute volume (m^3), surface area (m^2), and watertightness of a triangle mesh."""
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    vol = abs(float(mesh.volume))
    area = float(mesh.area)
    return {
        "watertight": bool(mesh.is_watertight),
        "volume_m3": vol,
        "surface_area_m2": area,
    }


def ideal_sphere_metrics(radius_m: float) -> dict[str, float]:
    """Analytic surface area (m^2) and volume (m^3) of an ideal sphere of radius radius_m."""
    if radius_m <= 0.0:
        raise ValueError(f"radius_m must be > 0, got {radius_m}")
    return {
        "radius_m": radius_m,
        "surface_area_m2": 4.0 * math.pi * radius_m * radius_m,
        "volume_m3": (4.0 / 3.0) * math.pi * (radius_m**3),
    }


def ideal_sphere_section_height(radius_m: float, target_area_m2: float) -> float:
    """Height h in [0, R] above bottom pole where section area equals target_area_m2."""
    max_area = math.pi * radius_m * radius_m
    if target_area_m2 < 0.0 or target_area_m2 > max_area:
        raise ValueError(
            f"target_area_m2={target_area_m2} out of valid sphere range [0, {max_area:.6f}]"
        )
    # Cross-section radius r(h) satisfies r^2 = R^2 - (R - h)^2 = A / pi
    return radius_m - math.sqrt(max(0.0, radius_m * radius_m - target_area_m2 / math.pi))


def ideal_sphere_cut_metrics(radius_m: float, cut_height_from_bottom_m: float) -> dict[str, float]:
    """Analytic cap area (m^2) and retained upper volume (m^3) for cut at height h from bottom."""
    h = cut_height_from_bottom_m
    if h <= 0.0 or h >= 2.0 * radius_m:
        raise ValueError(f"cut_height_from_bottom_m={h} must lie strictly inside (0, 2R).")
    cap_area = math.pi * h * (2.0 * radius_m - h)
    removed_cap_vol = (math.pi * h * h / 3.0) * (3.0 * radius_m - h)
    total_vol = (4.0 / 3.0) * math.pi * (radius_m**3)
    return {
        "cut_height_m": h,
        "cap_area_m2": cap_area,
        "retained_volume_m3": total_vol - removed_cap_vol,
    }
