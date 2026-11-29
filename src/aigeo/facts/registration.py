"""General-purpose polynomial-time rigid feature registration and contact topology classifier.

Pure geometry layer (strictly imports only ``aigeo.io`` and ``aigeo.kernel``):
- Generalized protruding-pin and recessed-socket 2D/3D feature extraction (any N >= 1).
- Polynomial-time anchor-pair distance-invariant hashing & pruning solver (no O(N!) search)
  with global N-point 2D Kabsch refinement, exact Shapely 2D containment, and optional
  manifold3d 3D boolean non-penetration verification.
- Exact 3D contact topology classification (solid_overlap, face_contact,
  edge_or_point_contact, separated).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import trimesh
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from aigeo.io import RawPart
from aigeo.kernel import (
    AREA_EPS,
    LEN_TOL,
    NORMAL_DOT_TOL,
    VOL_EPS,
    aabb_distance_lower_bound,
    mesh_surface_distance,
    solid_intersection_volume_m3,
)
from aigeo.kernel.tol import ANG_TOL_RAD, SURFACE_CONTACT_EPS_M

COPLANAR_NORMAL_DOT: float = math.cos(ANG_TOL_RAD)

ContactTopologyType = Literal[
    "solid_overlap",
    "face_contact",
    "edge_or_point_contact",
    "separated",
]


# ---------------------------------------------------------------------------
# Feature & Registration Data Structures
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FeaturePoly2D:
    """2D cross-section descriptor for a single protruding pin or recessed socket."""

    label: str
    polygon: Polygon
    centroid_uv: tuple[float, float]
    area_m2: float
    perimeter_m: float
    mrr_short_m: float
    mrr_long_m: float
    circularity: float
    depth_or_length_m: float
    bottom_h_m: float
    top_h_m: float

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary of this 2D feature."""
        return {
            "label": self.label,
            "centroid_uv_m": [round(self.centroid_uv[0], 6), round(self.centroid_uv[1], 6)],
            "area_m2": round(self.area_m2, 6),
            "perimeter_m": round(self.perimeter_m, 6),
            "mrr_dims_m": [round(self.mrr_short_m, 6), round(self.mrr_long_m, 6)],
            "circularity": round(self.circularity, 6),
            "depth_or_length_m": round(self.depth_or_length_m, 6),
            "bottom_h_m": round(self.bottom_h_m, 6),
            "top_h_m": round(self.top_h_m, 6),
        }


