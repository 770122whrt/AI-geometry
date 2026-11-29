"""Task 02 driver: Model A sphere-vs-cube spatial relation + Model C chair contact topology."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, Field
from shapely.geometry import Polygon
from shapely.ops import unary_union

from aigeo.agent import (
    AgentTool,
    AssistantMessage,
    Context,
    ReplayProvider,
    ToolCall,
    ToolOutput,
    TraceWriter,
    UserMessage,
    agent_loop,
    make_finish_tool,
)
from aigeo.facts import SceneFacts, extract_scene_facts
from aigeo.io import RawPart, RawScene, extract_official_glb, load_glb
from aigeo.kernel import (
    AREA_EPS,
    LEN_TOL,
    NORMAL_DOT_TOL,
    REL_TOL,
    VOL_EPS,
    aabb_distance_lower_bound,
    ideal_sphere_metrics,
    mesh_surface_distance,
    mesh_volume_and_area,
    solid_intersection_volume_m3,
)
from aigeo.spatial_map import BranchStore, RoomFrame, load_spatial_map
from aigeo.tasks.report import verify_report_provenance
from aigeo.tasks.t03a import find_model_a_parts
from aigeo.tasks.t09 import identify_room_pure_geometry

STANDARD_DISTANCES_M: tuple[float, ...] = (0.0, 0.25, 0.75, 2.25, 2.75)
COPLANAR_NORMAL_DOT: float = 0.99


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
    import trimesh

    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    if mesh.is_watertight and float(mesh.volume) < 0.0:
        return np.ascontiguousarray(faces[:, [0, 2, 1]], dtype=np.int64)
    return np.asarray(faces, dtype=np.int64)


def _extract_planar_patches(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    *,
    normal_dot_tol: float = COPLANAR_NORMAL_DOT,
    plane_tol: float = LEN_TOL,
) -> list[_PlanarPatch]:
    """Group non-degenerate triangles into coplanar patches with consistent outward normals."""
    f_out = _orient_outward_faces(vertices, faces)
    v0 = vertices[f_out[:, 0]]
    v1 = vertices[f_out[:, 1]]
    v2 = vertices[f_out[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    dbl_area = np.linalg.norm(cross, axis=1)
    valid_idx = np.flatnonzero(dbl_area > 2e-12)
    if len(valid_idx) == 0:
        return []

    normals = cross[valid_idx] / dbl_area[valid_idx, None]
    areas = 0.5 * dbl_area[valid_idx]
    centroids = (v0[valid_idx] + v1[valid_idx] + v2[valid_idx]) / 3.0

    # Cluster triangles with matching normal direction and coplanar plane offset
    patch_normals: list[NDArray[np.float64]] = []
    patch_weights: list[float] = []
    patch_refs: list[NDArray[np.float64]] = []
    patch_tris: list[list[int]] = []

    for tri_idx, n, a, c in zip(valid_idx, normals, areas, centroids, strict=True):
        matched = False
        for pidx in range(len(patch_normals)):
            pn = patch_normals[pidx]
            if float(np.dot(pn, n)) < normal_dot_tol:
                continue
            if abs(float(np.dot(pn, c - patch_refs[pidx]))) > plane_tol:
                continue
            # Also verify triangle vertices sit on the patch plane within plane_tol
            tri_verts = vertices[f_out[tri_idx]]
            if float(np.max(np.abs((tri_verts - patch_refs[pidx]) @ pn))) > plane_tol:
                continue
            w_old = patch_weights[pidx]
            w_new = w_old + float(a)
            n_avg = pn * w_old + n * float(a)
            n_norm = float(np.linalg.norm(n_avg))
            if n_norm > 1e-12:
                patch_normals[pidx] = n_avg / n_norm
            patch_refs[pidx] = (patch_refs[pidx] * w_old + c * float(a)) / w_new
            patch_weights[pidx] = w_new
            patch_tris[pidx].append(int(tri_idx))
            matched = True
            break
        if not matched:
            patch_normals.append(n.copy())
            patch_weights.append(float(a))
            patch_refs.append(c.copy())
            patch_tris.append([int(tri_idx)])

    return [
        _PlanarPatch(normal=pn, ref_point=pr, tri_indices=tuple(pt))
        for pn, pr, pt in zip(patch_normals, patch_refs, patch_tris, strict=True)
    ]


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
    *,
    normal_dot_tol: float = COPLANAR_NORMAL_DOT,
    plane_tol: float = LEN_TOL,
) -> tuple[float, int]:
    """Compute total 2D overlap area (m^2) of coplanar opposite-facing faces between two meshes."""
    if aabb_distance_lower_bound(verts_a, verts_b) > plane_tol:
        return 0.0, 0

    fa = _orient_outward_faces(verts_a, faces_a)
    fb = _orient_outward_faces(verts_b, faces_b)
    patches_a = _extract_planar_patches(
        verts_a, fa, normal_dot_tol=normal_dot_tol, plane_tol=plane_tol
    )
    patches_b = _extract_planar_patches(
        verts_b, fb, normal_dot_tol=normal_dot_tol, plane_tol=plane_tol
    )

    total_area = 0.0
    matched_pairs = 0
    for pa in patches_a:
        for pb in patches_b:
            if float(np.dot(pa.normal, pb.normal)) > -normal_dot_tol:
                continue
            shared_n = pa.normal - pb.normal
            sn_norm = float(np.linalg.norm(shared_n))
            if sn_norm < 1e-12:
                continue
            shared_n = shared_n / sn_norm
            plane_offset = abs(float(np.dot(shared_n, pb.ref_point - pa.ref_point)))
            if plane_offset > plane_tol:
                continue

            origin = 0.5 * (pa.ref_point + pb.ref_point)
            e1, e2 = _orthonormal_plane_basis(shared_n)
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


def analyze_mesh_contact(
    verts_a: NDArray[np.float64],
    faces_a: NDArray[np.int64],
    verts_b: NDArray[np.float64],
    faces_b: NDArray[np.int64],
) -> dict[str, Any]:
    """Classify 3D contact topology between two closed meshes:
    solid_overlap vs face_contact vs edge_or_vertex_contact vs none.

    Rules (Task 02):
      - solid_overlap: 3D boolean intersection volume > VOL_EPS (1e-7 m^3).
      - face_contact: NOT solid_overlap, AND coplanar opposite-facing faces
        (dot <= -0.99, plane offset <= LEN_TOL) have 2D intersection area > AREA_EPS (1e-6 m^2).
      - edge_or_vertex_contact: NOT solid_overlap and NOT face_contact,
        AND minimum 3D surface gap <= LEN_TOL (1 mm).
    """
    overlap_vol, vol_method = solid_intersection_volume_m3(verts_a, faces_a, verts_b, faces_b)
    solid_overlap = overlap_vol > VOL_EPS

    if solid_overlap:
        surface_gap = 0.0
        face_area, pair_count = 0.0, 0
    else:
        surface_gap = mesh_surface_distance(verts_a, faces_a, verts_b, faces_b)
        if surface_gap <= LEN_TOL:
            face_area, pair_count = _coplanar_opposite_face_contact_area(
                verts_a, faces_a, verts_b, faces_b
            )
        else:
            face_area, pair_count = 0.0, 0

    face_contact = (not solid_overlap) and (face_area > AREA_EPS)
    edge_or_vertex_contact = (not solid_overlap) and (not face_contact) and (surface_gap <= LEN_TOL)
    if solid_overlap:
        contact_type = "solid_overlap"
    elif face_contact:
        contact_type = "face_contact"
    elif edge_or_vertex_contact:
        contact_type = "edge_or_vertex_contact"
    else:
        contact_type = "none"

    return {
        "contact_type": contact_type,
        "solid_overlap": solid_overlap,
        "solid_overlap_volume_m3": round(float(overlap_vol), 9),
        "volume_method": vol_method,
        "face_contact": face_contact,
        "face_contact_area_m2": round(float(face_area), 6),
        "coplanar_face_pair_count": pair_count,
        "edge_or_vertex_contact": edge_or_vertex_contact,
        "surface_gap_m": round(float(surface_gap), 6),
        "len_tol_m": LEN_TOL,
        "area_eps_m2": AREA_EPS,
        "vol_eps_m3": VOL_EPS,
    }


def _extract_cube_frame(
    cube: RawPart,
    sphere: RawPart,
    up_axis: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], float, float]:
    """Derive cube center, outward horizontal face normal, face half-extent, and min perp half."""
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    mesh = cube.to_trimesh()
    normals = np.asarray(mesh.face_normals, dtype=np.float64)
    areas = np.asarray(mesh.area_faces, dtype=np.float64)

    # Cluster undirected face normals weighted by face area -> 3 orthogonal cube axes
    axes: list[NDArray[np.float64]] = []
    weights: list[float] = []
    for n, a in zip(normals, areas, strict=True):
        if a <= 1e-12:
            continue
        matched = False
        for i, ax in enumerate(axes):
            dot = float(np.dot(ax, n))
            if abs(dot) >= NORMAL_DOT_TOL:
                aligned = n if dot >= 0.0 else -n
                w_new = weights[i] + float(a)
                avg = ax * weights[i] + aligned * float(a)
                axes[i] = avg / np.linalg.norm(avg)
                weights[i] = w_new
                matched = True
                break
        if not matched:
            axes.append(n / np.linalg.norm(n))
            weights.append(float(a))

    order = np.argsort(weights)[::-1]
    top_axes = [axes[int(i)] for i in order[:3]]
    if len(top_axes) != 3:
        raise RuntimeError(
            f"Expected 3 orthogonal face axes for cube {cube.part_id}, got {len(top_axes)}."
        )

    # Gram-Schmidt orthonormalize
    e0 = top_axes[0] / np.linalg.norm(top_axes[0])
    e1 = top_axes[1] - float(np.dot(top_axes[1], e0)) * e0
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(e0, e1)
    e2 = e2 / np.linalg.norm(e2)
    basis = [e0, e1, e2]

    cube_center = np.zeros(3, dtype=np.float64)
    half_extents: list[float] = []
    for ax in basis:
        proj = cube.vertices @ ax
        p_min, p_max = float(proj.min()), float(proj.max())
        cube_center += 0.5 * (p_min + p_max) * ax
        half_extents.append(0.5 * (p_max - p_min))

    # Pick horizontal face axes (exclude the axis aligned with up_axis)
    up_dots = [abs(float(np.dot(ax, up))) for ax in basis]
    vert_idx = int(np.argmax(up_dots))
    horiz_indices = [i for i in range(3) if i != vert_idx]

    sph_center = np.asarray(sphere.to_trimesh().centroid, dtype=np.float64)
    rel = cube_center - sph_center
    rel_h = rel - float(np.dot(rel, up)) * up
    if float(np.linalg.norm(rel_h)) > 1e-6:
        # Choose horizontal cube face axis most aligned with cube_center - sphere_center
        chosen_idx = max(horiz_indices, key=lambda i: abs(float(np.dot(basis[i], rel_h))))
        face_normal = basis[chosen_idx]
        if float(np.dot(face_normal, rel_h)) < 0.0:
            face_normal = -face_normal
    else:
        chosen_idx = horiz_indices[0]
        face_normal = basis[chosen_idx]

    face_normal = face_normal / np.linalg.norm(face_normal)
    half_along = half_extents[chosen_idx]
    min_perp_half = min(half_extents[i] for i in range(3) if i != chosen_idx)
    return cube_center, face_normal, half_along, min_perp_half


def _analytic_sphere_cube_position(
    distance_m: float,
    radius_m: float,
    half_along_m: float,
    min_perp_half_m: float,
) -> dict[str, Any]:
    """Analytic sphere-vs-cube halfspace cross-check along the outward face normal."""
    ideal = ideal_sphere_metrics(radius_m)
    v_sph_ideal = float(ideal["volume_m3"])

    # Exact halfspace cap formula applies whenever sphere does not cross the other 5 cube faces
    halfspace_exact = (radius_m <= min_perp_half_m + LEN_TOL) and (
        distance_m - radius_m >= -half_along_m - LEN_TOL
    )
    cap_out_h = max(0.0, min(2.0 * radius_m, (distance_m + radius_m) - half_along_m))
    v_out_ideal = (math.pi * (cap_out_h**2) / 3.0) * (3.0 * radius_m - cap_out_h)
    v_in_ideal = max(0.0, v_sph_ideal - v_out_ideal)

    protrusion = (distance_m + radius_m) - half_along_m
    gap_outside = (distance_m - radius_m) - half_along_m

    if protrusion <= -LEN_TOL:
        analytic_rel = "inside"
        analytic_boundary_dist = min(
            half_along_m - (distance_m + radius_m),
            half_along_m + (distance_m - radius_m),
            min_perp_half_m - radius_m,
        )
    elif abs(protrusion) <= LEN_TOL:
        analytic_rel = "tangent_inside"
        analytic_boundary_dist = 0.0
    elif gap_outside < -LEN_TOL:
        analytic_rel = "intersecting"
        analytic_boundary_dist = 0.0
    elif abs(gap_outside) <= LEN_TOL:
        analytic_rel = "tangent_outside"
        analytic_boundary_dist = 0.0
    else:
        analytic_rel = "outside"
        analytic_boundary_dist = gap_outside

    return {
        "analytic_relation": analytic_rel,
        "halfspace_exact": halfspace_exact,
        "analytic_boundary_distance_m": round(max(0.0, float(analytic_boundary_dist)), 6),
        "analytic_protrusion_past_face_m": round(max(0.0, float(protrusion)), 6),
        "analytic_sphere_volume_m3": round(v_sph_ideal, 6),
        "analytic_inside_volume_m3": round(v_in_ideal, 6),
        "analytic_outside_volume_m3": round(v_out_ideal, 6),
    }


def _classify_sphere_cube_mesh(
    v_in_m3: float,
    v_out_m3: float,
    boundary_dist_m: float,
) -> str:
    """Classify sphere-vs-cube spatial relation strictly from mesh volumes and boundary distance."""
    if v_in_m3 > VOL_EPS and v_out_m3 > VOL_EPS:
        return "intersecting"
    if v_out_m3 <= VOL_EPS:
        return "tangent_inside" if boundary_dist_m <= LEN_TOL else "inside"
    return "tangent_outside" if boundary_dist_m <= LEN_TOL else "outside"


@dataclass
class T02Session:
    """Mutable branch-aware session for Task 02 Model A positions + Model C contacts."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    up_axis: NDArray[np.float64]
    sphere_id: str
    cube_id: str
    sphere_center: NDArray[np.float64]
    sphere_radius_m: float
    sphere_mesh_volume_m3: float
    cube_center: NDArray[np.float64]
    cube_face_normal: NDArray[np.float64]
    cube_half_along_m: float
    cube_min_perp_half_m: float
    frame: RoomFrame
    roles: dict[str, list[str]]
    model_a_results: list[dict[str, Any]] = field(default_factory=list)
    model_c_results: list[dict[str, Any]] = field(default_factory=list)


