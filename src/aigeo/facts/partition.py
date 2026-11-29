"""Rotation-invariant spatial clustering of RawScene parts into disconnected groups."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from aigeo.io import RawScene, part_signature
from aigeo.kernel import aabb_distance_lower_bound, mesh_surface_distance


@dataclass(frozen=True)
class PartGroup:
    """Spatial cluster of nearby anonymous parts."""

    group_id: str
    part_ids: tuple[str, ...]


def partition_scene(scene: RawScene, *, gap_threshold_m: float = 1.5) -> tuple[PartGroup, ...]:
    """Partition scene parts into spatial groups connected within gap_threshold_m (meters)."""
    parts = scene.parts
    n = len(parts)
    if n == 0:
        return ()

    # Bounding spheres for fast rotation-invariant pruning
    centers = np.array([0.5 * (p.vertices.min(axis=0) + p.vertices.max(axis=0)) for p in parts])
    radii = np.array(
        [
            float(np.max(np.linalg.norm(p.vertices - c, axis=1)))
            for p, c in zip(parts, centers, strict=True)
        ]
    )

    trees = [cKDTree(p.vertices) for p in parts]
    adj = np.zeros((n, n), dtype=np.int8)
    for i in range(n):
        for j in range(i + 1, n):
            sphere_gap = float(np.linalg.norm(centers[i] - centers[j])) - (radii[i] + radii[j])
            if sphere_gap > gap_threshold_m:
                continue
            if aabb_distance_lower_bound(parts[i].vertices, parts[j].vertices) > gap_threshold_m:
                continue
            # Vertex distance is a sound upper bound on surface distance; accept if <= threshold
            v_dists, _ = trees[j].query(parts[i].vertices, k=1)
            if float(np.min(v_dists)) <= gap_threshold_m:
                adj[i, j] = 1
                adj[j, i] = 1
                continue
            dist = mesh_surface_distance(
                parts[i].vertices,
                parts[i].faces,
                parts[j].vertices,
                parts[j].faces,
                edge_sample_step=0.25,
            )
            if dist <= gap_threshold_m:
                adj[i, j] = 1
                adj[j, i] = 1

    n_comp, labels = connected_components(csr_matrix(adj), directed=False)
    raw_groups: list[list[int]] = [[] for _ in range(n_comp)]
    for idx, label in enumerate(labels):
        raw_groups[int(label)].append(idx)

    # Sort by (-size, smallest geometric signature) so group order is seed-invariant
    def _group_sort_key(member_indices: list[int]) -> tuple[int, str]:
        sigs = sorted(part_signature(parts[k]) for k in member_indices)
        return (-len(member_indices), sigs[0])

    raw_groups.sort(key=_group_sort_key)

    groups: list[PartGroup] = []
    for g_idx, member_indices in enumerate(raw_groups, start=1):
        pids = tuple(parts[k].part_id for k in member_indices)
        groups.append(PartGroup(group_id=f"g{g_idx}", part_ids=pids))
    return tuple(groups)
