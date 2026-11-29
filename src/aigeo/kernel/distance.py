"""Pure-numerical 2D and 3D distance operators (SI units: meters)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import cKDTree
from shapely.geometry import LineString
from shapely.geometry.base import BaseGeometry


def polygon_to_segment_distance_2d(
    footprint: BaseGeometry,
    seg_p0: tuple[float, float],
    seg_p1: tuple[float, float],
) -> float:
    """Shortest 2D Euclidean distance (m) from a 2D footprint geometry to a line segment."""
    if footprint.is_empty:
        raise ValueError("Footprint geometry is empty.")
    seg = LineString([seg_p0, seg_p1])
    return float(footprint.distance(seg))


def _points_to_triangles_min_dist(
    points: NDArray[np.float64],
    tri_a: NDArray[np.float64],
    tri_b: NDArray[np.float64],
    tri_c: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Exact Euclidean distance from each point (P, 3) to closest triangle in (T, 3).

    Vectorized Eberly/Ericson closest-point-on-triangle implementation.
    """
    # Broadcast (P, 1, 3) against (1, T, 3) in chunks to bound memory
    n_pts = points.shape[0]
    n_tris = tri_a.shape[0]
    if n_pts == 0 or n_tris == 0:
        return np.empty(n_pts, dtype=np.float64)

    ab = tri_b - tri_a  # (T, 3)
    ac = tri_c - tri_a  # (T, 3)

    out = np.full(n_pts, np.inf, dtype=np.float64)
    # Chunk over points so (chunk * n_tris) stays <= ~500k elements
    chunk = max(1, min(n_pts, 500_000 // max(1, n_tris)))

    for start in range(0, n_pts, chunk):
        pts = points[start : start + chunk]  # (C, 3)
        p = pts[:, None, :]  # (C, 1, 3)
        a = tri_a[None, :, :]  # (1, T, 3)
        b = tri_b[None, :, :]
        c = tri_c[None, :, :]
        ab_ = ab[None, :, :]
        ac_ = ac[None, :, :]

        ap = p - a
        d1 = np.einsum("ijk,ijk->ij", ab_, ap)
        d2 = np.einsum("ijk,ijk->ij", ac_, ap)

        bp = p - b
        d3 = np.einsum("ijk,ijk->ij", ab_, bp)
        d4 = np.einsum("ijk,ijk->ij", ac_, bp)

        cp = p - c
        d5 = np.einsum("ijk,ijk->ij", ab_, cp)
        d6 = np.einsum("ijk,ijk->ij", ac_, cp)

        vc = d1 * d4 - d3 * d2
        vb = d5 * d2 - d1 * d6
        va = d3 * d6 - d5 * d4

        # Initialize closest points to interior barycentric projection
        denom_int = va + vb + vc
        safe_denom = np.where(np.abs(denom_int) > 1e-18, denom_int, 1.0)
        v_int = vb / safe_denom
        w_int = vc / safe_denom
        closest = a + ab_ * v_int[..., None] + ac_ * w_int[..., None]

        # Region 6: edge BC
        cond_bc = (va <= 0.0) & ((d4 - d3) >= 0.0) & ((d5 - d6) >= 0.0)
        denom_bc = (d4 - d3) + (d5 - d6)
        w_bc = np.where(
            denom_bc > 1e-18, (d4 - d3) / np.where(denom_bc > 1e-18, denom_bc, 1.0), 0.0
        )
        closest = np.where(cond_bc[..., None], b + (c - b) * w_bc[..., None], closest)

        # Region 5: edge AC
        cond_ac = (vb <= 0.0) & (d2 >= 0.0) & (d6 <= 0.0)
        denom_ac = d2 - d6
        w_ac = np.where(denom_ac > 1e-18, d2 / np.where(denom_ac > 1e-18, denom_ac, 1.0), 0.0)
        closest = np.where(cond_ac[..., None], a + ac_ * w_ac[..., None], closest)

        # Region 4: edge AB
        cond_ab = (vc <= 0.0) & (d1 >= 0.0) & (d3 <= 0.0)
        denom_ab = d1 - d3
        v_ab = np.where(denom_ab > 1e-18, d1 / np.where(denom_ab > 1e-18, denom_ab, 1.0), 0.0)
        closest = np.where(cond_ab[..., None], a + ab_ * v_ab[..., None], closest)

        # Region 3: vertex C
        cond_c = (d6 >= 0.0) & (d5 <= d6)
        closest = np.where(cond_c[..., None], c, closest)

        # Region 2: vertex B
        cond_b = (d3 >= 0.0) & (d4 <= d3)
        closest = np.where(cond_b[..., None], b, closest)

        # Region 1: vertex A
        cond_a = (d1 <= 0.0) & (d2 <= 0.0)
        closest = np.where(cond_a[..., None], a, closest)

        diff = p - closest
        dist2 = np.einsum("ijk,ijk->ij", diff, diff)
        out[start : start + chunk] = np.sqrt(np.min(dist2, axis=1))

    return out


def points_to_mesh_distance(
    points: NDArray[np.float64],
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
) -> NDArray[np.float64]:
    """Exact minimum 3D Euclidean distance (m) from query points (P, 3) to a triangle mesh."""
    pts = np.asarray(points, dtype=np.float64)
    verts = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64)
    if len(f) <= 2000:
        return _points_to_triangles_min_dist(pts, verts[f[:, 0]], verts[f[:, 1]], verts[f[:, 2]])

    # For dense meshes (e.g. sphere with 16k faces), query k nearest triangle centroids per point
    # and expand with exact vertex distance upper bound.
    tri_a = verts[f[:, 0]]
    tri_b = verts[f[:, 1]]
    tri_c = verts[f[:, 2]]
    centroids = (tri_a + tri_b + tri_c) / 3.0
    radii = np.max(
        np.linalg.norm(np.stack([tri_a, tri_b, tri_c], axis=1) - centroids[:, None, :], axis=2),
        axis=1,
    )
    max_rad = float(np.max(radii))
    tree = cKDTree(centroids)
    v_tree = cKDTree(verts)
    v_dists, _ = v_tree.query(pts, k=1)

    # k=32 nearest centroids covers all incident triangles around the nearest vertex
    k = min(32, len(f))
    _, k_idx = tree.query(pts, k=k)
    if k == 1:
        k_idx = k_idx[:, None]

    out = np.empty(len(pts), dtype=np.float64)
    for i in range(len(pts)):
        idx = k_idx[i]
        d_k = float(
            _points_to_triangles_min_dist(pts[i : i + 1], tri_a[idx], tri_b[idx], tri_c[idx])[0]
        )
        # If the furthest k-th centroid is closer than d_k + max_rad, fall back to ball query
        furthest_c = float(np.linalg.norm(pts[i] - centroids[idx[-1]]))
        if furthest_c < d_k + max_rad:
            cand = tree.query_ball_point(pts[i], d_k + max_rad + 1e-9)
            if cand:
                c_idx = np.asarray(cand, dtype=np.int64)
                d_k = float(
                    _points_to_triangles_min_dist(
                        pts[i : i + 1], tri_a[c_idx], tri_b[c_idx], tri_c[c_idx]
                    )[0]
                )
        out[i] = min(d_k, float(v_dists[i]))
    return out


def aabb_distance_lower_bound(
    verts_a: NDArray[np.float64],
    verts_b: NDArray[np.float64],
) -> float:
    """Exact Euclidean distance between two axis-aligned bounding boxes (sound lower bound)."""
    amin, amax = verts_a.min(axis=0), verts_a.max(axis=0)
    bmin, bmax = verts_b.min(axis=0), verts_b.max(axis=0)
    gap = np.maximum(0.0, np.maximum(amin - bmax, bmin - amax))
    return float(np.linalg.norm(gap))


def _min_points_to_mesh_distance(
    points: NDArray[np.float64],
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
) -> float:
    """Fast exact minimum distance from any point in points to a triangle mesh."""
    if len(faces) <= 200 and len(points) <= 500:
        return float(
            np.min(
                _points_to_triangles_min_dist(
                    points, vertices[faces[:, 0]], vertices[faces[:, 1]], vertices[faces[:, 2]]
                )
            )
        )

    tri_a = vertices[faces[:, 0]]
    tri_b = vertices[faces[:, 1]]
    tri_c = vertices[faces[:, 2]]
    centroids = (tri_a + tri_b + tri_c) / 3.0
    radii = np.max(
        np.linalg.norm(
            np.stack([tri_a, tri_b, tri_c], axis=1) - centroids[:, None, :],
            axis=2,
        ),
        axis=1,
    )
    max_rad = float(np.max(radii))

    # Vertex-to-vertex minimum gives an immediate valid upper bound
    v_tree = cKDTree(vertices[np.unique(faces)])
    v_dists, _ = v_tree.query(points, k=1)
    ub = float(np.min(v_dists))

    # Any point whose nearest triangle centroid is > ub + max_rad cannot beat ub
    c_tree = cKDTree(centroids)
    c_dists, _ = c_tree.query(points, k=1)
    active = points[c_dists <= ub + max_rad + 1e-9]
    if len(active) == 0:
        return ub

    # Prune triangles whose centroid is farther than ub + radius from all active points
    p_tree = cKDTree(active)
    t_dists, _ = p_tree.query(centroids, k=1)
    t_mask = t_dists <= ub + radii + 1e-9
    if not np.any(t_mask):
        return ub

    d_exact = float(
        np.min(_points_to_triangles_min_dist(active, tri_a[t_mask], tri_b[t_mask], tri_c[t_mask]))
    )
    return min(ub, d_exact)


def _sample_edges_and_vertices(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    step: float = 0.05,
) -> NDArray[np.float64]:
    """Return vertices plus evenly spaced samples along long triangle edges."""
    if len(faces) == 0:
        return vertices
    # Fast path: skip expensive edge deduplication if all triangle edges are already <= step
    v0, v1, v2 = vertices[faces[:, 0]], vertices[faces[:, 1]], vertices[faces[:, 2]]
    s2 = step * step
    if (
        float(np.max(np.einsum("ij,ij->i", v1 - v0, v1 - v0))) <= s2
        and float(np.max(np.einsum("ij,ij->i", v2 - v1, v2 - v1))) <= s2
        and float(np.max(np.einsum("ij,ij->i", v0 - v2, v0 - v2))) <= s2
    ):
        return vertices

    edges = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    edges = np.sort(edges, axis=1)
    edges = np.unique(edges, axis=0)
    p0 = vertices[edges[:, 0]]
    p1 = vertices[edges[:, 1]]
    lengths = np.linalg.norm(p1 - p0, axis=1)
    long_mask = lengths > step
    if not np.any(long_mask):
        return vertices

    samples = [vertices]
    for a, b, length in zip(p0[long_mask], p1[long_mask], lengths[long_mask], strict=True):
        n_seg = max(2, int(np.ceil(length / step)))
        ts = np.linspace(0.0, 1.0, n_seg + 1)[1:-1]
        samples.append(a[None, :] + ts[:, None] * (b - a)[None, :])
    return np.vstack(samples)


def _edges_pierce_triangles(
    starts: NDArray[np.float64],
    directions: NDArray[np.float64],
    triangles: NDArray[np.float64],
) -> bool:
    """Check the three segments of each triangle against its paired triangle."""
    ab = triangles[:, None, 1] - triangles[:, None, 0]
    ac = triangles[:, None, 2] - triangles[:, None, 0]
    h = np.cross(directions, ac)
    det = np.sum(ab * h, axis=-1)
    # Coplanar triangles are handled by the vertex/triangle and edge/edge distances.
    nonparallel = det != 0.0
    denom = np.where(nonparallel, det, 1.0)
    rel = starts - triangles[:, None, 0]
    q = np.cross(rel, ab)
    u = np.sum(rel * h, axis=-1) / denom
    v = np.sum(q * directions, axis=-1) / denom
    t = np.sum(q * ac, axis=-1) / denom
    return bool(np.any(nonparallel & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)))


