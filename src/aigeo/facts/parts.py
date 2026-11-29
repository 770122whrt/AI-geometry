"""Semantic-free geometric feature extraction and up-axis inference."""

from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import trimesh
from numpy.typing import NDArray
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from aigeo.facts.partition import PartGroup, partition_scene
from aigeo.facts.relations import RelationCandidate, extract_relations
from aigeo.io import RawPart, RawScene, part_signature
from aigeo.kernel.tol import AREA_EPS, NORMAL_DOT_TOL


@dataclass(frozen=True)
class PlanarNormal:
    """Dominant planar face-normal cluster on a part."""

    normal: tuple[float, float, float]
    area_m2: float


@dataclass(frozen=True)
class PartFact:
    """Semantic-free geometric summary of a single part (SI units: m, m^2, m^3)."""

    part_id: str
    group_id: str
    signature: str
    vertex_count: int
    face_count: int
    component_count: int
    watertight: bool
    volume_m3: float
    surface_area_m2: float
    obb_extents_m: tuple[float, float, float]
    obb_axes: tuple[
        tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]
    ]
    centroid_world_m: tuple[float, float, float]
    elev_min_m: float
    elev_max_m: float
    elev_span_m: float
    is_thin_slab: bool
    dominant_normals: tuple[PlanarNormal, ...]

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dict."""
        return {
            "part_id": self.part_id,
            "group_id": self.group_id,
            "signature": self.signature,
            "vertex_count": self.vertex_count,
            "face_count": self.face_count,
            "component_count": self.component_count,
            "watertight": self.watertight,
            "volume_m3": round(self.volume_m3, 6),
            "surface_area_m2": round(self.surface_area_m2, 6),
            "obb_extents_m": [round(x, 4) for x in self.obb_extents_m],
            "obb_axes": [[round(c, 6) for c in ax] for ax in self.obb_axes],
            "centroid_world_m": [round(x, 4) for x in self.centroid_world_m],
            "elev_min_m": round(self.elev_min_m, 4),
            "elev_max_m": round(self.elev_max_m, 4),
            "elev_span_m": round(self.elev_span_m, 4),
            "is_thin_slab": self.is_thin_slab,
            "dominant_normals": [
                {"normal": [round(c, 5) for c in pn.normal], "area_m2": round(pn.area_m2, 4)}
                for pn in self.dominant_normals
            ],
        }


@dataclass(frozen=True)
class SceneFacts:
    """Complete semantic-free geometric facts for a RawScene."""

    up_axis: tuple[float, float, float]
    up_inference_basis: str
    groups: tuple[PartGroup, ...]
    parts: tuple[PartFact, ...]
    relations: tuple[RelationCandidate, ...]

    def get_part(self, part_id: str) -> PartFact:
        """Return PartFact by part_id or raise KeyError."""
        for pf in self.parts:
            if pf.part_id == part_id:
                return pf
        raise KeyError(f"Unknown part_id in facts: {part_id}")

    def parts_in_group(self, group_id: str) -> tuple[PartFact, ...]:
        """Return all PartFact entries belonging to group_id."""
        return tuple(pf for pf in self.parts if pf.group_id == group_id)

    def to_dict(self) -> dict:
        """Convert full facts to JSON-serializable dict."""
        return {
            "up_axis": [round(c, 6) for c in self.up_axis],
            "up_inference_basis": self.up_inference_basis,
            "groups": [{"group_id": g.group_id, "part_ids": list(g.part_ids)} for g in self.groups],
            "parts": [p.to_dict() for p in self.parts],
            "relations": [r.to_dict() for r in self.relations],
        }

    def to_json(self) -> str:
        """Serialize to formatted JSON."""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def list_parts_summary(self, group_id: str | None = None) -> str:
        """Compact tabular summary for Agent's list_parts tool (well under 4k tokens)."""
        selected = self.parts if group_id is None else self.parts_in_group(group_id)
        header_cols = (
            "part_id | grp | obb_extents_m (L1,L2,L3) | elev_m [min,max] "
            "| area_m2 | vol_m3 | slab | comps"
        )
        lines = [
            f"up_axis={tuple(round(c, 4) for c in self.up_axis)} ({self.up_inference_basis})",
            "groups: " + ", ".join(f"{g.group_id}({len(g.part_ids)} parts)" for g in self.groups),
            header_cols,
        ]
        for p in selected:
            ext = f"({p.obb_extents_m[0]:.3f},{p.obb_extents_m[1]:.3f},{p.obb_extents_m[2]:.3f})"
            elev = f"[{p.elev_min_m:.3f},{p.elev_max_m:.3f}]"
            slab = "Y" if p.is_thin_slab else "N"
            lines.append(
                f"{p.part_id} | {p.group_id} | {ext} | {elev} | "
                f"{p.surface_area_m2:.3f} | {p.volume_m3:.4f} | {slab} | {p.component_count}"
            )
        return "\n".join(lines)


