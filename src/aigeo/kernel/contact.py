"""Solid overlap (manifold3d boolean intersection) and 2D footprint containment operators."""

from __future__ import annotations

import manifold3d as m3
import numpy as np
import trimesh
from numpy.typing import NDArray
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry

from aigeo.kernel.distance import aabb_distance_lower_bound, mesh_surface_distance
from aigeo.kernel.tol import AREA_EPS, LEN_TOL, SURFACE_CONTACT_EPS_M


def _consistent_winding(mesh: trimesh.Trimesh) -> NDArray[np.int64] | None:
    """Orient triangles across shared edges without altering already oriented shells."""
    faces = np.asarray(mesh.faces)
    if mesh.is_winding_consistent:
        return faces

    pairs = mesh.face_adjacency
    edges = mesh.face_adjacency_edges
    pair_faces = faces[pairs]
    forward = np.any(
        (pair_faces == edges[:, 0, None, None])
        & (np.roll(pair_faces, -1, axis=-1) == edges[:, 1, None, None]),
        axis=-1,
    )
    opposite_flip = forward[:, 0] == forward[:, 1]
    neighbors: list[list[tuple[int, bool]]] = [[] for _ in faces]
    for (a, b), reverse in zip(pairs.tolist(), opposite_flip.tolist(), strict=True):
        neighbors[a].append((b, reverse))
        neighbors[b].append((a, reverse))

    flip = np.full(len(faces), -1, dtype=np.int8)
    for first in range(len(faces)):
        if flip[first] >= 0:
            continue
        flip[first] = 0
        component = [first]
        for face in component:
            for adjacent, reverse in neighbors[face]:
                required = flip[face] ^ reverse
                if flip[adjacent] < 0:
                    flip[adjacent] = required
                    component.append(adjacent)
                elif flip[adjacent] != required:
                    return None
        # Choose the sign that changes fewer input triangles. This preserves
        # the original sign of intact exterior components and inner cavities.
        if np.count_nonzero(flip[component]) > len(component) / 2:
            flip[component] ^= 1

    repaired = faces.copy()
    repaired[flip == 1] = faces[flip == 1][:, [0, 2, 1]]
    return repaired


def _to_manifold(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    shift: NDArray[np.float64],
) -> m3.Manifold | None:
    """Build a positively oriented manifold3d.Manifold shifted near origin for float32 precision."""
    v = np.ascontiguousarray(vertices - shift[None, :], dtype=np.float32)
    f = np.ascontiguousarray(faces, dtype=np.uint32)
    mf = m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=f))
    if mf.status() != m3.Error.NoError:
        # Formats may split coincident vertices at face seams or mix triangle windings.
        repaired = trimesh.Trimesh(vertices=v.copy(), faces=f.copy(), process=False)
        repaired.merge_vertices()
        if not repaired.is_watertight:
            return None
        oriented_faces = _consistent_winding(repaired)
        if oriented_faces is None:
            return None
        v = np.ascontiguousarray(repaired.vertices, dtype=np.float32)
        f = np.ascontiguousarray(oriented_faces, dtype=np.uint32)
        mf = m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=f))
        if mf.status() != m3.Error.NoError:
            return None
    if mf.volume() < 0.0:
        mf_rev = m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=f[:, [0, 2, 1]]))
        if mf_rev.status() == m3.Error.NoError:
            return mf_rev
    return mf


def solid_intersection_volume_m3(
    verts_a: NDArray[np.float64],
    faces_a: NDArray[np.int64],
    verts_b: NDArray[np.float64],
    faces_b: NDArray[np.int64],
) -> tuple[float, str]:
    """Compute exact 3D boolean intersection volume (m^3) between two closed triangle meshes.

    Returns (volume_m3, method_name). If a shell remains open after repair, measure
    surface separation/contact and report zero computable solid intersection volume.
    """
    if aabb_distance_lower_bound(verts_a, verts_b) > 0.0:
        return 0.0, "aabb_disjoint"

    shift = 0.5 * (verts_a.mean(axis=0) + verts_b.mean(axis=0))
    ma = _to_manifold(verts_a, faces_a, shift)
    mb = _to_manifold(verts_b, faces_b, shift)
    if ma is None or mb is None:
        gap = mesh_surface_distance(verts_a, faces_a, verts_b, faces_b, exact=True)
        if gap > SURFACE_CONTACT_EPS_M:
            return 0.0, "surface_disjoint_non_manifold"
        return 0.0, "surface_contact_non_manifold"

    inter = ma ^ mb
    vol = max(0.0, float(inter.volume()))
    return vol, "manifold3d"


def footprint_containment(
    furniture_fp: BaseGeometry,
    floor_fp: BaseGeometry,
) -> dict[str, float | bool]:
    """Check whether 2D furniture footprint lies completely inside floor_fp (SI units: m, m^2).

    Passes when max protrusion outside floor_fp is <= LEN_TOL (1 mm).
    """
    if furniture_fp.is_empty or floor_fp.is_empty:
        raise ValueError("Cannot evaluate containment on empty 2D geometry.")

    outside = furniture_fp.difference(floor_fp)
    outside_area = float(outside.area)
    if outside.is_empty or outside_area <= AREA_EPS:
        # Fully inside (within area eps): report minimum clearance to floor boundary
        clearance = float(furniture_fp.distance(floor_fp.boundary))
        return {
            "inside": True,
            "max_overshoot_m": 0.0,
            "outside_area_m2": outside_area,
            "signed_margin_m": clearance,
        }

    # Extract exterior vertices of outside polygon(s) to measure exact max overshoot distance
    if isinstance(outside, Polygon):
        polys = [outside]
    elif isinstance(outside, MultiPolygon):
        polys = list(outside.geoms)
    else:
        polys = [g for g in getattr(outside, "geoms", []) if isinstance(g, Polygon)]

    max_overshoot = 0.0
    for poly in polys:
        for x, y in poly.exterior.coords:
            d = float(floor_fp.distance(Point(x, y)))
            if d > max_overshoot:
                max_overshoot = d

    inside = max_overshoot <= LEN_TOL
    signed_margin = 0.0 if inside else -max_overshoot
    return {
        "inside": inside,
        "max_overshoot_m": max_overshoot,
        "outside_area_m2": outside_area,
        "signed_margin_m": signed_margin,
    }