def _interior_edge_distance(
    tri_a: NDArray[np.float64], tri_b: NDArray[np.float64]
) -> float:
    """Find the nearest pair of interior points on the paired triangle edges."""
    da = np.roll(tri_a, -1, axis=1) - tri_a
    db = np.roll(tri_b, -1, axis=1) - tri_b
    if _edges_pierce_triangles(tri_a, da, tri_b) or _edges_pierce_triangles(tri_b, db, tri_a):
        return 0.0

    u = da[:, :, None]
    v = db[:, None, :]
    delta = tri_b[:, None, :] - tri_a[:, :, None]
    cross = np.cross(u, v)
    norm_sq = np.sum(cross**2, axis=-1)
    nonparallel = norm_sq > 0.0
    denom = np.where(nonparallel, norm_sq, 1.0)
    s = np.sum(np.cross(delta, v) * cross, axis=-1) / denom
    t = np.sum(np.cross(delta, u) * cross, axis=-1) / denom
    valid = nonparallel & (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)
    if not np.any(valid):
        return float("inf")
    offset = delta - s[..., None] * u + t[..., None] * v
    return float(np.min(np.linalg.norm(offset[valid], axis=-1)))


def _refine_triangle_distance(
    tri_a: NDArray[np.float64],
    tri_b: NDArray[np.float64],
    upper: float,
) -> float:
    """Refine the vertex/triangle bound with edge/edge distances and face crossings."""
    a_min, a_max = tri_a.min(axis=1), tri_a.max(axis=1)
    b_min, b_max = tri_b.min(axis=1), tri_b.max(axis=1)
    batch = max(1, 16000 // max(1, len(tri_b)))
    for start in range(0, len(tri_a), batch):
        i = slice(start, start + batch)
        gaps = np.maximum(0, np.maximum(a_min[i, None] - b_max, b_min - a_max[i, None]))
        ii, jj = np.nonzero(np.sum(gaps**2, axis=-1) <= upper**2)
        if ii.size:
            upper = min(upper, _interior_edge_distance(tri_a[start + ii], tri_b[jj]))
            if upper == 0.0:
                break
    return upper


def mesh_surface_distance(
    verts_a: NDArray[np.float64],
    faces_a: NDArray[np.int64],
    verts_b: NDArray[np.float64],
    faces_b: NDArray[np.int64],
    *,
    edge_sample_step: float = 0.05,
    exact: bool = False,
) -> float:
    """Minimum 3D Euclidean surface distance (m) between two triangle meshes.

    The default uses symmetric point-to-triangle distance on vertices and sampled edges.
    Use exact=True when the result must be a safe bound or detect triangle intersections.
    """
    if exact:
        pts_a, pts_b = verts_a[np.unique(faces_a)], verts_b[np.unique(faces_b)]
    else:
        pts_a = _sample_edges_and_vertices(verts_a, faces_a, step=edge_sample_step)
        pts_b = _sample_edges_and_vertices(verts_b, faces_b, step=edge_sample_step)
    d_ab = _min_points_to_mesh_distance(pts_a, verts_b, faces_b)
    d_ba = _min_points_to_mesh_distance(pts_b, verts_a, faces_a)
    upper = min(d_ab, d_ba)
    if exact and upper > 0.0:
        return _refine_triangle_distance(verts_a[faces_a], verts_b[faces_b], upper)
    return upper