class _CheckModelAPositionParams(BaseModel):
    branch_id: str = Field(..., min_length=1, description="Forked branch name for this position")
    distance_m: float = Field(..., ge=0.0, description="Sphere center offset from cube center (m)")


class _CheckModelCContactsParams(BaseModel):
    branch_id: str = Field(default="room_orig", description="Forked read-only copy of room")


def _make_t02_tools() -> list[AgentTool]:
    def _exec_model_a_pos(params: _CheckModelAPositionParams, sess: T02Session) -> ToolOutput:
        sess.branches.fork("main", params.branch_id, note=f"sphere_d={params.distance_m}m")
        orig_sphere = sess.branches.get_part(params.branch_id, sess.sphere_id)
        cube = sess.branches.get_part(params.branch_id, sess.cube_id)

        target_center = sess.cube_center + params.distance_m * sess.cube_face_normal
        delta = target_center - sess.sphere_center
        shifted_verts = np.array(orig_sphere.vertices + delta[None, :], dtype=np.float64, copy=True)
        shifted_verts.setflags(write=False)
        shifted_sphere = RawPart(
            part_id=orig_sphere.part_id, vertices=shifted_verts, faces=orig_sphere.faces
        )
        sess.branches.set_part(params.branch_id, shifted_sphere)

        v_in, vol_method = solid_intersection_volume_m3(
            shifted_sphere.vertices, shifted_sphere.faces, cube.vertices, cube.faces
        )
        v_in = min(v_in, sess.sphere_mesh_volume_m3)
        v_out = max(0.0, sess.sphere_mesh_volume_m3 - v_in)
        boundary_dist = mesh_surface_distance(
            shifted_sphere.vertices, shifted_sphere.faces, cube.vertices, cube.faces
        )
        relation = _classify_sphere_cube_mesh(v_in, v_out, boundary_dist)

        analytic = _analytic_sphere_cube_position(
            params.distance_m,
            sess.sphere_radius_m,
            sess.cube_half_along_m,
            sess.cube_min_perp_half_m,
        )
        v_in_rel_err_pct = (
            abs(v_in - float(analytic["analytic_inside_volume_m3"]))
            / float(analytic["analytic_sphere_volume_m3"])
            * 100.0
        )
        v_out_rel_err_pct = (
            abs(v_out - float(analytic["analytic_outside_volume_m3"]))
            / float(analytic["analytic_sphere_volume_m3"])
            * 100.0
        )

        details: dict[str, Any] = {
            "branch_id": params.branch_id,
            "sphere_id": sess.sphere_id,
            "cube_id": sess.cube_id,
            "distance_m": round(float(params.distance_m), 6),
            "cube_face_normal": [round(float(x), 6) for x in sess.cube_face_normal],
            "cube_half_extent_m": round(float(sess.cube_half_along_m), 6),
            "sphere_radius_m": round(float(sess.sphere_radius_m), 6),
            "relation": relation,
            "boundary_distance_m": round(float(boundary_dist), 6),
            "sphere_mesh_volume_m3": round(float(sess.sphere_mesh_volume_m3), 6),
            "inside_volume_m3": round(float(v_in), 6),
            "outside_volume_m3": round(float(v_out), 6),
            "volume_method": vol_method,
            "inside_vol_diff_pct_of_sphere": round(float(v_in_rel_err_pct), 4),
            "outside_vol_diff_pct_of_sphere": round(float(v_out_rel_err_pct), 4),
            "relation_matches_analytic": relation == analytic["analytic_relation"],
            **analytic,
        }
        sess.model_a_results.append(details)
        content = (
            f"[{params.branch_id}] d={params.distance_m:.2f} m -> {relation}: "
            f"boundary_dist={boundary_dist:.4f} m, V_in={v_in:.5f} m^3, V_out={v_out:.5f} m^3 "
            f"(analytic={analytic['analytic_relation']}, "
            f"V_in_ideal={analytic['analytic_inside_volume_m3']:.5f}, "
            f"V_out_ideal={analytic['analytic_outside_volume_m3']:.5f})"
        )
        return ToolOutput(content=content, details=details)

    def _exec_model_c_contacts(params: _CheckModelCContactsParams, sess: T02Session) -> ToolOutput:
        sess.branches.fork("main", params.branch_id, note="original room contact copy")
        chair_id = sess.roles["chair"][0]
        chair = sess.branches.get_part(params.branch_id, chair_id)

        wall_side_by_id: dict[str, str] = {}
        if sess.frame.left_wall_id:
            wall_side_by_id[sess.frame.left_wall_id] = "left_wall"
        if sess.frame.right_wall_id:
            wall_side_by_id[sess.frame.right_wall_id] = "right_wall"
        if sess.frame.back_wall_id:
            wall_side_by_id[sess.frame.back_wall_id] = "back_wall"
        if sess.frame.front_wall_id:
            wall_side_by_id[sess.frame.front_wall_id] = "front_wall"

        targets: list[tuple[str, str]] = []
        for fid in sess.roles.get("floor", []):
            targets.append(("floor", fid))
        for did in sess.roles.get("door_leaf", []):
            targets.append(("door_leaf", did))
        for wid in sorted(sess.roles.get("wall", []), key=lambda x: wall_side_by_id.get(x, x)):
            targets.append((wall_side_by_id.get(wid, f"wall:{wid}"), wid))

        contacts: list[dict[str, Any]] = []
        for label, tid in targets:
            target_part = sess.branches.get_part(params.branch_id, tid)
            res = analyze_mesh_contact(
                chair.vertices, chair.faces, target_part.vertices, target_part.faces
            )
            contacts.append(
                {
                    "target_label": label,
                    "target_part_id": tid,
                    **res,
                }
            )

        sess.model_c_results = contacts
        floor_c = next((c for c in contacts if c["target_label"] == "floor"), None)
        non_floor = [c for c in contacts if c["target_label"] != "floor"]
        details: dict[str, Any] = {
            "branch_id": params.branch_id,
            "chair_part_id": chair_id,
            "contacts": contacts,
            "floor_face_contact": bool(floor_c and floor_c["face_contact"]),
            "floor_contact_area_m2": float(floor_c["face_contact_area_m2"]) if floor_c else 0.0,
            "any_solid_overlap": any(c["solid_overlap"] for c in contacts),
            "non_floor_any_contact_or_overlap": any(
                c["solid_overlap"] or c["face_contact"] or c["edge_or_vertex_contact"]
                for c in non_floor
            ),
            "len_tol_m": LEN_TOL,
            "area_eps_m2": AREA_EPS,
            "vol_eps_m3": VOL_EPS,
        }
        summary_parts = [
            f"{c['target_label']}={c['contact_type']}(gap={c['surface_gap_m']:.4f}m, "
            f"area={c['face_contact_area_m2']:.5f}m^2, vol={c['solid_overlap_volume_m3']:.7f}m^3)"
            for c in contacts
        ]
        return ToolOutput(
            content=f"Chair ({chair_id}) contacts on '{params.branch_id}': "
            + "; ".join(summary_parts),
            details=details,
        )

    return [
        AgentTool(
            name="check_model_a_position",
            label="Check Model A Sphere Position",
            description=(
                "Fork an independent branch, place the sphere center at distance_m along the "
                "selected cube outward face normal, and compute relation, boundary distance, "
                "manifold3d inside/outside volume, and analytic halfspace cross-check."
            ),
            params=_CheckModelAPositionParams,
            execute=_exec_model_a_pos,
            mutates=True,
        ),
        AgentTool(
            name="check_model_c_contacts",
            label="Check Model C Chair Contacts",
            description=(
                "Fork an original room copy and check chair against floor, door leaf, and all "
                "walls for solid overlap (> VOL_EPS), coplanar opposite-facing face contact "
                "(> AREA_EPS), or edge/vertex-only contact."
            ),
            params=_CheckModelCContactsParams,
            execute=_exec_model_c_contacts,
            mutates=True,
        ),
        make_finish_tool(),
    ]