def _mesh_component_count(n_verts: int, faces: NDArray[np.int64]) -> int:
    """Count topological connected components using scipy without requiring networkx."""
    if n_verts == 0 or len(faces) == 0:
        return 0
    rows = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    cols = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    data = np.ones(len(rows), dtype=np.int8)
    graph = coo_matrix((data, (rows, cols)), shape=(n_verts, n_verts))
    n_comp, _ = connected_components(graph, directed=False)
    return int(n_comp)


def _dominant_planar_normals(
    mesh: trimesh.Trimesh,
    *,
    max_clusters: int = 6,
) -> tuple[PlanarNormal, ...]:
    """Cluster directed triangle normals by area to find dominant planar faces."""
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)
    valid = areas > AREA_EPS
    if not np.any(valid):
        return ()
    normals = normals[valid]
    areas = areas[valid]
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    good = norms[:, 0] > 1e-12
    normals = normals[good] / norms[good]
    areas = areas[good]

    # Pre-aggregate nearly identical normals via quantized buckets so curved meshes stay fast
    quant = np.round(normals * 50.0).astype(np.int32)
    _, inv = np.unique(quant, axis=0, return_inverse=True)
    n_buckets = int(inv.max()) + 1
    b_areas = np.bincount(inv, weights=areas, minlength=n_buckets)
    b_nx = np.bincount(inv, weights=normals[:, 0] * areas, minlength=n_buckets)
    b_ny = np.bincount(inv, weights=normals[:, 1] * areas, minlength=n_buckets)
    b_nz = np.bincount(inv, weights=normals[:, 2] * areas, minlength=n_buckets)
    b_vecs = np.column_stack([b_nx, b_ny, b_nz])
    b_norms = np.linalg.norm(b_vecs, axis=1, keepdims=True)
    b_keep = b_norms[:, 0] > 1e-12
    b_vecs = b_vecs[b_keep] / b_norms[b_keep]
    b_areas = b_areas[b_keep]

    order = np.argsort(-b_areas)[:64]
    clusters_n: list[NDArray[np.float64]] = []
    clusters_a: list[float] = []

    for idx in order:
        area = float(b_areas[idx])
        n = b_vecs[idx]
        matched = False
        for c_idx, cn in enumerate(clusters_n):
            if float(np.dot(cn, n)) >= NORMAL_DOT_TOL:
                new_a = clusters_a[c_idx] + area
                avg = cn * clusters_a[c_idx] + n * area
                avg_norm = float(np.linalg.norm(avg))
                if avg_norm > 1e-12:
                    clusters_n[c_idx] = avg / avg_norm
                clusters_a[c_idx] = new_a
                matched = True
                break
        if not matched:
            clusters_n.append(n.copy())
            clusters_a.append(area)

    paired = sorted(zip(clusters_n, clusters_a, strict=True), key=lambda x: -x[1])[:max_clusters]
    return tuple(
        PlanarNormal(normal=(float(n[0]), float(n[1]), float(n[2])), area_m2=float(a))
        for n, a in paired
    )


