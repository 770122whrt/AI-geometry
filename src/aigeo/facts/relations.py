"""Semantic-free relation candidates, slab openings, and region splitting (D3-S1)."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations, product
from typing import Any, Literal

import numpy as np
import trimesh
from numpy.typing import NDArray
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError, cKDTree
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

from aigeo.facts.partition import PartGroup
from aigeo.io import RawPart, RawScene
from aigeo.kernel import (
    AREA_EPS,
    LEN_TOL,
    REL_TOL,
    VOL_EPS,
    aabb_distance_lower_bound,
    ideal_sphere_metrics,
    mesh_surface_distance,
    points_to_mesh_distance,
    project_mesh_footprint,
)
from aigeo.kernel.tol import SURFACE_CONTACT_EPS_M


@dataclass(frozen=True)
class RelationCandidate:
    """Pairwise geometric proximity/support relation between two anonymous parts."""

    part_a: str
    part_b: str
    group_id: str
    surface_gap_m: float
    touching: bool
    a_resting_on_b: bool
    b_resting_on_a: bool

    def to_dict(self) -> dict[str, Any]:
        """Convert to JSON-serializable dict."""
        return {
            "part_a": self.part_a,
            "part_b": self.part_b,
            "group_id": self.group_id,
            "surface_gap_m": round(self.surface_gap_m, 4),
            "touching": self.touching,
            "a_resting_on_b": self.a_resting_on_b,
            "b_resting_on_a": self.b_resting_on_a,
        }


@dataclass(frozen=True)
class SlabOpeningFact:
    """Semantic-free through-opening detected directly on a vertical slab mesh."""

    slab_part_id: str
    width_m: float
    height_m: float
    sill_from_slab_bottom_m: float
    touches_slab_bottom: bool
    area_m2: float
    # 2D bounds on the slab's (tangent, up) elevation plane relative to slab centroid
    t_min_m: float
    t_max_m: float
    h_min_m: float
    h_max_m: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "slab_part_id": self.slab_part_id,
            "width_m": round(self.width_m, 4),
            "height_m": round(self.height_m, 4),
            "sill_from_slab_bottom_m": round(self.sill_from_slab_bottom_m, 4),
            "touches_slab_bottom": self.touches_slab_bottom,
            "area_m2": round(self.area_m2, 4),
        }


@dataclass(frozen=True)
class WallAttachmentFact:
    """Geometric evidence of wall attachment and whether a through-opening sits behind a part."""

    part_id: str
    host_slab_id: str | None
    surface_gap_m: float | None
    embedded_in_slab: bool
    behind_through_opening: bool
    opening_touches_bottom: bool | None
    opening_width_m: float | None
    opening_height_m: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_id": self.part_id,
            "host_slab_id": self.host_slab_id,
            "surface_gap_m": None if self.surface_gap_m is None else round(self.surface_gap_m, 4),
            "embedded_in_slab": self.embedded_in_slab,
            "behind_through_opening": self.behind_through_opening,
            "opening_touches_bottom": self.opening_touches_bottom,
            "opening_width_m": (
                None if self.opening_width_m is None else round(self.opening_width_m, 4)
            ),
            "opening_height_m": (
                None if self.opening_height_m is None else round(self.opening_height_m, 4)
            ),
        }


def split_part_into_components(part: RawPart) -> tuple[RawPart, ...]:
    """Split a RawPart into topologically connected sub-region RawParts (for merged meshes)."""
    n_verts = int(part.vertices.shape[0])
    faces = part.faces
    if n_verts == 0 or len(faces) == 0:
        return (part,)

    rows = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    cols = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    graph = coo_matrix((np.ones(len(rows), dtype=np.int8), (rows, cols)), shape=(n_verts, n_verts))
    n_comp, labels = connected_components(graph, directed=False)
    if n_comp <= 1:
        return (part,)

    face_comp = labels[faces[:, 0]]
    subparts: list[RawPart] = []
    for c_idx in range(n_comp):
        f_mask = face_comp == c_idx
        sub_f = faces[f_mask]
        if len(sub_f) == 0:
            continue
        used_v, inv = np.unique(sub_f, return_inverse=True)
        new_v = np.array(part.vertices[used_v], dtype=np.float64, copy=True)
        new_f = inv.reshape(-1, 3).astype(np.int64)
        new_v.setflags(write=False)
        new_f.setflags(write=False)
        subparts.append(RawPart(part_id=f"{part.part_id}#r{c_idx}", vertices=new_v, faces=new_f))

    # Deterministic order by centroid so region numbering is stable
    subparts.sort(key=lambda sp: tuple(np.round(sp.vertices.mean(axis=0), 4)))
    renamed: list[RawPart] = []
    for idx, sp in enumerate(subparts):
        renamed.append(
            RawPart(part_id=f"{part.part_id}#r{idx}", vertices=sp.vertices, faces=sp.faces)
        )
    return tuple(renamed)


def _sphere_fit(part: RawPart, volume_m3: float) -> tuple[NDArray[np.float64], float] | None:
    """Fit a sphere locally and accept only a near-spherical closed mesh."""
    if len(part.vertices) < 12:
        return None
    origin = part.vertices.mean(axis=0)
    local = part.vertices - origin
    xyz, _, rank, _ = np.linalg.lstsq(
        np.column_stack([2.0 * local, np.ones(len(local))]), np.sum(local**2, axis=1), rcond=None
    )
    if rank != 4:
        return None
    radii = np.linalg.norm(local - xyz[:3], axis=1)
    radius = float(radii.mean())
    if radius <= SURFACE_CONTACT_EPS_M or np.max(np.abs(radii - radius)) > REL_TOL * radius:
        return None
    ideal = ideal_sphere_metrics(radius)["volume_m3"]
    if abs(ideal - volume_m3) > REL_TOL * ideal:
        return None
    return origin + xyz[:3], radius


def _sphere_region_reference(
    subject: RawPart,
    region: RawPart,
    volume_m3: float,
    origin: NDArray[np.float64],
    planes: NDArray[np.float64],
) -> dict[str, Any] | None:
    fitted = _sphere_fit(subject, volume_m3)
    if fitted is None:
        return None
    center, radius = fitted
    distances = -((center - origin) @ planes[:, :3].T + planes[:, 3])
    min_face_dist = float(distances.min())
    clearance = min_face_dist - radius
    center_gap = (
        float(points_to_mesh_distance(center[None], region.vertices, region.faces)[0])
        if min_face_dist < 0
        else 0.0
    )
    volume = ideal_sphere_metrics(radius)["volume_m3"]
    inside = None
    if clearance >= -SURFACE_CONTACT_EPS_M:
        inside = volume
    elif center_gap >= radius - SURFACE_CONTACT_EPS_M:
        inside = 0.0
    elif np.count_nonzero(distances < radius - SURFACE_CONTACT_EPS_M) == 1:
        # Exact spherical cap when only one supporting plane cuts the sphere.
        cap_h = radius - min_face_dist
        inside = volume - np.pi * cap_h**2 * (radius - cap_h / 3.0)
    return {
        "center_world_m": np.round(center, 6).tolist(),
        "radius_m": round(radius, 6),
        "center_min_inward_plane_distance_m": round(min_face_dist, 6),
        "signed_boundary_clearance_m": round(clearance, 6),
        "surface_distance_m": round(max(0.0, clearance, center_gap - radius), 6),
        "volume_m3": round(volume, 6),
        "volume_in_m3": round(float(inside), 6) if inside is not None else None,
        "volume_out_m3": round(float(volume - inside), 6) if inside is not None else None,
    }


def measure_closed_region_relation(
    subject: RawPart,
    region: RawPart,
    *,
    subject_volume_m3: float,
    region_volume_m3: float,
    intersection_volume_m3: float,
    surface_distance_m: float,
) -> dict[str, Any]:
    """Measure directional containment for closed meshes and signed convex boundary clearance."""
    origin = region.vertices.mean(axis=0)
    clearance = None
    analytic = None
    try:
        hull = ConvexHull(region.vertices - origin)
    except QhullError:
        hull = None
    if hull is not None and abs(hull.volume - region_volume_m3) <= max(
        VOL_EPS, SURFACE_CONTACT_EPS_M * hull.area
    ):
        planes = np.unique(np.round(hull.equations, 10), axis=0)
        local_verts = subject.vertices - origin
        planes_per_batch = max(1, 100_000 // len(local_verts))
        max_offset = -np.inf
        for start in range(0, len(planes), planes_per_batch):
            chunk = planes[start : start + planes_per_batch]
            max_offset = max(max_offset, float(np.max(local_verts @ chunk[:, :3].T + chunk[:, 3])))
        clearance = -max_offset
        analytic = _sphere_region_reference(subject, region, subject_volume_m3, origin, planes)

    inside = min(intersection_volume_m3, subject_volume_m3)
    if clearance is not None and clearance >= -SURFACE_CONTACT_EPS_M:
        inside = subject_volume_m3
    outside = subject_volume_m3 - inside
    if inside <= VOL_EPS:
        relation = "external_tangent" if surface_distance_m <= LEN_TOL else "outside"
    elif outside <= VOL_EPS:
        outside, inside = 0.0, subject_volume_m3
        surface_distance_m = (
            max(0.0, clearance)
            if clearance is not None
            else mesh_surface_distance(
                subject.vertices, subject.faces, region.vertices, region.faces, exact=True
            )
        )
        relation = "internal_tangent" if surface_distance_m <= LEN_TOL else "strictly_inside"
        if clearance is None:
            clearance = surface_distance_m
    else:
        relation = "intersecting"

    return {
        "relation": relation,
        "signed_boundary_clearance_m": round(clearance, 6) if clearance is not None else None,
        "surface_distance_m": round(surface_distance_m, 6),
        "volume_in_m3": round(inside, 6),
        "volume_out_m3": round(outside, 6),
        "sphere_reference": analytic,
    }


def _vertical_slab_axes(
    slab: RawPart,
    up_axis: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]] | None:
    """Return (origin, tangent_axis, normal_axis) for a vertical slab, or None if horizontal."""
    up = up_axis / np.linalg.norm(up_axis)
    mesh = slab.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    # Keep predominantly horizontal normals (perpendicular to up)
    horiz_mask = np.abs(normals @ up) < 0.2
    if not np.any(horiz_mask):
        return None
    h_normals = normals[horiz_mask]
    h_areas = areas[horiz_mask]
    if float(np.sum(h_areas)) < 0.3 * float(mesh.area):
        return None

    # Dominant horizontal normal direction via quantized direction area clustering
    # (prevents a large single cap triangle on a finely tessellated wall from winning)
    proj_n = h_normals - np.outer(h_normals @ up, up)
    norms = np.linalg.norm(proj_n, axis=1)
    valid = norms > 1e-9
    if not np.any(valid):
        return None
    unit_n = proj_n[valid] / norms[valid, None]
    unit_a = h_areas[valid]

    # Canonicalize opposite normals (+/- n represent the same slab thickness axis)
    buckets: dict[tuple[int, int, int], list[Any]] = {}
    for nv, area in zip(unit_n, unit_a, strict=True):
        # Pick deterministic sign: first non-zero component > 0
        for comp in nv:
            if abs(float(comp)) > 1e-4:
                if comp < 0:
                    nv = -nv
                break
        key = (round(float(nv[0]), 2), round(float(nv[1]), 2), round(float(nv[2]), 2))
        if key not in buckets:
            buckets[key] = [0.0, np.zeros(3, dtype=np.float64)]
        buckets[key][0] += float(area)
        buckets[key][1] += float(area) * nv

    best_area, best_vec = max(buckets.values(), key=lambda item: item[0])
    norm = float(np.linalg.norm(best_vec))
    if best_area <= 0.0 or norm < 1e-9:
        return None
    n = best_vec / norm
    t = np.cross(up, n)
    t = t / np.linalg.norm(t)

    # Verify slab is thin along n compared to t
    span_n = float((slab.vertices @ n).max() - (slab.vertices @ n).min())
    span_t = float((slab.vertices @ t).max() - (slab.vertices @ t).min())
    if span_t <= 1e-6 or (span_n / span_t) >= 0.35:
        return None

    origin = slab.vertices.mean(axis=0)
    return origin, t, n


def _polygons(shape: Any) -> list[Polygon]:
    if isinstance(shape, Polygon):
        return [shape] if not shape.is_empty else []
    return [g for g in getattr(shape, "geoms", ()) if isinstance(g, Polygon)]


def _slab_midsection(
    slab: RawPart,
    origin: NDArray[np.float64],
    tangent: NDArray[np.float64],
    up: NDArray[np.float64],
    normal: NDArray[np.float64],
) -> Any:
    coords = (slab.vertices - origin) @ normal
    mid = 0.5 * (coords.min() + coords.max())
    lines = trimesh.intersections.mesh_plane(
        slab.to_trimesh(), plane_normal=normal, plane_origin=origin + mid * normal
    )
    projected = np.round((lines - origin) @ np.stack([tangent, up], axis=1), 9)
    contours = unary_union([LineString(line) for line in projected if np.any(line[0] != line[1])])
    material = Polygon()
    # Polygonize produces both the annulus and the nested face. Use ring parity.
    for poly in polygonize(contours):
        material = material.symmetric_difference(Polygon(poly.exterior))
    return material


def detect_slab_through_openings(
    slab: RawPart,
    up_axis: NDArray[np.float64],
    *,
    min_opening_area_m2: float = 0.1,
) -> tuple[SlabOpeningFact, ...]:
    """Detect through-openings on a vertical slab purely from geometry (no RoomFrame needed)."""
    up = up_axis / np.linalg.norm(up_axis)
    axes = _vertical_slab_axes(slab, up)
    if axes is None:
        return ()
    origin, t_axis, _ = axes
    return slab_openings_in_plane(slab, origin, t_axis, up, min_opening_area_m2=min_opening_area_m2)


def slab_openings_in_plane(
    slab: RawPart,
    origin: NDArray[np.float64],
    t_axis: NDArray[np.float64],
    up: NDArray[np.float64],
    *,
    min_opening_area_m2: float = 0.1,
) -> tuple[SlabOpeningFact, ...]:
    """Measure through-openings in a supplied orthonormal wall elevation plane."""
    n_axis = np.cross(t_axis, up)
    slab_2d = project_mesh_footprint(slab.vertices, slab.faces, origin, t_axis, up)
    if slab_2d.is_empty:
        return ()

    t_min, h_min, t_max, h_max = slab_2d.bounds
    windows = [
        hole
        for solid in _polygons(slab_2d)
        for ring in solid.interiors
        for hole in _polygons(Polygon(ring).difference(slab_2d))
    ]
    bottom = LineString([(t_min, h_min), (t_max, h_min)])
    doors = []
    jamb_margin_m = 20.0 * LEN_TOL
    for notch in _polygons(box(t_min, h_min, t_max, h_max).difference(slab_2d)):
        t0, _, t1, h1 = notch.bounds
        if (
            notch.intersection(bottom).length > LEN_TOL
            and t0 > t_min + jamb_margin_m
            and t1 < t_max - jamb_margin_m
            and h1 < h_max - jamb_margin_m
        ):
            doors.append(notch)

    candidates = [p for p in (*windows, *doors) if p.area >= min_opening_area_m2]
    if not candidates:
        return ()
    midsection = _slab_midsection(slab, origin, t_axis, up, n_axis)
    if midsection.is_empty:
        return ()

    out: list[SlabOpeningFact] = []
    for poly in candidates:
        if midsection.intersection(poly.buffer(-LEN_TOL)).area > AREA_EPS:
            continue
        ot0, oh0, ot1, oh1 = poly.bounds
        sill = float(oh0 - h_min)
        out.append(
            SlabOpeningFact(
                slab_part_id=slab.part_id,
                width_m=float(ot1 - ot0),
                height_m=float(oh1 - oh0),
                sill_from_slab_bottom_m=sill,
                touches_slab_bottom=abs(sill) <= 5.0 * LEN_TOL,
                area_m2=float(poly.area),
                t_min_m=float(ot0),
                t_max_m=float(ot1),
                h_min_m=float(oh0),
                h_max_m=float(oh1),
            )
        )
    out.sort(key=lambda o: (o.t_min_m, o.h_min_m))
    return tuple(out)


@dataclass(frozen=True)
class SlabContactFact:
    """Pairwise semantic-free contact, embedding, and opening-overlap fact (target vs slab)."""

    target_id: str
    slab_id: str
    surface_gap_m: float
    is_attached: bool
    embedded_in_slab: bool
    embed_depth_m: float
    overlaps_through_opening: bool
    opening_touches_bottom: bool | None
    opening_width_m: float | None
    opening_height_m: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_id": self.target_id,
            "slab_id": self.slab_id,
            "surface_gap_m": round(self.surface_gap_m, 4),
            "is_attached": self.is_attached,
            "embedded_in_slab": self.embedded_in_slab,
            "embed_depth_m": round(self.embed_depth_m, 4),
            "overlaps_through_opening": self.overlaps_through_opening,
            "opening_touches_bottom": self.opening_touches_bottom,
            "opening_width_m": (
                None if self.opening_width_m is None else round(self.opening_width_m, 4)
            ),
            "opening_height_m": (
                None if self.opening_height_m is None else round(self.opening_height_m, 4)
            ),
        }


ShapeRelation = Literal["congruent", "mirror_congruent", "similar_scaled", "different"]


@dataclass(frozen=True)
class ShapeComparisonFact:
    """Semantic-free geometric shape congruence/similarity comparison between two meshes."""

    part_a: str
    part_b: str
    relation: ShapeRelation
    obb_extents_a_m: tuple[float, float, float]
    obb_extents_b_m: tuple[float, float, float]
    scale_ratio_b_over_a: float
    max_extent_rel_diff: float
    volume_ratio_b_over_a: float
    area_ratio_b_over_a: float
    aligned_surface_err_m: float | None
    is_mirror_only: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_a": self.part_a,
            "part_b": self.part_b,
            "relation": self.relation,
            "obb_extents_a_m": [round(x, 4) for x in self.obb_extents_a_m],
            "obb_extents_b_m": [round(x, 4) for x in self.obb_extents_b_m],
            "scale_ratio_b_over_a": round(self.scale_ratio_b_over_a, 5),
            "max_extent_rel_diff": round(self.max_extent_rel_diff, 5),
            "volume_ratio_b_over_a": round(self.volume_ratio_b_over_a, 5),
            "area_ratio_b_over_a": round(self.area_ratio_b_over_a, 5),
            "aligned_surface_err_m": (
                None if self.aligned_surface_err_m is None else round(self.aligned_surface_err_m, 5)
            ),
            "is_mirror_only": self.is_mirror_only,
        }


def analyze_slab_contact(
    target: RawPart,
    slab: RawPart,
    up_axis: NDArray[np.float64],
    *,
    attach_tol_m: float = 0.08,
) -> SlabContactFact:
    """Pure pairwise semantic-free contact/embedding/opening check between target and slab."""
    up = up_axis / np.linalg.norm(up_axis)
    gap = mesh_surface_distance(
        target.vertices, target.faces, slab.vertices, slab.faces, edge_sample_step=0.1
    )
    axes = _vertical_slab_axes(slab, up)
    if axes is None or gap > attach_tol_m:
        return SlabContactFact(
            target_id=target.part_id,
            slab_id=slab.part_id,
            surface_gap_m=gap,
            is_attached=gap <= attach_tol_m,
            embedded_in_slab=False,
            embed_depth_m=0.0,
            overlaps_through_opening=False,
            opening_touches_bottom=None,
            opening_width_m=None,
            opening_height_m=None,
        )

    origin, t_axis, n_axis = axes
    slab_n = slab.vertices @ n_axis
    part_n = target.vertices @ n_axis
    overlap_n = max(
        0.0,
        min(float(slab_n.max()), float(part_n.max()))
        - max(float(slab_n.min()), float(part_n.min())),
    )
    embedded = overlap_n > 0.02

    openings = detect_slab_through_openings(slab, up)
    part_2d = project_mesh_footprint(target.vertices, target.faces, origin, t_axis, up)
    pt0, ph0, pt1, ph1 = part_2d.bounds if not part_2d.is_empty else (0.0, 0.0, 0.0, 0.0)
    part_box = box(pt0, ph0, pt1, ph1)

    matched_op: SlabOpeningFact | None = None
    best_inter_area = 0.0
    for op in openings:
        op_box = box(op.t_min_m, op.h_min_m, op.t_max_m, op.h_max_m)
        inter_area = float(part_box.intersection(op_box).area)
        if inter_area > best_inter_area:
            best_inter_area = inter_area
            matched_op = op

    part_box_area = max(float(part_box.area), 1e-9)
    behind_opening = matched_op is not None and (
        best_inter_area / min(part_box_area, matched_op.area_m2) > 0.15
    )

    return SlabContactFact(
        target_id=target.part_id,
        slab_id=slab.part_id,
        surface_gap_m=gap,
        is_attached=True,
        embedded_in_slab=embedded,
        embed_depth_m=overlap_n,
        overlaps_through_opening=behind_opening,
        opening_touches_bottom=(
            matched_op.touches_slab_bottom if behind_opening and matched_op else None
        ),
        opening_width_m=matched_op.width_m if behind_opening and matched_op else None,
        opening_height_m=matched_op.height_m if behind_opening and matched_op else None,
    )


def _obb_frame_and_extents(part: RawPart) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Return right-handed (3,3) OBB basis rows sorted by descending extent and extents (3,)."""
    verts = part.vertices
    if len(verts) > 150:
        stride = max(1, len(verts) // 100)
        to_origin, _ = trimesh.bounds.oriented_bounds(verts[::stride])
    else:
        to_origin, _ = trimesh.bounds.oriented_bounds(part.to_trimesh())
    rot = np.asarray(to_origin[:3, :3], dtype=np.float64)
    rot = rot / np.linalg.norm(rot, axis=1, keepdims=True)
    proj = verts @ rot.T
    ext = proj.max(axis=0) - proj.min(axis=0)
    order = np.argsort(-ext)
    basis = rot[order]
    ext_s = ext[order]
    if np.linalg.det(basis) < 0:
        basis[2] = -basis[2]
    return basis, ext_s


def _deterministic_surface_points(part: RawPart) -> NDArray[np.float64]:
    """Deterministic transformation-invariant point set (vertices + face centroids + midpoints)."""
    verts = part.vertices
    faces = part.faces
    if len(faces) == 0:
        return verts
    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    centroids = (v0 + v1 + v2) / 3.0
    m01 = 0.5 * (v0 + v1)
    m12 = 0.5 * (v1 + v2)
    m20 = 0.5 * (v2 + v0)
    all_pts = np.vstack([verts, centroids, m01, m12, m20])
    if len(all_pts) > 1024:
        # Subsample vertices + largest-area face centroids deterministically (order-invariant)
        mesh = part.to_trimesh()
        order = np.argsort(-np.asarray(mesh.area_faces, dtype=np.float64), kind="mergesort")
        top_f = faces[order[: min(300, len(faces))]]
        tc = (verts[top_f[:, 0]] + verts[top_f[:, 1]] + verts[top_f[:, 2]]) / 3.0
        v_stride = max(1, len(verts) // 512)
        all_pts = np.vstack([verts[::v_stride], tc])
    return all_pts


def _principal_frame_and_centroid(
    part: RawPart,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Compute area-weighted centroid and right-handed principal axes (exact under rigid motion)."""
    mesh = part.to_trimesh()
    faces = part.faces
    verts = part.vertices
    if len(faces) == 0:
        cen = verts.mean(axis=0)
        return cen, np.eye(3, dtype=np.float64), np.zeros(3, dtype=np.float64)

    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    fc = (v0 + v1 + v2) / 3.0
    total_area = float(np.sum(areas))
    if total_area <= 1e-12:
        cen = verts.mean(axis=0)
        rel = verts - cen
        cov = (rel.T @ rel) / max(len(verts), 1)
    else:
        w = areas / total_area
        cen = np.sum(fc * w[:, None], axis=0)
        # Exact second moment of triangle mesh surface (invariant under triangulation & motion)
        rel_c = fc - cen
        cov = (rel_c.T * w) @ rel_c
        for corner in (v0, v1, v2):
            rc = corner - cen
            cov += (1.0 / 12.0) * ((rc.T * w) @ rc)

    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(-eigvals)
    vals = eigvals[order]
    basis = eigvecs[:, order].T  # rows are eigenvectors
    if np.linalg.det(basis) < 0:
        basis[2] = -basis[2]

    # If eigenvalues have near-degeneracy (e.g. cube/bar), OBB gives cleaner canonical axes
    if vals[0] > 1e-12 and (
        (vals[0] - vals[1]) / vals[0] < 0.03 or (vals[1] - vals[2]) / vals[0] < 0.03
    ):
        obb_basis, _ = _obb_frame_and_extents(part)
        return cen, obb_basis, vals
    return cen, basis, vals


def compare_mesh_shapes(
    part_a: RawPart,
    part_b: RawPart,
    *,
    rel_tol: float = 0.03,
    surface_tol_ratio: float = 0.025,
) -> ShapeComparisonFact:
    """Compare two anonymous meshes up to rigid rotation/translation/reflection/uniform scale.

    Purely geometric and semantic-free: useful for detecting repeated parts (paired jambs,
    identical chairs/windows/columns) and verifying geometric congruence.
    """
    _, ext_a = _obb_frame_and_extents(part_a)
    _, ext_b = _obb_frame_and_extents(part_b)
    mesh_a = part_a.to_trimesh()
    mesh_b = part_b.to_trimesh()

    vol_a = abs(float(mesh_a.volume)) if mesh_a.is_watertight else 0.0
    vol_b = abs(float(mesh_b.volume)) if mesh_b.is_watertight else 0.0
    area_a = max(float(mesh_a.area), 1e-12)
    area_b = max(float(mesh_b.area), 1e-12)

    scale_ratio = float(np.mean(ext_b / np.maximum(ext_a, 1e-9)))
    norm_a = ext_a / max(float(ext_a[0]), 1e-9)
    norm_b = ext_b / max(float(ext_b[0]), 1e-9)
    max_norm_diff = float(np.max(np.abs(norm_a - norm_b)))
    raw_ext_diff = float(np.max(np.abs(ext_a - ext_b) / np.maximum(ext_a, 1e-6)))

    vol_ratio = (vol_b / vol_a) if vol_a > 1e-12 else (1.0 if vol_b <= 1e-12 else float("inf"))
    area_ratio = area_b / area_a

    # Quick reject if normalized aspect ratios or scaled area disagree
    if max_norm_diff > max(rel_tol * 2.0, 0.06) or (
        abs(area_ratio - scale_ratio**2) / max(scale_ratio**2, 1e-9) > 0.12
    ):
        return ShapeComparisonFact(
            part_a=part_a.part_id,
            part_b=part_b.part_id,
            relation="different",
            obb_extents_a_m=(float(ext_a[0]), float(ext_a[1]), float(ext_a[2])),
            obb_extents_b_m=(float(ext_b[0]), float(ext_b[1]), float(ext_b[2])),
            scale_ratio_b_over_a=scale_ratio,
            max_extent_rel_diff=raw_ext_diff,
            volume_ratio_b_over_a=vol_ratio if np.isfinite(vol_ratio) else -1.0,
            area_ratio_b_over_a=area_ratio,
            aligned_surface_err_m=None,
            is_mirror_only=False,
        )

    # Align surface point sets in exact area-weighted principal frames across 48 signed transforms
    cen_a, basis_a, _ = _principal_frame_and_centroid(part_a)
    cen_b, basis_b, _ = _principal_frame_and_centroid(part_b)
    pts_a_raw = _deterministic_surface_points(part_a)
    pts_b_raw = _deterministic_surface_points(part_b)
    loc_a = (pts_a_raw - cen_a) @ basis_a.T
    loc_b_unscaled = (pts_b_raw - cen_b) @ basis_b.T

    is_unit_scale = raw_ext_diff <= rel_tol
    loc_b = loc_b_unscaled if is_unit_scale else (loc_b_unscaled / max(scale_ratio, 1e-9))
    tree_a = cKDTree(loc_a)

    best_rot_err = float("inf")
    best_mirror_err = float("inf")
    for perm in permutations((0, 1, 2)):
        base_p = loc_b[:, list(perm)]
        p_mat = np.eye(3)[list(perm)]
        for signs in product((-1.0, 1.0), repeat=3):
            s_vec = np.array(signs, dtype=np.float64)
            cand = base_p * s_vec
            det = float(np.linalg.det(p_mat * s_vec[:, None]))
            d_ba, _ = tree_a.query(cand, k=1)
            tree_b = cKDTree(cand)
            d_ab, _ = tree_b.query(loc_a, k=1)
            sym_err = float(max(np.percentile(d_ba, 95), np.percentile(d_ab, 95)))
            if det > 0:
                if sym_err < best_rot_err:
                    best_rot_err = sym_err
            else:
                if sym_err < best_mirror_err:
                    best_mirror_err = sym_err

    char_len = max(float(ext_a[0]), 1e-6)
    tol_m = max(3.0 * LEN_TOL, surface_tol_ratio * char_len)
    best_err = min(best_rot_err, best_mirror_err)
    is_mirror_only = best_mirror_err <= tol_m < best_rot_err

    if best_err > tol_m:
        rel: ShapeRelation = "different"
    elif is_unit_scale:
        rel = "mirror_congruent" if is_mirror_only else "congruent"
    else:
        rel = "similar_scaled"

    return ShapeComparisonFact(
        part_a=part_a.part_id,
        part_b=part_b.part_id,
        relation=rel,
        obb_extents_a_m=(float(ext_a[0]), float(ext_a[1]), float(ext_a[2])),
        obb_extents_b_m=(float(ext_b[0]), float(ext_b[1]), float(ext_b[2])),
        scale_ratio_b_over_a=scale_ratio,
        max_extent_rel_diff=raw_ext_diff,
        volume_ratio_b_over_a=vol_ratio if np.isfinite(vol_ratio) else -1.0,
        area_ratio_b_over_a=area_ratio,
        aligned_surface_err_m=best_err if np.isfinite(best_err) else None,
        is_mirror_only=is_mirror_only,
    )


def analyze_wall_attachment(
    part: RawPart,
    vertical_slabs: list[RawPart],
    up_axis: NDArray[np.float64],
    *,
    attach_tol_m: float = 0.08,
) -> WallAttachmentFact:
    """Find closest vertical slab contact for part by delegating to pure analyze_slab_contact."""
    best_contact: SlabContactFact | None = None
    for slab in vertical_slabs:
        if slab.part_id == part.part_id:
            continue
        if aabb_distance_lower_bound(part.vertices, slab.vertices) > attach_tol_m + 0.15:
            continue
        c = analyze_slab_contact(part, slab, up_axis, attach_tol_m=attach_tol_m)
        if best_contact is None or c.surface_gap_m < best_contact.surface_gap_m:
            best_contact = c

    if best_contact is None or not best_contact.is_attached:
        return WallAttachmentFact(
            part_id=part.part_id,
            host_slab_id=None,
            surface_gap_m=None if best_contact is None else best_contact.surface_gap_m,
            embedded_in_slab=False,
            behind_through_opening=False,
            opening_touches_bottom=None,
            opening_width_m=None,
            opening_height_m=None,
        )

    return WallAttachmentFact(
        part_id=part.part_id,
        host_slab_id=best_contact.slab_id,
        surface_gap_m=best_contact.surface_gap_m,
        embedded_in_slab=best_contact.embedded_in_slab,
        behind_through_opening=best_contact.overlaps_through_opening,
        opening_touches_bottom=best_contact.opening_touches_bottom,
        opening_width_m=best_contact.opening_width_m,
        opening_height_m=best_contact.opening_height_m,
    )


def extract_relations(
    scene: RawScene,
    groups: tuple[PartGroup, ...],
    up_axis: NDArray[np.float64],
    *,
    touch_tol_m: float = 0.015,
    max_record_gap_m: float = 0.25,
) -> tuple[RelationCandidate, ...]:
    """Extract close-proximity and vertical-support relation candidates within each group."""
    part_map = {p.part_id: p for p in scene.parts}
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    relations: list[RelationCandidate] = []
    for g in groups:
        pids = g.part_ids
        projs = {pid: (part_map[pid].vertices @ up) for pid in pids}
        mins = {pid: float(projs[pid].min()) for pid in pids}
        maxs = {pid: float(projs[pid].max()) for pid in pids}

        for i in range(len(pids)):
            for j in range(i + 1, len(pids)):
                pa_id, pb_id = pids[i], pids[j]
                pa, pb = part_map[pa_id], part_map[pb_id]
                if aabb_distance_lower_bound(pa.vertices, pb.vertices) > max_record_gap_m:
                    continue
                gap = mesh_surface_distance(
                    pa.vertices, pa.faces, pb.vertices, pb.faces, edge_sample_step=0.1
                )
                if gap > max_record_gap_m:
                    continue
                touching = gap <= touch_tol_m
                a_on_b = touching and abs(mins[pa_id] - maxs[pb_id]) <= touch_tol_m
                b_on_a = touching and abs(mins[pb_id] - maxs[pa_id]) <= touch_tol_m
                relations.append(
                    RelationCandidate(
                        part_a=pa_id,
                        part_b=pb_id,
                        group_id=g.group_id,
                        surface_gap_m=gap,
                        touching=touching,
                        a_resting_on_b=a_on_b,
                        b_resting_on_a=b_on_a,
                    )
                )
    return tuple(relations)
