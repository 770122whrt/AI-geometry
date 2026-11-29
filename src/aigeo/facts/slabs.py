"""Evidence-based planar slab decomposition of a fused structural shell."""

from __future__ import annotations

from dataclasses import dataclass
from math import sin

import manifold3d as m3
import numpy as np
import trimesh
from numpy.typing import NDArray

from aigeo.io import RawPart
from aigeo.kernel.footprint import project_mesh_footprint
from aigeo.kernel.tol import ANG_TOL_RAD, LEN_TOL, VOL_EPS


@dataclass(frozen=True)
class _SlabBand:
    axis: NDArray[np.float64]
    low_m: float
    high_m: float
    support_area_m2: float


def _find_slab_bands(mesh: trimesh.Trimesh, origin: NDArray[np.float64]) -> list[_SlabBand]:
    """Require two opposite broad facets with substantially overlapping footprints."""
    facets = mesh.facets
    normals = mesh.facets_normal
    areas = mesh.facets_area
    bands: list[_SlabBand] = []
    parallel_dot = float(np.cos(ANG_TOL_RAD))
    for i, normal in enumerate(normals):
        opposite = np.flatnonzero(normals[i + 1 :] @ normal < -parallel_dot) + i + 1
        face_i = mesh.faces[facets[i]]
        high = float(np.mean((mesh.vertices[face_i] - origin) @ normal))
        for j in opposite:
            face_j = mesh.faces[facets[j]]
            low = float(np.mean((mesh.vertices[face_j] - origin) @ normal))
            thickness = high - low
            # A slab needs lateral spans of at least four times its thickness.
            if thickness <= LEN_TOL or min(areas[i], areas[j]) < (4.0 * thickness) ** 2:
                continue
            if np.max(np.abs((mesh.vertices[face_j] - origin) @ normal - low)) > LEN_TOL:
                continue
            along = np.cross(normal, np.eye(3)[np.argmin(np.abs(normal))])
            along /= np.linalg.norm(along)
            across = np.cross(normal, along)
            front = project_mesh_footprint(mesh.vertices, face_i, origin, along, across)
            back = project_mesh_footprint(mesh.vertices, face_j, origin, along, across)
            shared = front.intersection(back)
            if shared.is_empty or shared.area < 0.75 * min(areas[i], areas[j]):
                continue
            rect = shared.minimum_rotated_rectangle
            if rect.geom_type != "Polygon":
                continue
            spans = np.linalg.norm(np.diff(np.asarray(rect.exterior.coords), axis=0), axis=1)
            if spans.min() >= 4.0 * thickness:
                bands.append(_SlabBand(normal, low, high, float(shared.area)))
    return sorted(bands, key=lambda band: -band.support_area_m2)


def split_orthogonal_slabs(part: RawPart) -> tuple[RawPart, ...]:
    """Partition a supported closed shell into slabs, or keep it whole if evidence is weak.

    Preserve the solid with cut caps along existing facet planes. Strip intersections are
    assigned in descending support area order, so output pieces are geometric regions.
    """
    mesh = part.to_trimesh()
    if not mesh.is_volume:
        return (part,)
    origin = part.vertices.mean(axis=0)
    bands = _find_slab_bands(mesh, origin)
    if len(bands) < 2:
        return (part,)
    axes = np.stack([band.axis for band in bands])
    alignment = np.abs(axes @ axes.T)
    orthogonal = alignment <= sin(ANG_TOL_RAD)
    if not np.any(orthogonal) or np.any((alignment < np.cos(ANG_TOL_RAD)) & ~orthogonal):
        return (part,)

    solid = m3.Manifold(
        m3.Mesh64(
            vert_properties=np.ascontiguousarray(part.vertices - origin),
            tri_verts=np.ascontiguousarray(part.faces, dtype=np.uint64),
        )
    )
    if solid.status() != m3.Error.NoError:
        return (part,)

    pending = [solid]
    pieces: list[m3.Manifold] = []
    for band in bands:
        normal = tuple(float(value) for value in band.axis)
        remaining: list[m3.Manifold] = []
        for region in pending:
            upper, below = region.split_by_plane(normal, band.low_m)
            above, slab = upper.split_by_plane(normal, band.high_m)
            if any(section.status() != m3.Error.NoError for section in (above, below, slab)):
                return (part,)
            remaining.extend(section for section in (above, below) if not section.is_empty())
            pieces.extend(piece for piece in slab.decompose() if piece.volume() > VOL_EPS)
        pending = remaining

    total_volume = sum(piece.volume() for piece in pieces)
    if len(pieces) < 2 or abs(total_volume - solid.volume()) > VOL_EPS:
        return (part,)

    output = []
    for piece in pieces:
        data = piece.to_mesh64()
        vertices = np.asarray(data.vert_properties[:, :3]) + origin
        faces = np.asarray(data.tri_verts, dtype=np.int64)
        vertices.setflags(write=False)
        faces.setflags(write=False)
        output.append((vertices, faces))
    output.sort(key=lambda item: tuple(item[0].mean(axis=0)))
    return tuple(
        RawPart(f"{part.part_id}#r{i}", vertices, faces)
        for i, (vertices, faces) in enumerate(output)
    )