def _compute_obb(mesh: trimesh.Trimesh) -> tuple[tuple[float, float, float], NDArray[np.float64]]:
    """Compute oriented bounding box extents (descending) and unit axes in world frame."""
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    # Dense/curved meshes make exact convex-hull OBB slow; fit OBB orientation on a
    # deterministic subsample, then project all vertices for exact tight extents.
    if len(verts) > 150:
        stride = max(1, len(verts) // 100)
        to_origin, _ = trimesh.bounds.oriented_bounds(verts[::stride])
        rot = np.asarray(to_origin[:3, :3], dtype=np.float64)
        rot = rot / np.linalg.norm(rot, axis=1, keepdims=True)
        proj = verts @ rot.T
        ext = proj.max(axis=0) - proj.min(axis=0)
    else:
        to_origin, extents = trimesh.bounds.oriented_bounds(mesh)
        rot = np.asarray(to_origin[:3, :3], dtype=np.float64)
        rot = rot / np.linalg.norm(rot, axis=1, keepdims=True)
        ext = np.asarray(extents, dtype=np.float64)

    order = np.argsort(-ext)
    ext_sorted = ext[order]
    axes_sorted = rot[order]
    return (float(ext_sorted[0]), float(ext_sorted[1]), float(ext_sorted[2])), axes_sorted


def _slab_primary_normal(
    part: RawPart,
    *,
    ext: tuple[float, float, float] | None = None,
    dom: tuple[PlanarNormal, ...] | None = None,
    mesh: trimesh.Trimesh | None = None,
) -> tuple[bool, NDArray[np.float64] | None, float]:
    """Check whether part is a thin planar slab and return (is_slab, axis_normal, max_face_area)."""
    m = part.to_trimesh() if mesh is None else mesh
    if ext is None:
        ext, _ = _compute_obb(m)
    if dom is None:
        dom = _dominant_planar_normals(m, max_clusters=6)
    if not dom:
        return False, None, 0.0
    l1, l2, l3 = ext
    if l2 <= 1e-6 or (l3 / l2) >= 0.25:
        return False, None, 0.0

    # Combine opposing face pair aligned with top normal
    n0 = np.asarray(dom[0].normal, dtype=np.float64)
    pair_area = 0.0
    max_single = dom[0].area_m2
    for pn in dom:
        nv = np.asarray(pn.normal, dtype=np.float64)
        if abs(float(np.dot(n0, nv))) >= NORMAL_DOT_TOL:
            pair_area += pn.area_m2
    total_area = float(m.area)
    if total_area <= AREA_EPS or (pair_area / total_area) < 0.40:
        return False, None, 0.0
    return True, n0 / np.linalg.norm(n0), max_single


def infer_up_axis(
    scene: RawScene,
    groups: tuple[PartGroup, ...],
) -> tuple[NDArray[np.float64], str]:
    """Infer global 'up' unit vector purely from scene geometry (no world-axis assumptions).

    Scores thin planar slabs in multi-part groups by:
      1. Zero parts protruding past the slab's underside;
      2. Number of other parts resting flush on the slab's top surface;
      3. Area of the slab's primary planar face.
    """
    part_map = {p.part_id: p for p in scene.parts}
    best_score: tuple[int, int, float] | None = None
    best_up: NDArray[np.float64] | None = None
    best_basis = ""

    for group in groups:
        if len(group.part_ids) < 3:
            continue
        group_parts = [part_map[pid] for pid in group.part_ids]
        for slab in group_parts:
            is_slab, normal, face_area = _slab_primary_normal(slab)
            if not is_slab or normal is None or face_area < 0.5:
                continue

            others = [p for p in group_parts if p.part_id != slab.part_id]
            slab_cen = slab.vertices.mean(axis=0)
            mean_other_cen = np.mean([o.vertices.mean(axis=0) for o in others], axis=0)
            # Orient normal toward the side containing the rest of the group
            n = normal.copy()
            if float(np.dot(mean_other_cen - slab_cen, n)) < 0.0:
                n = -n

            s_proj = slab.vertices @ n
            s_min, s_max = float(s_proj.min()), float(s_proj.max())

            protruding_below = 0
            resting_on_top = 0
            for other in others:
                o_proj = other.vertices @ n
                o_min = float(o_proj.min())
                if o_min < s_min - 0.02:
                    protruding_below += 1
                if abs(o_min - s_max) <= 0.02:
                    resting_on_top += 1

            score = (1 if protruding_below == 0 else 0, resting_on_top, face_area)
            if best_score is None or score > best_score:
                best_score = score
                best_up = n
                best_basis = (
                    f"supporting_slab:{slab.part_id}@{group.group_id}"
                    f"(protrude_below={protruding_below},resting={resting_on_top},area={face_area:.2f}m2)"
                )

    if best_up is not None:
        best_up = best_up / np.linalg.norm(best_up)
        return best_up, best_basis

    # Fallback: largest thin slab across entire scene oriented toward scene mean centroid
    scene_cen = np.mean([p.vertices.mean(axis=0) for p in scene.parts], axis=0)
    fallback_area = -1.0
    fallback_up: NDArray[np.float64] | None = None
    fallback_id = ""
    for part in scene.parts:
        is_slab, normal, face_area = _slab_primary_normal(part)
        if is_slab and normal is not None and face_area > fallback_area:
            n = normal.copy()
            if float(np.dot(scene_cen - part.vertices.mean(axis=0), n)) < 0.0:
                n = -n
            fallback_area = face_area
            fallback_up = n / np.linalg.norm(n)
            fallback_id = part.part_id

    if fallback_up is not None:
        return fallback_up, f"largest_slab_fallback:{fallback_id}(area={fallback_area:.2f}m2)"

    # Last-resort fallback for slab-free scenes (e.g., sphere + cube only):
    # Find planar face normal shared as a common support tangent plane
    cand_normals: list[NDArray[np.float64]] = []
    for part in scene.parts:
        for pn in _dominant_planar_normals(part.to_trimesh(), max_clusters=6):
            cand_normals.append(np.asarray(pn.normal, dtype=np.float64))
    best_align = np.inf
    best_n: NDArray[np.float64] | None = None
    for n in cand_normals:
        mins = [float((p.vertices @ n).min()) for p in scene.parts]
        spread = max(mins) - min(mins)
        if spread < best_align:
            best_align = spread
            best_n = n / np.linalg.norm(n)
    if best_n is not None:
        return best_n, f"common_support_plane(spread={best_align:.4f}m)"

    raise ValueError("Unable to infer up axis from scene geometry.")


def extract_scene_facts(
    scene: RawScene,
    *,
    gap_threshold_m: float = 1.5,
) -> SceneFacts:
    """Extract spatial groups, inferred up axis, per-part features, and relation candidates."""
    groups = partition_scene(scene, gap_threshold_m=gap_threshold_m)
    up_axis, up_basis = infer_up_axis(scene, groups)

    part_to_group: dict[str, str] = {}
    for g in groups:
        for pid in g.part_ids:
            part_to_group[pid] = g.group_id

    # Compute per-group elevation zero reference (min projection along up_axis within group)
    part_map = {p.part_id: p for p in scene.parts}
    group_base_elev: dict[str, float] = {}
    for g in groups:
        g_min = min(float((part_map[pid].vertices @ up_axis).min()) for pid in g.part_ids)
        group_base_elev[g.group_id] = g_min

    part_facts: list[PartFact] = []
    for part in scene.parts:
        gid = part_to_group[part.part_id]
        mesh = part.to_trimesh()
        ext, axes = _compute_obb(mesh)
        dom = _dominant_planar_normals(mesh, max_clusters=6)
        is_slab, _, _ = _slab_primary_normal(part, ext=ext, dom=dom, mesh=mesh)
        proj = part.vertices @ up_axis
        base = group_base_elev[gid]
        elev_min = float(proj.min()) - base
        elev_max = float(proj.max()) - base
        cen = mesh.centroid
        comp_count = _mesh_component_count(len(part.vertices), part.faces)

        part_facts.append(
            PartFact(
                part_id=part.part_id,
                group_id=gid,
                signature=part_signature(part),
                vertex_count=int(part.vertices.shape[0]),
                face_count=int(part.faces.shape[0]),
                component_count=comp_count,
                watertight=bool(mesh.is_watertight),
                volume_m3=float(mesh.volume),
                surface_area_m2=float(mesh.area),
                obb_extents_m=ext,
                obb_axes=(
                    (float(axes[0, 0]), float(axes[0, 1]), float(axes[0, 2])),
                    (float(axes[1, 0]), float(axes[1, 1]), float(axes[1, 2])),
                    (float(axes[2, 0]), float(axes[2, 1]), float(axes[2, 2])),
                ),
                centroid_world_m=(float(cen[0]), float(cen[1]), float(cen[2])),
                elev_min_m=elev_min,
                elev_max_m=elev_max,
                elev_span_m=elev_max - elev_min,
                is_thin_slab=is_slab,
                dominant_normals=dom,
            )
        )

    relations = extract_relations(scene, groups, up_axis)

    return SceneFacts(
        up_axis=(float(up_axis[0]), float(up_axis[1]), float(up_axis[2])),
        up_inference_basis=up_basis,
        groups=groups,
        parts=tuple(part_facts),
        relations=relations,
    )