@dataclass(frozen=True)
class RecessedHostFeatures:
    """Extracted host bearing platform and M >= 1 interior recessed sockets."""

    part_id: str
    min_h_m: float
    top_h_m: float
    top_surface_area_m2: float
    outer_polygon: Polygon
    center_uv: tuple[float, float]
    slice_h_m: float
    sockets: tuple[FeaturePoly2D, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary of host platform and recessed sockets."""
        return {
            "part_id": self.part_id,
            "min_h_m": round(self.min_h_m, 6),
            "top_h_m": round(self.top_h_m, 6),
            "top_surface_area_m2": round(self.top_surface_area_m2, 6),
            "center_uv_m": [round(self.center_uv[0], 6), round(self.center_uv[1], 6)],
            "slice_h_m": round(self.slice_h_m, 6),
            "socket_count": len(self.sockets),
            "sockets": [s.to_dict() for s in self.sockets],
        }


@dataclass(frozen=True)
class ProtrudingPartFeatures:
    """Extracted moving-part bearing surface, centerline axis, and N >= 1 protruding pins."""

    part_id: str
    min_h_m: float
    max_h_m: float
    bearing_h_m: float
    bearing_surface_area_m2: float
    axis_uv: tuple[float, float]
    pivot_world_m: tuple[float, float, float]
    slice_h_m: float
    pins: tuple[FeaturePoly2D, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary of moving part and protruding pins."""
        return {
            "part_id": self.part_id,
            "min_h_m": round(self.min_h_m, 6),
            "max_h_m": round(self.max_h_m, 6),
            "bearing_h_m": round(self.bearing_h_m, 6),
            "bearing_surface_area_m2": round(self.bearing_surface_area_m2, 6),
            "axis_uv_m": [round(self.axis_uv[0], 6), round(self.axis_uv[1], 6)],
            "pivot_world_m": [round(x, 6) for x in self.pivot_world_m],
            "slice_h_m": round(self.slice_h_m, 6),
            "pin_count": len(self.pins),
            "pins": [p.to_dict() for p in self.pins],
        }


@dataclass(frozen=True)
class RegistrationCandidate:
    """Evaluation record for one candidate pin-to-socket rigid assignment."""

    perm: tuple[int, ...]
    theta_deg: float
    t_uv: tuple[float, float]
    centroid_rms_m: float
    all_pins_inside: bool
    all_depths_ok: bool
    radial_clearances_m: tuple[float, ...]
    tip_bottom_clearances_m: tuple[float, ...]
    intersection_vol_m3: float | None
    collision_free: bool
    valid: bool

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary of this registration candidate."""
        return {
            "perm": list(self.perm),
            "theta_deg": round(self.theta_deg, 6),
            "t_uv": [round(self.t_uv[0], 6), round(self.t_uv[1], 6)],
            "centroid_rms_m": round(self.centroid_rms_m, 6),
            "all_pins_inside": self.all_pins_inside,
            "all_depths_ok": self.all_depths_ok,
            "radial_clearances_m": [round(x, 6) for x in self.radial_clearances_m],
            "tip_bottom_clearances_m": [round(x, 6) for x in self.tip_bottom_clearances_m],
            "intersection_vol_m3": (
                None if self.intersection_vol_m3 is None else round(self.intersection_vol_m3, 9)
            ),
            "collision_free": self.collision_free,
            "valid": self.valid,
        }


@dataclass(frozen=True)
class RegistrationResult:
    """Result of polynomial-time N-pin to M-socket rigid registration."""

    feasible: bool
    failure_reason: str | None
    algorithm: str = "polynomial_anchor_pruning"
    n_pins: int = 0
    n_sockets: int = 0
    unary_compat_counts: tuple[int, ...] = ()
    anchor_pairs_tested: int = 0
    distance_pruned: int = 0
    propagation_rejected: int = 0
    unique_assignments_evaluated: int = 0
    valid_count: int = 0
    selected: RegistrationCandidate | None = None
    all_candidates: tuple[RegistrationCandidate, ...] = ()
    pivot_world_m: NDArray[np.float64] | None = None
    rotation_axis: NDArray[np.float64] | None = None
    yaw_angle_deg: float | None = None
    horizontal_translation_m: NDArray[np.float64] | None = None
    horizontal_distance_m: float | None = None
    safety_lift_m: float | None = None
    vertical_descent_m: float | None = None
    pin_socket_pairs: tuple[dict[str, Any], ...] = ()
    moving_features: ProtrudingPartFeatures | None = None
    fixed_features: RecessedHostFeatures | None = None
    diagnostics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary of registration outcome and pruning statistics."""
        sel = self.selected
        return {
            "feasible": self.feasible,
            "failure_reason": self.failure_reason,
            "algorithm": self.algorithm,
            "n_pins": self.n_pins,
            "n_sockets": self.n_sockets,
            "unary_compat_counts": list(self.unary_compat_counts),
            "anchor_pairs_tested": self.anchor_pairs_tested,
            "distance_pruned": self.distance_pruned,
            "propagation_rejected": self.propagation_rejected,
            "unique_assignments_evaluated": self.unique_assignments_evaluated,
            "valid_count": self.valid_count,
            "selected": None if sel is None else sel.to_dict(),
            "pivot_world_m": (
                None
                if self.pivot_world_m is None
                else [round(float(x), 6) for x in self.pivot_world_m]
            ),
            "rotation_axis": (
                None
                if self.rotation_axis is None
                else [round(float(x), 6) for x in self.rotation_axis]
            ),
            "yaw_angle_deg": None if self.yaw_angle_deg is None else round(self.yaw_angle_deg, 6),
            "horizontal_translation_m": (
                None
                if self.horizontal_translation_m is None
                else [round(float(x), 6) for x in self.horizontal_translation_m]
            ),
            "horizontal_distance_m": (
                None
                if self.horizontal_distance_m is None
                else round(self.horizontal_distance_m, 6)
            ),
            "safety_lift_m": None if self.safety_lift_m is None else round(self.safety_lift_m, 6),
            "vertical_descent_m": (
                None if self.vertical_descent_m is None else round(self.vertical_descent_m, 6)
            ),
            "centroid_rms_m": None if sel is None else round(sel.centroid_rms_m, 6),
            "min_radial_clearance_m": (
                None
                if sel is None or not sel.radial_clearances_m
                else round(min(sel.radial_clearances_m), 6)
            ),
            "min_tip_bottom_clearance_m": (
                None
                if sel is None or not sel.tip_bottom_clearances_m
                else round(min(sel.tip_bottom_clearances_m), 6)
            ),
            "docked_intersection_vol_m3": (
                None
                if sel is None or sel.intersection_vol_m3 is None
                else round(sel.intersection_vol_m3, 9)
            ),
            "pin_socket_pairs": list(self.pin_socket_pairs),
            "all_candidates": [c.to_dict() for c in self.all_candidates],
            "moving_features": (
                None if self.moving_features is None else self.moving_features.to_dict()
            ),
            "fixed_features": (
                None if self.fixed_features is None else self.fixed_features.to_dict()
            ),
            "diagnostics": dict(self.diagnostics),
        }


# ---------------------------------------------------------------------------
# Pure-Geometry Frame, Slicing, and Feature Helpers
# ---------------------------------------------------------------------------


def _horizontal_basis(
    up_axis: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Build deterministic right-handed orthonormal frame (e1, e2, up) with e1 x e2 = up."""
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)
    ref = np.array([1.0, 0.0, 0.0]) if abs(float(up[0])) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(ref, up)
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(up, e1)
    e2 = e2 / np.linalg.norm(e2)
    return e1, e2, up


def _normalize_angle_deg(angle_deg: float) -> float:
    """Wrap angle in degrees to (-180, 180]."""
    wrapped = (angle_deg + 180.0) % 360.0 - 180.0
    if wrapped <= -180.0:
        wrapped += 360.0
    return float(wrapped)


def _rot2d(theta_rad: float) -> NDArray[np.float64]:
    """Return 2x2 counter-clockwise rotation matrix for angle theta_rad."""
    c = math.cos(theta_rad)
    s = math.sin(theta_rad)
    return np.array([[c, -s], [s, c]], dtype=np.float64)


def _cluster_horizontal_faces(
    part: RawPart,
    up: NDArray[np.float64],
    direction: int,
    *,
    elev_tol_m: float = 1e-3,
) -> list[tuple[float, float, int]]:
    """Cluster horizontal faces aligned with +up (direction>0) or -up (direction<0).

    Returns list of (area_weighted_elevation_m, total_area_m2, face_count) sorted by elevation.
    """
    mesh = part.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    centers_h = np.asarray(mesh.triangles_center, dtype=np.float64) @ up
    dots = normals @ up

    if direction > 0:
        mask = (dots >= NORMAL_DOT_TOL) & (areas > AREA_EPS)
    else:
        mask = (dots <= -NORMAL_DOT_TOL) & (areas > AREA_EPS)

    idx = np.nonzero(mask)[0]
    if len(idx) == 0:
        return []

    order = idx[np.argsort(centers_h[idx])]
    clusters: list[tuple[float, float, int]] = []
    cur_h_sum = 0.0
    cur_a_sum = 0.0
    cur_count = 0
    cur_ref_h: float | None = None

    for fi in order:
        h = float(centers_h[fi])
        a = float(areas[fi])
        if cur_ref_h is None or abs(h - cur_ref_h) <= elev_tol_m:
            cur_h_sum += h * a
            cur_a_sum += a
            cur_count += 1
            cur_ref_h = cur_h_sum / cur_a_sum
        else:
            clusters.append((cur_h_sum / cur_a_sum, cur_a_sum, cur_count))
            cur_h_sum = h * a
            cur_a_sum = a
            cur_count = 1
            cur_ref_h = h

    if cur_count > 0:
        clusters.append((cur_h_sum / cur_a_sum, cur_a_sum, cur_count))
    return clusters


def _horizontal_slice_polygons(
    part: RawPart,
    up: NDArray[np.float64],
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    h_abs_m: float,
) -> list[Polygon]:
    """Slice a triangle mesh with horizontal plane dot(p, up) == h_abs_m into 2D polygons."""
    mesh = part.to_trimesh()
    origin = h_abs_m * up
    lines = trimesh.intersections.mesh_plane(mesh, plane_normal=up, plane_origin=origin)
    if lines is None or len(lines) == 0:
        return []

    rel = lines - origin[None, None, :]
    pts2 = np.round(np.stack([rel @ e1, rel @ e2], axis=-1), 9)
    segs = [
        LineString([tuple(seg[0]), tuple(seg[1])])
        for seg in pts2
        if not np.allclose(seg[0], seg[1], atol=1e-9)
    ]
    if not segs:
        return []

    polys: list[Polygon] = []
    for p in polygonize(segs):
        if isinstance(p, Polygon) and p.is_valid and p.area > 1e-6:
            polys.append(p)
    return polys


def _mrr_dims(poly: Polygon) -> tuple[float, float]:
    """Return (short_side_m, long_side_m) of minimum rotated bounding rectangle."""
    rect = poly.minimum_rotated_rectangle
    if not isinstance(rect, Polygon):
        minx, miny, maxx, maxy = poly.bounds
        dims = sorted([maxx - minx, maxy - miny])
        return float(dims[0]), float(dims[1])
    coords = np.asarray(rect.exterior.coords[:-1], dtype=np.float64)
    if len(coords) < 4:
        minx, miny, maxx, maxy = poly.bounds
        dims = sorted([maxx - minx, maxy - miny])
        return float(dims[0]), float(dims[1])
    edges = sorted(
        float(np.linalg.norm(coords[(i + 1) % len(coords)] - coords[i]))
        for i in range(len(coords))
    )
    return float(edges[0]), float(edges[-1])


def _mrr_principal_angle_rad(poly: Polygon) -> float:
    """Return orientation angle (radians) of the longest edge of poly's minimum rotated rect."""
    rect = poly.minimum_rotated_rectangle
    if not isinstance(rect, Polygon):
        return 0.0
    coords = np.asarray(rect.exterior.coords[:-1], dtype=np.float64)
    if len(coords) < 4:
        return 0.0
    best_len = -1.0
    best_vec = np.array([1.0, 0.0], dtype=np.float64)
    for i in range(len(coords)):
        vec = coords[(i + 1) % len(coords)] - coords[i]
        length = float(np.linalg.norm(vec))
        if length > best_len:
            best_len = length
            best_vec = vec
    return math.atan2(float(best_vec[1]), float(best_vec[0]))


def _build_feature_poly(
    label: str,
    poly: Polygon,
    bottom_h_m: float,
    top_h_m: float,
) -> FeaturePoly2D:
    area = float(poly.area)
    perim = float(poly.length)
    short_m, long_m = _mrr_dims(poly)
    circ = (4.0 * math.pi * area / (perim * perim)) if perim > 1e-9 else 0.0
    return FeaturePoly2D(
        label=label,
        polygon=poly,
        centroid_uv=(float(poly.centroid.x), float(poly.centroid.y)),
        area_m2=area,
        perimeter_m=perim,
        mrr_short_m=short_m,
        mrr_long_m=long_m,
        circularity=circ,
        depth_or_length_m=float(top_h_m - bottom_h_m),
        bottom_h_m=float(bottom_h_m),
        top_h_m=float(top_h_m),
    )


def _face_elevation_inside_polygon(
    part: RawPart,
    up: NDArray[np.float64],
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    poly: Polygon,
    direction: int,
    h_lo: float,
    h_hi: float,
) -> float | None:
    """Area-weighted elevation of horizontal faces in [h_lo, h_hi] whose centroids lie in poly."""
    mesh = part.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    centers = np.asarray(mesh.triangles_center, dtype=np.float64)
    centers_h = centers @ up
    dots = normals @ up

    if direction > 0:
        mask = (dots >= NORMAL_DOT_TOL) & (areas > AREA_EPS)
    else:
        mask = (dots <= -NORMAL_DOT_TOL) & (areas > AREA_EPS)
    mask &= (centers_h >= h_lo) & (centers_h <= h_hi)
    idx = np.nonzero(mask)[0]
    if len(idx) == 0:
        return None

    buf_poly = poly.buffer(2e-3)
    h_sum = 0.0
    a_sum = 0.0
    for fi in idx:
        c = centers[fi]
        pt2 = Point(float(c @ e1), float(c @ e2))
        if buf_poly.contains(pt2):
            a = float(areas[fi])
            h_sum += float(centers_h[fi]) * a
            a_sum += a
    if a_sum <= AREA_EPS:
        return None
    return h_sum / a_sum


# ---------------------------------------------------------------------------
# Generalized Feature Extraction (any N >= 1)
# ---------------------------------------------------------------------------


def extract_recessed_features(
    part: RawPart,
    up_axis: NDArray[np.float64],
) -> RecessedHostFeatures | None:
    """Extract host top bearing platform and M >= 1 interior recessed sockets from geometry."""
    e1, e2, up = _horizontal_basis(up_axis)
    proj = part.vertices @ up
    min_h = float(proj.min())
    max_h = float(proj.max())
    height_span = max_h - min_h
    if height_span < 0.02:
        return None

    up_clusters = _cluster_horizontal_faces(part, up, direction=+1)
    if not up_clusters:
        return None

    top_cands = [c for c in up_clusters if abs(c[0] - max_h) <= 0.05]
    if not top_cands:
        return None
    top_h, top_area, _ = max(top_cands, key=lambda c: c[1])
    if top_area <= AREA_EPS:
        return None

    # Scan candidate slice depths below top_h; pick the slice finding the most recessed sockets
    # (ties broken by the earlier preferred offset so standard mid-depth slices are favored).
    raw_offsets = [
        0.05,
        0.02,
        0.01,
        0.005,
        0.10,
        0.15,
        0.20,
        0.15 * height_span,
        0.08 * height_span,
    ]
    candidate_offsets: list[float] = []
    for off in raw_offsets:
        if 1e-3 < off < height_span - 1e-3 and not any(
            abs(off - existing) < 1e-4 for existing in candidate_offsets
        ):
            candidate_offsets.append(off)

    best_outer: Polygon | None = None
    best_items: list[tuple[Polygon, float]] = []
    best_slice_h = top_h - 0.05

    for off in candidate_offsets:
        h_slice = top_h - off
        polys = _horizontal_slice_polygons(part, up, e1, e2, h_slice)
        if not polys:
            continue
        outer = max(polys, key=lambda p: p.area)
        outer_hull = Polygon(outer.exterior)

        raw_holes = [
            p
            for p in polys
            if p is not outer
            and outer_hull.contains(p.centroid)
            and p.area < 0.80 * outer_hull.area
        ]
        # Keep only top-level interior holes (not nested inside another hole)
        raw_holes = [
            h
            for h in raw_holes
            if not any(
                other is not h and Polygon(other.exterior).contains(h.centroid)
                for other in raw_holes
            )
        ]
        if not raw_holes and outer.interiors:
            raw_holes = [Polygon(ring) for ring in outer.interiors if Polygon(ring).area > 1e-6]
        if not raw_holes:
            continue

        verified: list[tuple[Polygon, float]] = []
        for hp in raw_holes:
            floor_h = _face_elevation_inside_polygon(
                part,
                up,
                e1,
                e2,
                hp,
                direction=+1,
                h_lo=min_h + 1e-3,
                h_hi=min(h_slice, top_h - 2e-3),
            )
            if floor_h is not None and (top_h - floor_h) > 2e-3:
                verified.append((hp, floor_h))

        if len(verified) > len(best_items):
            best_outer = outer_hull
            best_items = verified
            best_slice_h = h_slice

    if best_outer is None or not best_items:
        return None

    best_items.sort(
        key=lambda item: (
            -round(item[0].area, 6),
            -round(_mrr_dims(item[0])[1], 6),
            -round(item[0].length, 6),
            -round(item[0].centroid.x, 4),
            -round(item[0].centroid.y, 4),
        )
    )
    sockets = tuple(
        _build_feature_poly(f"socket_{i}", hp, floor_h, top_h)
        for i, (hp, floor_h) in enumerate(best_items, start=1)
    )
    return RecessedHostFeatures(
        part_id=part.part_id,
        min_h_m=min_h,
        top_h_m=top_h,
        top_surface_area_m2=top_area,
        outer_polygon=best_outer,
        center_uv=(float(best_outer.centroid.x), float(best_outer.centroid.y)),
        slice_h_m=best_slice_h,
        sockets=sockets,
    )


def extract_protruding_features(
    part: RawPart,
    up_axis: NDArray[np.float64],
) -> ProtrudingPartFeatures | None:
    """Extract moving-part bearing surface, axis, and N >= 1 downward protruding pins."""
    e1, e2, up = _horizontal_basis(up_axis)
    proj = part.vertices @ up
    min_h = float(proj.min())
    max_h = float(proj.max())
    height_span = max_h - min_h
    if height_span < 0.02:
        return None

    down_clusters = _cluster_horizontal_faces(part, up, direction=-1)
    if not down_clusters:
        return None

    bearing_cands = [c for c in down_clusters if c[0] > min_h + 5e-3 and c[0] < max_h - 5e-3]
    if not bearing_cands:
        return None
    bearing_h, bearing_area, _ = max(bearing_cands, key=lambda c: c[1])
    if bearing_area <= AREA_EPS:
        return None

    pin_zone_h = bearing_h - min_h
    body_h = max_h - bearing_h
    if pin_zone_h < 5e-3 or body_h < 5e-3:
        return None

    # Scan fractions across pin zone; pick slice intersecting the most outer pin polygons
    # (preferring 0.50 on ties for robustness away from chamfers/roots).
    best_pins: list[Polygon] = []
    best_slice_h = min_h + 0.5 * pin_zone_h

    for frac in (0.50, 0.75, 0.85, 0.90, 0.95, 0.35, 0.65, 0.25):
        h_slice = min_h + frac * pin_zone_h
        polys = _horizontal_slice_polygons(part, up, e1, e2, h_slice)
        if not polys:
            continue
        outer_only = [
            p
            for p in polys
            if not any(
                other is not p and Polygon(other.exterior).contains(p.centroid)
                for other in polys
            )
        ]
        if len(outer_only) > len(best_pins):
            best_pins = outer_only
            best_slice_h = h_slice

    if not best_pins:
        return None

    pin_items: list[tuple[Polygon, float]] = []
    for pp in best_pins:
        tip_h = _face_elevation_inside_polygon(
            part,
            up,
            e1,
            e2,
            pp,
            direction=-1,
            h_lo=min_h - 1e-3,
            h_hi=min(best_slice_h + 1e-4, bearing_h - 2e-3),
        )
        if tip_h is None:
            tip_h = min_h
        pin_items.append((pp, tip_h))

    pin_items.sort(
        key=lambda item: (
            -round(item[0].area, 6),
            -round(_mrr_dims(item[0])[1], 6),
            -round(item[0].length, 6),
            -round(item[0].centroid.x, 4),
            -round(item[0].centroid.y, 4),
        )
    )
    pins = tuple(
        _build_feature_poly(f"pin_{i}", pp, tip_h, bearing_h)
        for i, (pp, tip_h) in enumerate(pin_items, start=1)
    )

    # Determine horizontal centerline axis from mid-body cross-section polygon centroid
    axis_uv: tuple[float, float] | None = None
    for body_frac in (0.50, 0.40, 0.60, 0.30):
        h_body = bearing_h + body_frac * body_h
        b_polys = _horizontal_slice_polygons(part, up, e1, e2, h_body)
        if b_polys:
            main_b = max(b_polys, key=lambda p: p.area)
            axis_uv = (float(main_b.centroid.x), float(main_b.centroid.y))
            break
    if axis_uv is None:
        c = part.vertices.mean(axis=0)
        axis_uv = (float(c @ e1), float(c @ e2))

    pivot_world = axis_uv[0] * e1 + axis_uv[1] * e2 + bearing_h * up
    return ProtrudingPartFeatures(
        part_id=part.part_id,
        min_h_m=min_h,
        max_h_m=max_h,
        bearing_h_m=bearing_h,
        bearing_surface_area_m2=bearing_area,
        axis_uv=axis_uv,
        pivot_world_m=(float(pivot_world[0]), float(pivot_world[1]), float(pivot_world[2])),
        slice_h_m=best_slice_h,
        pins=pins,
    )


# ---------------------------------------------------------------------------
# 2D Kabsch Alignment & 3D Rigid Transform Helpers
# ---------------------------------------------------------------------------


def _kabsch_2d(
    src_pts: NDArray[np.float64],
    dst_pts: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
    """Compute exact 2D proper rigid transform (R, t, theta_deg) minimizing ||R*p + t - q||^2."""
    p_mean = src_pts.mean(axis=0)
    q_mean = dst_pts.mean(axis=0)
    p0 = src_pts - p_mean
    q0 = dst_pts - q_mean
    cov = p0.T @ q0
    u_mat, _s_vals, vt_mat = np.linalg.svd(cov)
    rot = vt_mat.T @ u_mat.T
    if float(np.linalg.det(rot)) < 0.0:
        vt_fixed = vt_mat.copy()
        vt_fixed[-1, :] *= -1.0
        rot = vt_fixed.T @ u_mat.T
    theta_deg = _normalize_angle_deg(math.degrees(math.atan2(float(rot[1, 0]), float(rot[0, 0]))))
    t_vec = q_mean - rot @ p_mean
    return rot, t_vec, theta_deg


def _apply_rigid_part_transform(
    part: RawPart,
    pivot: NDArray[np.float64],
    up: NDArray[np.float64],
    yaw_angle_deg: float,
    translation_world: NDArray[np.float64],
) -> RawPart:
    """Rigidly rotate part around (pivot, up) by yaw_angle_deg (right-hand rule), then translate."""
    ax = np.asarray(up, dtype=np.float64)
    ax = ax / np.linalg.norm(ax)
    piv = np.asarray(pivot, dtype=np.float64)
    rot = Rotation.from_rotvec(np.deg2rad(yaw_angle_deg) * ax).as_matrix()
    new_verts = np.array(
        (part.vertices - piv[None, :]) @ rot.T + piv[None, :] + translation_world[None, :],
        dtype=np.float64,
    )
    new_verts.setflags(write=False)
    return RawPart(part_id=part.part_id, vertices=new_verts, faces=part.faces)


def _evaluate_candidate(
    *,
    perm: tuple[int, ...],
    rot2: NDArray[np.float64],
    t_uv: NDArray[np.float64],
    theta_deg: float,
    rms: float,
    pins: tuple[FeaturePoly2D, ...],
    sockets: tuple[FeaturePoly2D, ...],
    moving_part: RawPart,
    fixed_part: RawPart,
    pivot_world: NDArray[np.float64],
    pivot_uv: NDArray[np.float64],
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    up: NDArray[np.float64],
    safety_lift_m: float,
    vertical_descent_m: float,
    verify_3d: bool,
) -> tuple[RegistrationCandidate, NDArray[np.float64]]:
    """Stage 3 verification: exact 2D polygon containment, depth fit, and 3D boolean check."""
    all_inside = True
    all_depths_ok = True
    radial_clears: list[float] = []
    tip_clears: list[float] = []

    for i, sock_idx in enumerate(perm):
        pin = pins[i]
        sock = sockets[sock_idx]
        coords = np.asarray(pin.polygon.exterior.coords, dtype=np.float64)
        coords_tr = (coords @ rot2.T) + t_uv
        pin_tr = Polygon(coords_tr)
        if not pin_tr.is_valid:
            pin_tr = pin_tr.buffer(0.0)
        outside = pin_tr.difference(sock.polygon)
        if outside.is_empty or float(outside.area) <= AREA_EPS:
            radial_clears.append(float(pin_tr.distance(sock.polygon.boundary)))
        else:
            all_inside = False
            radial_clears.append(-float(math.sqrt(outside.area)))

        tip_clr = sock.depth_or_length_m - pin.depth_or_length_m
        tip_clears.append(float(tip_clr))
        if tip_clr < -LEN_TOL:
            all_depths_ok = False

    disp_uv = (rot2 @ pivot_uv + t_uv) - pivot_uv
    horiz_world = float(disp_uv[0]) * e1 + float(disp_uv[1]) * e2

    inter_vol: float | None
    if verify_3d:
        if all_inside and all_depths_ok:
            total_world_t = horiz_world + (safety_lift_m - vertical_descent_m) * up
            docked_cand = _apply_rigid_part_transform(
                moving_part, pivot_world, up, theta_deg, total_world_t
            )
            inter_vol, _method = solid_intersection_volume_m3(
                docked_cand.vertices,
                docked_cand.faces,
                fixed_part.vertices,
                fixed_part.faces,
            )
            collision_free = inter_vol <= VOL_EPS
        else:
            inter_vol = None
            collision_free = False
    else:
        inter_vol = 0.0
        collision_free = True

    is_valid = all_inside and all_depths_ok and collision_free
    cand = RegistrationCandidate(
        perm=perm,
        theta_deg=theta_deg,
        t_uv=(float(t_uv[0]), float(t_uv[1])),
        centroid_rms_m=rms,
        all_pins_inside=all_inside,
        all_depths_ok=all_depths_ok,
        radial_clearances_m=tuple(radial_clears),
        tip_bottom_clearances_m=tuple(tip_clears),
        intersection_vol_m3=inter_vol,
        collision_free=collision_free,
        valid=is_valid,
    )
    return cand, horiz_world


# ---------------------------------------------------------------------------
# Polynomial-Time Anchor-Pair Registration Solver
# ---------------------------------------------------------------------------


def solve_feature_registration(
    moving_part: RawPart,
    fixed_part: RawPart,
    up_axis: NDArray[np.float64],
    *,
    dist_tol_m: float = 0.05,
    size_tol_m: float = 0.005,
    verify_3d: bool = True,
) -> RegistrationResult:
    """Solve rigid N-pin to M-socket registration in polynomial time via anchor-pair pruning.

    Stages:
      0. Cardinality & unary compatibility matrix — O(N * M).
      1. Anchor-pair distance-invariant pruning — O(M^2) (or O(M) for N == 1).
      2. Transform propagation & global N-point 2D Kabsch refinement — O(N * M) per anchor.
      3. Exact Shapely 2D polygon containment + optional manifold3d 3D non-penetration check.
    """
    e1, e2, up = _horizontal_basis(up_axis)

    moving_feat = extract_protruding_features(moving_part, up)
    fixed_feat = extract_recessed_features(fixed_part, up)
    if moving_feat is None:
        return RegistrationResult(
            feasible=False,
            failure_reason="no_protruding_features",
            rotation_axis=up,
            moving_features=None,
            fixed_features=fixed_feat,
        )
    if fixed_feat is None:
        return RegistrationResult(
            feasible=False,
            failure_reason="no_recessed_features",
            n_pins=len(moving_feat.pins),
            pivot_world_m=np.asarray(moving_feat.pivot_world_m, dtype=np.float64),
            rotation_axis=up,
            moving_features=moving_feat,
            fixed_features=None,
        )

    pins = moving_feat.pins
    sockets = fixed_feat.sockets
    n_pins = len(pins)
    n_sockets = len(sockets)
    pivot_world = np.asarray(moving_feat.pivot_world_m, dtype=np.float64)
    pivot_uv = np.asarray(moving_feat.axis_uv, dtype=np.float64)

    # ---- Stage 0: Cardinality & Unary Compatibility, O(N * M) ----
    if n_sockets < n_pins:
        return RegistrationResult(
            feasible=False,
            failure_reason="insufficient_target_features",
            n_pins=n_pins,
            n_sockets=n_sockets,
            pivot_world_m=pivot_world,
            rotation_axis=up,
            moving_features=moving_feat,
            fixed_features=fixed_feat,
            diagnostics={"n_pins": n_pins, "n_sockets": n_sockets},
        )

    compat: list[list[int]] = []
    for pin in pins:
        row: list[int] = []
        for j, sock in enumerate(sockets):
            if (
                pin.depth_or_length_m <= sock.depth_or_length_m + size_tol_m
                and pin.area_m2 <= sock.area_m2 + 1e-4
                and pin.mrr_short_m <= sock.mrr_short_m + size_tol_m
                and pin.mrr_long_m <= sock.mrr_long_m + size_tol_m
            ):
                row.append(j)
        compat.append(row)

    unary_counts = tuple(len(c) for c in compat)
    for i, row in enumerate(compat):
        if not row:
            offending = pins[i]
            return RegistrationResult(
                feasible=False,
                failure_reason=f"no_compatible_socket_for_{offending.label}",
                n_pins=n_pins,
                n_sockets=n_sockets,
                unary_compat_counts=unary_counts,
                pivot_world_m=pivot_world,
                rotation_axis=up,
                moving_features=moving_feat,
                fixed_features=fixed_feat,
                diagnostics={
                    "offending_pin": offending.to_dict(),
                    "max_socket_depth_m": round(max(s.depth_or_length_m for s in sockets), 6),
                    "max_socket_area_m2": round(max(s.area_m2 for s in sockets), 6),
                    "max_socket_mrr_short_m": round(max(s.mrr_short_m for s in sockets), 6),
                    "max_socket_mrr_long_m": round(max(s.mrr_long_m for s in sockets), 6),
                },
            )

    # Precompute vertical clearance / descent profile
    safety_lift_m = (
        max(0.0, (fixed_feat.top_h_m + 0.20) - moving_feat.min_h_m)
        if moving_feat.min_h_m <= fixed_feat.top_h_m + 0.01
        else 0.0
    )
    phase1_bearing_h = moving_feat.bearing_h_m + safety_lift_m
    vertical_descent_m = phase1_bearing_h - fixed_feat.top_h_m

    pin_pts = np.array([p.centroid_uv for p in pins], dtype=np.float64)
    sock_pts = np.array([s.centroid_uv for s in sockets], dtype=np.float64)

    anchor_pairs_tested = 0
    distance_pruned = 0
    propagation_rejected = 0
    candidates: list[RegistrationCandidate] = []
    horiz_by_cand: list[NDArray[np.float64]] = []

    # ---- Stage 1 & 2 ----
    if n_pins == 1:
        # Single pin: align centroid + test MRR principal orientations theta0 and theta0 + 180 deg
        ang_p = _mrr_principal_angle_rad(pins[0].polygon)
        p0 = pin_pts[0]
        for u in compat[0]:
            anchor_pairs_tested += 1
            ang_s = _mrr_principal_angle_rad(sockets[u].polygon)
            base_rad = ang_s - ang_p
            q0 = sock_pts[u]
            for offset_rad in (0.0, math.pi):
                theta_rad = base_rad + offset_rad
                theta_deg = _normalize_angle_deg(math.degrees(theta_rad))
                rot2 = _rot2d(theta_rad)
                t_uv = q0 - rot2 @ p0
                cand, horiz_w = _evaluate_candidate(
                    perm=(u,),
                    rot2=rot2,
                    t_uv=t_uv,
                    theta_deg=theta_deg,
                    rms=0.0,
                    pins=pins,
                    sockets=sockets,
                    moving_part=moving_part,
                    fixed_part=fixed_part,
                    pivot_world=pivot_world,
                    pivot_uv=pivot_uv,
                    e1=e1,
                    e2=e2,
                    up=up,
                    safety_lift_m=safety_lift_m,
                    vertical_descent_m=vertical_descent_m,
                    verify_3d=verify_3d,
                )
                candidates.append(cand)
                horiz_by_cand.append(horiz_w)
        unique_assignments_evaluated = len(candidates)
    else:
        # N >= 2: select minimum-degree anchor a and farthest anchor b
        a = min(range(n_pins), key=lambda i: (len(compat[i]), i))
        b = max(
            (i for i in range(n_pins) if i != a),
            key=lambda i: (float(np.linalg.norm(pin_pts[i] - pin_pts[a])), -len(compat[i]), -i),
        )
        v_ab = pin_pts[b] - pin_pts[a]
        d_ab = float(np.linalg.norm(v_ab))
        ang_ab = math.atan2(float(v_ab[1]), float(v_ab[0]))
        mid_ab = 0.5 * (pin_pts[a] + pin_pts[b])

        remaining_pins = sorted(
            (i for i in range(n_pins) if i != a and i != b),
            key=lambda i: (len(compat[i]), i),
        )

        unique_perms: list[tuple[int, ...]] = []
        seen_perms: set[tuple[int, ...]] = set()

        for u in compat[a]:
            for v in compat[b]:
                if u == v:
                    continue
                anchor_pairs_tested += 1
                w_uv = sock_pts[v] - sock_pts[u]
                d_uv = float(np.linalg.norm(w_uv))
                if abs(d_uv - d_ab) > dist_tol_m:
                    distance_pruned += 1
                    continue

                # Closed-form O(1) 2D rigid hypothesis from anchor pair (a->u, b->v)
                ang_uv = math.atan2(float(w_uv[1]), float(w_uv[0]))
                rot0 = _rot2d(ang_uv - ang_ab)
                mid_uv = 0.5 * (sock_pts[u] + sock_pts[v])
                t0 = mid_uv - rot0 @ mid_ab

                # Stage 2: propagate transform to remaining pins and assign within dist_tol_m
                mapped = (pin_pts @ rot0.T) + t0
                assignment = [-1] * n_pins
                assignment[a] = u
                assignment[b] = v
                used = {u, v}
                ok = True
                for i in remaining_pins:
                    best_j = -1
                    best_d = dist_tol_m + 1.0
                    mi = mapped[i]
                    for j in compat[i]:
                        if j in used:
                            continue
                        d = float(np.linalg.norm(mi - sock_pts[j]))
                        if d <= dist_tol_m and d < best_d:
                            best_d = d
                            best_j = j
                    if best_j < 0:
                        ok = False
                        break
                    assignment[i] = best_j
                    used.add(best_j)

                if not ok:
                    propagation_rejected += 1
                    continue

                perm = tuple(assignment)
                if perm not in seen_perms:
                    seen_perms.add(perm)
                    unique_perms.append(perm)

        # Stage 2b & Stage 3: global N-point Kabsch refinement + exact 2D/3D verification
        unique_assignments_evaluated = len(unique_perms)
        for perm in unique_perms:
            dst_pts = sock_pts[list(perm)]
            rot2, t_uv, theta_deg = _kabsch_2d(pin_pts, dst_pts)
            aligned_pts = (pin_pts @ rot2.T) + t_uv
            rms = float(np.sqrt(np.mean(np.sum((aligned_pts - dst_pts) ** 2, axis=1))))

            cand, horiz_w = _evaluate_candidate(
                perm=perm,
                rot2=rot2,
                t_uv=t_uv,
                theta_deg=theta_deg,
                rms=rms,
                pins=pins,
                sockets=sockets,
                moving_part=moving_part,
                fixed_part=fixed_part,
                pivot_world=pivot_world,
                pivot_uv=pivot_uv,
                e1=e1,
                e2=e2,
                up=up,
                safety_lift_m=safety_lift_m,
                vertical_descent_m=vertical_descent_m,
                verify_3d=verify_3d,
            )
            candidates.append(cand)
            horiz_by_cand.append(horiz_w)

    valid_indexed = [(idx, c) for idx, c in enumerate(candidates) if c.valid]
    if not valid_indexed:
        if unique_assignments_evaluated == 0:
            if distance_pruned > 0 and propagation_rejected == 0:
                reason = "no_distance_compatible_anchor_pair"
            elif propagation_rejected > 0:
                reason = "no_rigidly_consistent_assignment"
            else:
                reason = "no_valid_anchor_pair"
        elif all(not c.all_depths_ok for c in candidates):
            reason = "insufficient_socket_depth"
        elif all(not c.all_pins_inside for c in candidates):
            reason = "pin_polygon_exceeds_socket"
        else:
            reason = "docked_3d_collision"

        return RegistrationResult(
            feasible=False,
            failure_reason=reason,
            n_pins=n_pins,
            n_sockets=n_sockets,
            unary_compat_counts=unary_counts,
            anchor_pairs_tested=anchor_pairs_tested,
            distance_pruned=distance_pruned,
            propagation_rejected=propagation_rejected,
            unique_assignments_evaluated=unique_assignments_evaluated,
            valid_count=0,
            selected=None,
            all_candidates=tuple(candidates),
            pivot_world_m=pivot_world,
            rotation_axis=up,
            safety_lift_m=safety_lift_m,
            vertical_descent_m=vertical_descent_m,
            moving_features=moving_feat,
            fixed_features=fixed_feat,
        )

    best_idx, selected = min(
        valid_indexed,
        key=lambda item: (item[1].centroid_rms_m, -min(item[1].radial_clearances_m)),
    )
    horiz_world = horiz_by_cand[best_idx]
    horiz_dist = float(np.linalg.norm(horiz_world))

    pairs: list[dict[str, Any]] = []
    for i, sock_idx in enumerate(selected.perm):
        pin = pins[i]
        sock = sockets[sock_idx]
        pairs.append(
            {
                "pin_label": pin.label,
                "socket_label": sock.label,
                "pin_area_m2": round(pin.area_m2, 6),
                "socket_area_m2": round(sock.area_m2, 6),
                "pin_dims_m": [round(pin.mrr_short_m, 6), round(pin.mrr_long_m, 6)],
                "socket_dims_m": [round(sock.mrr_short_m, 6), round(sock.mrr_long_m, 6)],
                "radial_clearance_m": round(selected.radial_clearances_m[i], 6),
                "pin_length_m": round(pin.depth_or_length_m, 6),
                "socket_depth_m": round(sock.depth_or_length_m, 6),
                "tip_bottom_clearance_m": round(selected.tip_bottom_clearances_m[i], 6),
            }
        )

    return RegistrationResult(
        feasible=True,
        failure_reason=None,
        n_pins=n_pins,
        n_sockets=n_sockets,
        unary_compat_counts=unary_counts,
        anchor_pairs_tested=anchor_pairs_tested,
        distance_pruned=distance_pruned,
        propagation_rejected=propagation_rejected,
        unique_assignments_evaluated=unique_assignments_evaluated,
        valid_count=len(valid_indexed),
        selected=selected,
        all_candidates=tuple(candidates),
        pivot_world_m=pivot_world,
        rotation_axis=up,
        yaw_angle_deg=selected.theta_deg,
        horizontal_translation_m=horiz_world,
        horizontal_distance_m=horiz_dist,
        safety_lift_m=safety_lift_m,
        vertical_descent_m=vertical_descent_m,
        pin_socket_pairs=tuple(pairs),
        moving_features=moving_feat,
        fixed_features=fixed_feat,
    )


# ---------------------------------------------------------------------------
# General 3D Contact Topology Classifier
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ContactTopologyFact:
    """Exact 3D contact topology classification between two closed parts."""

    part_a_id: str
    part_b_id: str
    contact_type: ContactTopologyType
    solid_overlap: bool
    solid_overlap_volume_m3: float
    volume_method: str
    face_contact: bool
    contact_area_m2: float
    coplanar_face_pair_count: int
    edge_or_point_contact: bool
    surface_distance_m: float

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary of pairwise contact topology."""
        return {
            "part_a_id": self.part_a_id,
            "part_b_id": self.part_b_id,
            "contact_type": self.contact_type,
            "solid_overlap": self.solid_overlap,
            "solid_overlap_volume_m3": round(self.solid_overlap_volume_m3, 9),
            "volume_method": self.volume_method,
            "face_contact": self.face_contact,
            "contact_area_m2": round(self.contact_area_m2, 6),
            "coplanar_face_pair_count": self.coplanar_face_pair_count,
            "edge_or_point_contact": self.edge_or_point_contact,
            "surface_distance_m": round(self.surface_distance_m, 6),
            "len_tol_m": LEN_TOL,
            "area_eps_m2": AREA_EPS,
            "vol_eps_m3": VOL_EPS,
        }


@dataclass(frozen=True)
class _PlanarPatch:
    """Coplanar triangle cluster with outward unit normal and plane reference point."""

    normal: NDArray[np.float64]
    ref_point: NDArray[np.float64]
    tri_indices: tuple[int, ...]


def _orthonormal_plane_basis(
    normal: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Return a deterministic orthonormal 2D basis (e1, e2) perpendicular to unit normal."""
    n = normal / np.linalg.norm(normal)
    ref = np.array([1.0, 0.0, 0.0]) if abs(float(n[0])) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(ref, n)
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    e2 = e2 / np.linalg.norm(e2)
    return e1, e2


def _orient_outward_faces(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
) -> NDArray[np.int64]:
    """Ensure face winding yields outward normals for watertight meshes."""
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    if mesh.is_watertight and float(mesh.volume) < 0.0:
        return np.ascontiguousarray(faces[:, [0, 2, 1]], dtype=np.int64)
    return np.asarray(faces, dtype=np.int64)


def _extract_planar_patches(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
) -> list[_PlanarPatch]:
    """Extract connected coplanar facets and standalone triangles."""
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    normals = mesh.face_normals
    grouped = np.zeros(len(faces), dtype=bool)
    patches: list[_PlanarPatch] = []
    for facet in mesh.facets:
        normal = normals[facet[0]]
        ref = vertices[faces[facet[0], 0]]
        # Local normal similarity can chain across a curved cap. Require a single plane.
        if (
            np.all(normals[facet] @ normal >= COPLANAR_NORMAL_DOT)
            and np.max(np.abs((vertices[faces[facet]] - ref) @ normal)) <= SURFACE_CONTACT_EPS_M
        ):
            patches.append(_PlanarPatch(normal, ref, tuple(int(i) for i in facet)))
            grouped[facet] = True
    for i in np.flatnonzero(~grouped & (mesh.area_faces > SURFACE_CONTACT_EPS_M**2)):
        patches.append(_PlanarPatch(normals[i], vertices[faces[i, 0]], (int(i),)))
    return patches


def _project_patch_2d(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    tri_indices: tuple[int, ...],
    origin: NDArray[np.float64],
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
) -> Any:
    """Project a planar patch's triangles onto 2D basis (e1, e2) and union them."""
    polys: list[Polygon] = []
    for idx in tri_indices:
        tri = vertices[faces[idx]] - origin[None, :]
        u = tri @ e1
        v = tri @ e2
        p = Polygon(
            [(float(u[0]), float(v[0])), (float(u[1]), float(v[1])), (float(u[2]), float(v[2]))]
        )
        if not p.is_valid:
            p = p.buffer(0.0)
        if not p.is_empty and p.area > 1e-12:
            polys.append(p)
    if not polys:
        return Polygon()
    merged = unary_union(polys)
    if not merged.is_valid:
        merged = merged.buffer(0.0)
    return merged


def _coplanar_opposite_face_contact_area(
    verts_a: NDArray[np.float64],
    faces_a: NDArray[np.int64],
    verts_b: NDArray[np.float64],
    faces_b: NDArray[np.int64],
) -> tuple[float, int]:
    """Compute total 2D overlap area (m^2) of coplanar opposite-facing faces between two meshes."""
    if aabb_distance_lower_bound(verts_a, verts_b) > SURFACE_CONTACT_EPS_M:
        return 0.0, 0

    fa = _orient_outward_faces(verts_a, faces_a)
    fb = _orient_outward_faces(verts_b, faces_b)
    patches_a = _extract_planar_patches(verts_a, fa)
    patches_b = _extract_planar_patches(verts_b, fb)
    if not patches_a or not patches_b:
        return 0.0, 0
    normals_b = np.asarray([patch.normal for patch in patches_b])

    total_area = 0.0
    matched_pairs = 0
    for pa in patches_a:
        for j in np.flatnonzero(normals_b @ pa.normal <= -COPLANAR_NORMAL_DOT):
            pb = patches_b[j]
            # Distance-to-contact tolerance alone does not make tilted triangles coplanar.
            b_faces = fb[list(pb.tri_indices)]
            plane_error = np.max(np.abs((verts_b[b_faces] - pa.ref_point) @ pa.normal))
            if plane_error > SURFACE_CONTACT_EPS_M:
                continue
            origin = pa.ref_point
            e1, e2 = _orthonormal_plane_basis(pa.normal)
            poly_a = _project_patch_2d(verts_a, fa, pa.tri_indices, origin, e1, e2)
            if poly_a.is_empty:
                continue
            poly_b = _project_patch_2d(verts_b, fb, pb.tri_indices, origin, e1, e2)
            if poly_b.is_empty:
                continue
            inter_area = float(poly_a.intersection(poly_b).area)
            if inter_area > AREA_EPS:
                total_area += inter_area
                matched_pairs += 1

    return total_area, matched_pairs


def classify_contact_topology(
    part_a: RawPart,
    part_b: RawPart,
) -> ContactTopologyFact:
    """Classify 3D contact topology between two closed parts.

    Rules:
      - ``solid_overlap``: 3D boolean intersection volume > ``VOL_EPS`` (1e-7 m^3).
      - ``face_contact``: not solid_overlap, and coplanar opposing faces have 2D overlap
        area > ``AREA_EPS`` (1e-6 m^2).
      - ``edge_or_point_contact``: not solid_overlap and not face_contact, and minimum 3D
        surface distance <= ``LEN_TOL`` (1 mm).
      - ``separated``: otherwise.
    """
    overlap_vol, vol_method = solid_intersection_volume_m3(
        part_a.vertices, part_a.faces, part_b.vertices, part_b.faces
    )
    solid_overlap = overlap_vol > VOL_EPS

    if solid_overlap:
        surface_dist = 0.0
        contact_area, pair_count = 0.0, 0
    else:
        surface_dist = mesh_surface_distance(
            part_a.vertices, part_a.faces, part_b.vertices, part_b.faces, exact=True
        )
        if surface_dist <= LEN_TOL:
            contact_area, pair_count = _coplanar_opposite_face_contact_area(
                part_a.vertices, part_a.faces, part_b.vertices, part_b.faces
            )
        else:
            contact_area, pair_count = 0.0, 0

    face_contact = (not solid_overlap) and (contact_area > AREA_EPS)
    edge_or_point_contact = (
        (not solid_overlap) and (not face_contact) and (surface_dist <= LEN_TOL)
    )
    contact_type: ContactTopologyType
    if solid_overlap:
        contact_type = "solid_overlap"
    elif face_contact:
        contact_type = "face_contact"
    elif edge_or_point_contact:
        contact_type = "edge_or_point_contact"
    else:
        contact_type = "separated"

    return ContactTopologyFact(
        part_a_id=part_a.part_id,
        part_b_id=part_b.part_id,
        contact_type=contact_type,
        solid_overlap=solid_overlap,
        solid_overlap_volume_m3=float(overlap_vol),
        volume_method=vol_method,
        face_contact=face_contact,
        contact_area_m2=float(contact_area),
        coplanar_face_pair_count=pair_count,
        edge_or_point_contact=edge_or_point_contact,
        surface_distance_m=float(surface_dist),
    )


__all__ = [
    "COPLANAR_NORMAL_DOT",
    "ContactTopologyFact",
    "ContactTopologyType",
    "FeaturePoly2D",
    "ProtrudingPartFeatures",
    "RecessedHostFeatures",
    "RegistrationCandidate",
    "RegistrationResult",
    "classify_contact_topology",
    "extract_protruding_features",
    "extract_recessed_features",
    "solve_feature_registration",
]