def _relation_zh(rel: str) -> str:
    return {
        "inside": "完全在区域内部（无接触）",
        "tangent_inside": "在区域内部且与边界面内切",
        "intersecting": "与区域相交（部分在内、部分在外）",
        "tangent_outside": "在区域外部且与边界面外切",
        "outside": "完全在区域外部（无接触）",
    }.get(rel, rel)


def _contact_zh(ctype: str) -> str:
    return {
        "solid_overlap": "实体重叠",
        "face_contact": "面接触（非实体重叠）",
        "edge_or_vertex_contact": "仅边/角接触（非面接触）",
        "none": "无接触、无重叠",
    }.get(ctype, ctype)


def _build_t02_report(
    *,
    variant: str,
    model_a_calls: list[tuple[str, dict[str, Any]]],
    model_c_call_id: str,
    model_c_det: dict[str, Any],
) -> str:
    """Compose provenance-backed Chinese markdown report for Task 02."""
    first_cid, first_a = model_a_calls[0]
    fn = first_a["cube_face_normal"]
    lines = [
        f"# Task 02 球与正方体位置关系及椅子接触拓扑检验报告（{variant}）",
        "",
        "## 1. 模型 A：球与正方体空间区域关系（各位置独立分支）",
        f"- 几何识别对象：球 `{first_a['sphere_id']}`（半径 `{first_a['sphere_radius_m']:.4f}` m、"
        f"网格体积 `{first_a['sphere_mesh_volume_m3']:.6f}` m³）、"
        f"正方体 `{first_a['cube_id']}`"
        f"（半边长 `{first_a['cube_half_extent_m']:.4f}` m） [#{first_cid}]",
        f"- 选定正方体水平外法向：`({fn[0]:.4f}, {fn[1]:.4f}, {fn[2]:.4f})`，"
        "每个球心距离均从原始模型独立分叉（`BranchStore`），不修改 `main` 基准副本 "
        f"[#{first_cid}]",
        "",
        "| 分支 | 球心距正方体中心 (m) | 空间关系判定 | 边界距离 (m) "
        "| 区域内体积 V_in (m³) | 区域外体积 V_out (m³) | 解析 V_in / V_out (m³) |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for cid, d in model_a_calls:
        lines.append(
            f"| `{d['branch_id']}` | {float(d['distance_m']):.2f} | "
            f"{_relation_zh(str(d['relation']))} (`{d['relation']}`) | "
            f"{float(d['boundary_distance_m']):.4f} | "
            f"{float(d['inside_volume_m3']):.6f} | "
            f"{float(d['outside_volume_m3']):.6f} | "
            f"{float(d['analytic_inside_volume_m3']):.6f} / "
            f"{float(d['analytic_outside_volume_m3']):.6f} [#{cid}] |"
        )

    lines.extend(
        [
            "",
            "## 2. 模型 C：原始房间副本中椅子的面接触、边角接触与实体重叠检查",
            f"- 检查副本：`{model_c_det['branch_id']}`，"
            f"椅子匿名编号 `{model_c_det['chair_part_id']}`；"
            f"判定阈值：实体重叠体积 > `{model_c_det['vol_eps_m3']:.7f}` m³，"
            f"共面反向面接触重叠面积 > `{model_c_det['area_eps_m2']:.6f}` m²，"
            f"长度容差 `{model_c_det['len_tol_m']:.3f}` m [#{model_c_call_id}]",
            "- 区分规则：若仅有边或角接触（表面间距 <= 容差但共面反向面二维投影交集面积为 0），"
            "判定为 `edge_or_vertex_contact` 而非面接触；"
            "若三维布尔交体积 > 阈值，判定为 `solid_overlap`。",
            "",
            "| 检查对象 | 匿名编号 | 接触类型 | 表面间距 (m) "
            "| 面接触面积 (m²) | 实体重叠体积 (m³) |",
            "|---|---|---|---:|---:|---:|",
        ]
    )
    for c in model_c_det["contacts"]:
        lines.append(
            f"| `{c['target_label']}` | `{c['target_part_id']}` | "
            f"{_contact_zh(str(c['contact_type']))} (`{c['contact_type']}`) | "
            f"{float(c['surface_gap_m']):.4f} | "
            f"{float(c['face_contact_area_m2']):.6f} | "
            f"{float(c['solid_overlap_volume_m3']):.7f} [#{model_c_call_id}] |"
        )
    lines.extend(
        [
            "",
            f"- 结论：椅子与地板发生面接触（`face_contact={model_c_det['floor_face_contact']}`，"
            f"四条椅腿底面接触总面积 `{model_c_det['floor_contact_area_m2']:.6f}` m²），"
            f"无实体重叠（`any_solid_overlap={model_c_det['any_solid_overlap']}`）；"
            f"与门扇及所有墙体均无接触且无重叠"
            f"（`non_floor_any_contact_or_overlap={model_c_det['non_floor_any_contact_or_overlap']}`）"
            f" [#{model_c_call_id}]",
            "",
        ]
    )
    return "\n".join(lines)


def _resolve_room_geometry(
    scene: RawScene,
    facts: SceneFacts,
    spatial_map_path: Path | None,
) -> tuple[RoomFrame, dict[str, list[str]]]:
    """Load RoomFrame and roles from spatial_map_path if given, else pure-geometry fallback."""
    if spatial_map_path is not None:
        frame, _openings, roles, _raw = load_spatial_map(spatial_map_path)
        return frame, roles
    frame, _openings, _idents, roles = identify_room_pure_geometry(scene, facts)
    return frame, roles


def run_t02(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    spatial_map_path: Path | None = None,
    distances_m: tuple[float, ...] = STANDARD_DISTANCES_M,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
) -> dict[str, Any]:
    """Run Task 02 (Model A sphere-vs-cube positions + Model C chair contact topology)."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    if scene is None:
        if zip_path is None:
            raise ValueError("Either scene or zip_path must be provided.")
        glb = extract_official_glb(zip_path, out_dir.parent / "models")
        scene = load_glb(glb, seed=seed)

    facts = extract_scene_facts(scene)
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    sphere_id, cube_id = find_model_a_parts(scene, facts)
    sphere_part = scene.get(sphere_id)
    cube_part = scene.get(cube_id)
    sphere_center = np.asarray(sphere_part.to_trimesh().centroid, dtype=np.float64)
    sphere_radius_m = float(
        np.mean(np.linalg.norm(sphere_part.vertices - sphere_center[None, :], axis=1))
    )
    sphere_mesh_vol = float(
        mesh_volume_and_area(sphere_part.vertices, sphere_part.faces)["volume_m3"]
    )
    cube_center, face_normal, half_along, min_perp_half = _extract_cube_frame(
        cube_part, sphere_part, up
    )

    frame, roles = _resolve_room_geometry(scene, facts, spatial_map_path)
    session = T02Session(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        up_axis=up,
        sphere_id=sphere_id,
        cube_id=cube_id,
        sphere_center=sphere_center,
        sphere_radius_m=sphere_radius_m,
        sphere_mesh_volume_m3=sphere_mesh_vol,
        cube_center=cube_center,
        cube_face_normal=face_normal,
        cube_half_along_m=half_along,
        cube_min_perp_half_m=min_perp_half,
        frame=frame,
        roles=roles,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t02_tools()

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:
        pos_specs = [(f"pos_{i + 1}", f"ma_{i + 1}", float(d)) for i, d in enumerate(distances_m)]

        class _DynamicT02Provider:
            def __init__(self) -> None:
                self._step = 0

            def complete(self, _model: str, ctx_in: Context) -> AssistantMessage:
                self._step += 1
                if self._step == 1:
                    calls = [
                        ToolCall(
                            call_id=cid,
                            name="check_model_a_position",
                            arguments={"branch_id": bname, "distance_m": d},
                        )
                        for bname, cid, d in pos_specs
                    ]
                    calls.append(
                        ToolCall(
                            call_id="mc_1",
                            name="check_model_c_contacts",
                            arguments={"branch_id": "room_orig"},
                        )
                    )
                    return AssistantMessage(
                        text=(
                            "Checking Model A positions on forked branches "
                            "and Model C chair contacts."
                        ),
                        tool_calls=tuple(calls),
                        model="scripted-t02",
                    )

                det_map = {
                    m.call_id: m.details
                    for m in ctx_in.messages
                    if hasattr(m, "call_id") and hasattr(m, "details")
                }
                ma_calls = [(cid, det_map[cid]) for _, cid, _ in pos_specs]
                mc_det = det_map["mc_1"]
                report_md = _build_t02_report(
                    variant=variant,
                    model_a_calls=ma_calls,
                    model_c_call_id="mc_1",
                    model_c_det=mc_det,
                )
                rels = ",".join(str(d["relation"]) for _, d in ma_calls)
                return AssistantMessage(
                    text="Submitting Task 02 report.",
                    tool_calls=(
                        ToolCall(
                            call_id="fin_1",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t02 ({variant}): model_a=[{rels}], "
                                    f"chair_floor_face_contact={mc_det['floor_face_contact']}"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t02",
                )

        provider = _DynamicT02Provider()
        mode_label = "scripted"

    ctx = Context(
        system_prompt=(
            "You are AI-Geometry Agent. Evaluate Model A sphere-vs-cube positions on independent "
            "forked branches and Model C chair contact topology, citing exact [#call_id] values."
        ),
        messages=[
            UserMessage.from_text(
                f"Run Task 02: Model A distances {list(distances_m)} m and Model C chair contacts."
            )
        ],
        tools=tools,
    )
    res = agent_loop(
        ctx,
        provider,
        session,
        model=mode_label,
        emit=writer.emit,
        verify_replay_hashes=verify_hashes,
    )
    if not res.finished or not res.finish_report:
        raise RuntimeError(f"Task 02 failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    model_a_positions = sorted(
        (
            det
            for cid, det in res.tool_details_by_call_id.items()
            if res.tool_names_by_call_id.get(cid) == "check_model_a_position"
        ),
        key=lambda d: float(d["distance_m"]),
    )
    model_c_det = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "check_model_c_contacts"
    )
    model_c_contacts = list(model_c_det["contacts"])

    model_a_ok = len(model_a_positions) == len(distances_m) and all(
        bool(p["relation_matches_analytic"])
        and (float(p["inside_vol_diff_pct_of_sphere"]) / 100.0) < REL_TOL
        and (float(p["outside_vol_diff_pct_of_sphere"]) / 100.0) < REL_TOL
        and abs(float(p["boundary_distance_m"]) - float(p["analytic_boundary_distance_m"]))
        <= LEN_TOL
        for p in model_a_positions
    )
    model_c_ok = (
        bool(model_c_det["floor_face_contact"])
        and float(model_c_det["floor_contact_area_m2"]) > AREA_EPS
        and not bool(model_c_det["any_solid_overlap"])
        and not bool(model_c_det["non_floor_any_contact_or_overlap"])
    )
    passed = model_a_ok and model_c_ok

    record: dict[str, Any] = {
        "task": "t02",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "model_a_positions": model_a_positions,
        "model_c_contacts": model_c_contacts,
        "provenance": provenance,
        "reference": (
            "Model A 5 positions match analytic halfspace (<0.3% vol, <=1mm dist); "
            "Model C chair-floor face_contact=True, non-floor contact/overlap=False"
        ),
        "passed_acceptance": passed,
        "failure_reason": "" if passed else "t02_acceptance_failed",
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
