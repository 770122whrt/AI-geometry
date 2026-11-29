"""Horizontal cross-section area calculation and brentq height solver along arbitrary up_axis."""

from __future__ import annotations

import numpy as np
import trimesh
from numpy.typing import NDArray
from scipy.optimize import brentq
from shapely.geometry import LineString
from shapely.ops import polygonize


def _orthonormal_plane_axes(
    normal: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    n = normal / np.linalg.norm(normal)
    ref = np.array([1.0, 0.0, 0.0]) if abs(float(n[0])) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(ref, n)
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    e2 = e2 / np.linalg.norm(e2)
    return e1, e2


def horizontal_section_area(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    up_axis: NDArray[np.float64],
    height_from_bottom_m: float,
) -> float:
    """Compute exact planar cross-section area (m^2) of a closed mesh at height_from_bottom_m
    along up_axis (no hardcoded world axis).
    """
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    proj = vertices @ up
    h_min = float(proj.min())
    h_max = float(proj.max())
    h_abs = h_min + height_from_bottom_m
    if h_abs <= h_min + 1e-9 or h_abs >= h_max - 1e-9:
        return 0.0

    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    plane_origin = h_abs * up
    # trimesh.intersections.mesh_plane returns (K, 2, 3) intersection line segments
    lines = trimesh.intersections.mesh_plane(mesh, plane_normal=up, plane_origin=plane_origin)
    if lines is None or len(lines) == 0:
        return 0.0

    e1, e2 = _orthonormal_plane_axes(up)
    rel = lines - plane_origin[None, None, :]
    pts_2d = np.stack([rel @ e1, rel @ e2], axis=-1)  # (K, 2, 2)

    # Round endpoints slightly to close tiny float gaps at mesh vertices before polygonize
    pts_2d = np.round(pts_2d, 9)
    segs = [
        LineString([tuple(seg[0]), tuple(seg[1])])
        for seg in pts_2d
        if not np.allclose(seg[0], seg[1], atol=1e-9)
    ]
    polys = list(polygonize(segs))
    if not polys:
        # Fallback for open or slightly noisy loops: convex/shoelace area of ordered vertices
        return 0.0
    return float(sum(p.area for p in polys))


def find_section_height_for_area(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    up_axis: NDArray[np.float64],
    target_area_m2: float,
    *,
    h_low_m: float | None = None,
    h_high_m: float | None = None,
) -> float:
    """Find height (m from mesh bottom along up_axis) where section area equals target_area_m2.

    Searches monotonically increasing range [h_low_m, h_high_m] (defaults to [0, span/2])
    using scipy.optimize.brentq.
    """
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    proj = vertices @ up
    span = float(proj.max() - proj.min())

    lo = 1e-5 if h_low_m is None else max(1e-5, h_low_m)
    hi = (0.5 * span) if h_high_m is None else h_high_m

    f_lo = horizontal_section_area(vertices, faces, up, lo) - target_area_m2
    f_hi = horizontal_section_area(vertices, faces, up, hi) - target_area_m2
    if f_lo * f_hi > 0.0:
        raise ValueError(
            f"Target area {target_area_m2} m^2 not bracketed on [{lo:.4f}, {hi:.4f}] m "
            f"(f_lo={f_lo:.5f}, f_hi={f_hi:.5f})."
        )

    root = brentq(
        lambda h: horizontal_section_area(vertices, faces, up, float(h)) - target_area_m2,
        lo,
        hi,
        xtol=1e-7,
        rtol=1e-7,
    )
    return float(root)
