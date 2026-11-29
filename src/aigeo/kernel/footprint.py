"""2D projection and footprint geometry operators (explicit coordinate basis)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from aigeo.kernel.tol import AREA_EPS


def project_points_uv(
    points: NDArray[np.float64],
    origin: NDArray[np.float64],
    u_axis: NDArray[np.float64],
    v_axis: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Project 3D points (N, 3) onto 2D plane defined by (origin, u_axis, v_axis) in meters."""
    rel = np.asarray(points, dtype=np.float64) - np.asarray(origin, dtype=np.float64)
    u = rel @ np.asarray(u_axis, dtype=np.float64)
    v = rel @ np.asarray(v_axis, dtype=np.float64)
    return np.column_stack([u, v])


def project_mesh_footprint(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    origin: NDArray[np.float64],
    u_axis: NDArray[np.float64],
    v_axis: NDArray[np.float64],
) -> BaseGeometry:
    """Compute exact 2D union footprint of a triangle mesh projected onto (u_axis, v_axis) in m."""
    uv = project_points_uv(vertices, origin, u_axis, v_axis)
    tris = uv[faces]  # (F, 3, 2)
    e1 = tris[:, 1, :] - tris[:, 0, :]
    e2 = tris[:, 2, :] - tris[:, 0, :]
    twice_area = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    valid_mask = twice_area > (2.0 * AREA_EPS)
    valid_tris = tris[valid_mask]
    if len(valid_tris) == 0:
        return Polygon()

    polys = [Polygon(tri) for tri in valid_tris]
    merged = unary_union(polys)
    if not merged.is_valid:
        merged = merged.buffer(0.0)
    return merged


def footprint_aabb_uv(geom: BaseGeometry) -> tuple[float, float, float, float]:
    """Return (u_min, v_min, u_max, v_max) bounding box of a 2D footprint in meters."""
    if geom.is_empty:
        raise ValueError("Cannot compute AABB of an empty footprint geometry.")
    u_min, v_min, u_max, v_max = geom.bounds
    return (float(u_min), float(v_min), float(u_max), float(v_max))


def footprint_center_uv(geom: BaseGeometry) -> tuple[float, float]:
    """Return center (u_c, v_c) of the axis-aligned bounding rectangle in (u, v) (FAQ #6)."""
    u_min, v_min, u_max, v_max = footprint_aabb_uv(geom)
    return (0.5 * (u_min + u_max), 0.5 * (v_min + v_max))
