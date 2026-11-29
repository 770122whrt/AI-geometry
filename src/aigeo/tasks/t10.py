"""Task 10 driver: Model B rocket & launchpad asymmetric N-pin precision docking."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from numpy.typing import NDArray
from pydantic import BaseModel, Field
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize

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
from aigeo.facts import (
    FeaturePoly2D,
    ProtrudingPartFeatures,
    RecessedHostFeatures,
    RegistrationCandidate,
    RegistrationResult,
    SceneFacts,
    extract_protruding_features,
    extract_recessed_features,
    extract_scene_facts,
    solve_feature_registration,
)
from aigeo.io import GLTF_UP_AXIS, RawPart, RawScene, extract_official_glb, load_glb
from aigeo.kernel import (
    AREA_EPS,
    LEN_TOL,
    VOL_EPS,
    export_part_glb,
    export_parts_glb,
    mesh_volume_and_area,
    solid_intersection_volume_m3,
    validate_glb_batch_in_subprocess,
)
from aigeo.spatial_map import BranchStore, rotate_part_around_axis
from aigeo.tasks.report import verify_report_provenance

# ---- Pure-geometry feature & registration adapters (delegated to aigeo.facts) ----

BijectionCandidate = RegistrationCandidate


@dataclass(frozen=True)
class PadFeatures:
    """Extracted launchpad top platform and M >= 1 interior recessed sockets."""

    part_id: str
    pad_min_h_m: float
    pad_top_h_m: float
    top_surface_area_m2: float
    outer_polygon: Polygon
    pad_center_uv: tuple[float, float]
    slice_h_m: float
    sockets: tuple[FeaturePoly2D, ...]

    @classmethod
    def from_recessed(cls, feat: RecessedHostFeatures) -> PadFeatures:
        """Build PadFeatures from generalized RecessedHostFeatures."""
        return cls(
            part_id=feat.part_id,
            pad_min_h_m=feat.min_h_m,
            pad_top_h_m=feat.top_h_m,
            top_surface_area_m2=feat.top_surface_area_m2,
            outer_polygon=feat.outer_polygon,
            pad_center_uv=feat.center_uv,
            slice_h_m=feat.slice_h_m,
            sockets=feat.sockets,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_id": self.part_id,
            "pad_min_h_m": round(self.pad_min_h_m, 6),
            "pad_top_h_m": round(self.pad_top_h_m, 6),
            "top_surface_area_m2": round(self.top_surface_area_m2, 6),
            "pad_center_uv_m": [round(self.pad_center_uv[0], 6), round(self.pad_center_uv[1], 6)],
            "slice_h_m": round(self.slice_h_m, 6),
            "socket_count": len(self.sockets),
            "sockets": [s.to_dict() for s in self.sockets],
        }


@dataclass(frozen=True)
class RocketFeatures:
    """Extracted rocket bearing surface, centerline axis, and N >= 1 downward protruding pins."""

    part_id: str
    rocket_min_h_m: float
    rocket_max_h_m: float
    bearing_h_m: float
    bearing_surface_area_m2: float
    axis_uv: tuple[float, float]
    pivot_world_m: tuple[float, float, float]
    slice_h_m: float
    pins: tuple[FeaturePoly2D, ...]

    @classmethod
    def from_protruding(cls, feat: ProtrudingPartFeatures) -> RocketFeatures:
        """Build RocketFeatures from generalized ProtrudingPartFeatures."""
        return cls(
            part_id=feat.part_id,
            rocket_min_h_m=feat.min_h_m,
            rocket_max_h_m=feat.max_h_m,
            bearing_h_m=feat.bearing_h_m,
            bearing_surface_area_m2=feat.bearing_surface_area_m2,
            axis_uv=feat.axis_uv,
            pivot_world_m=feat.pivot_world_m,
            slice_h_m=feat.slice_h_m,
            pins=feat.pins,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_id": self.part_id,
            "rocket_min_h_m": round(self.rocket_min_h_m, 6),
            "rocket_max_h_m": round(self.rocket_max_h_m, 6),
            "bearing_h_m": round(self.bearing_h_m, 6),
            "bearing_surface_area_m2": round(self.bearing_surface_area_m2, 6),
            "axis_uv_m": [round(self.axis_uv[0], 6), round(self.axis_uv[1], 6)],
            "pivot_world_m": [round(x, 6) for x in self.pivot_world_m],
            "slice_h_m": round(self.slice_h_m, 6),
            "pin_count": len(self.pins),
            "pins": [p.to_dict() for p in self.pins],
        }


@dataclass(frozen=True)
class RegistrationSolution:
    """Polynomial-time N-pin to M-socket rigid registration result and two-phase motion plan."""

    feasible: bool
    failure_reason: str | None
    algorithm: str
    n_pins: int
    n_sockets: int
    unary_compat_counts: tuple[int, ...]
    anchor_pairs_tested: int
    distance_pruned: int
    propagation_rejected: int
    unique_assignments_evaluated: int
    selected: RegistrationCandidate | None
    all_candidates: tuple[RegistrationCandidate, ...]
    valid_count: int
    pivot_world_m: NDArray[np.float64] | None
    rotation_axis: NDArray[np.float64] | None
    yaw_angle_deg: float | None
    horizontal_translation_m: NDArray[np.float64] | None
    horizontal_distance_m: float | None
    safety_lift_m: float | None
    vertical_descent_m: float | None
    pin_socket_pairs: tuple[dict[str, Any], ...]
    diagnostics: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_result(cls, res: RegistrationResult) -> RegistrationSolution:
        """Build RegistrationSolution from aigeo.facts.RegistrationResult."""
        return cls(
            feasible=res.feasible,
            failure_reason=res.failure_reason,
            algorithm=res.algorithm,
            n_pins=res.n_pins,
            n_sockets=res.n_sockets,
            unary_compat_counts=res.unary_compat_counts,
            anchor_pairs_tested=res.anchor_pairs_tested,
            distance_pruned=res.distance_pruned,
            propagation_rejected=res.propagation_rejected,
            unique_assignments_evaluated=res.unique_assignments_evaluated,
            selected=res.selected,
            all_candidates=res.all_candidates,
            valid_count=res.valid_count,
            pivot_world_m=res.pivot_world_m,
            rotation_axis=res.rotation_axis,
            yaw_angle_deg=res.yaw_angle_deg,
            horizontal_translation_m=res.horizontal_translation_m,
            horizontal_distance_m=res.horizontal_distance_m,
            safety_lift_m=res.safety_lift_m,
            vertical_descent_m=res.vertical_descent_m,
            pin_socket_pairs=res.pin_socket_pairs,
            diagnostics=dict(res.diagnostics),
        )

    def to_dict(self) -> dict[str, Any]:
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
            "total_bijections_evaluated": self.unique_assignments_evaluated,
            "valid_count": self.valid_count,
            "valid_bijection_count": self.valid_count,
            "selected_perm": None if sel is None else list(sel.perm),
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
            "yaw_angle_deg": (
                None if self.yaw_angle_deg is None else round(self.yaw_angle_deg, 6)
            ),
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
            "safety_lift_m": (
                None if self.safety_lift_m is None else round(self.safety_lift_m, 6)
            ),
            "vertical_descent_m": (
                None
                if self.vertical_descent_m is None
                else round(self.vertical_descent_m, 6)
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
            "selected_mapping": list(self.pin_socket_pairs),
            "pin_socket_pairs": list(self.pin_socket_pairs),
            "all_candidates": [c.to_dict() for c in self.all_candidates],
            "diagnostics": dict(self.diagnostics),
        }


# ---- Pure-geometry helpers (no hardcoded axes, names, or coordinates) ----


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


def extract_pad_sockets(
    pad: RawPart,
    up_axis: NDArray[np.float64],
) -> PadFeatures | None:
    """Extract launchpad top platform and M >= 1 recessed sockets via aigeo.facts."""
    feat = extract_recessed_features(pad, up_axis)
    if feat is None:
        return None
    return PadFeatures.from_recessed(feat)


def extract_rocket_pins(
    rocket: RawPart,
    up_axis: NDArray[np.float64],
) -> RocketFeatures | None:
    """Extract rocket bearing surface, centerline axis, and N >= 1 pins via aigeo.facts."""
    feat = extract_protruding_features(rocket, up_axis)
    if feat is None:
        return None
    return RocketFeatures.from_protruding(feat)


def find_model_b_parts(scene: RawScene, facts: SceneFacts) -> tuple[str, str]:
    """Identify anonymous (rocket_id, pad_id) purely from geometry (no names/metadata).

    Works on full multi-model scenes, isolated Model B scenes, arbitrary coordinate frames,
    arbitrary N >= 1 pin/socket assemblies, and displaced parts in separate spatial groups.
    """
    up = np.asarray(facts.up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    # Fast path: locate a 2-part spatial group containing a recessed host and protruding part
    for group in facts.groups:
        if len(group.part_ids) != 2:
            continue
        p_a = scene.get(group.part_ids[0])
        p_b = scene.get(group.part_ids[1])
        pad_a = extract_recessed_features(p_a, up)
        if pad_a is not None and extract_protruding_features(p_b, up) is not None:
            return p_b.part_id, p_a.part_id
        pad_b = extract_recessed_features(p_b, up)
        if pad_b is not None and extract_protruding_features(p_a, up) is not None:
            return p_a.part_id, p_b.part_id

    # General fallback: moving part and recessed host may sit in separate spatial groups
    non_room_ids: list[str] = []
    other_ids: list[str] = []
    for group in facts.groups:
        if len(group.part_ids) < 4:
            non_room_ids.extend(group.part_ids)
        else:
            other_ids.extend(group.part_ids)

    hosts: list[tuple[str, RecessedHostFeatures]] = []
    movers: list[tuple[str, ProtrudingPartFeatures]] = []
    for pid in non_room_ids + other_ids:
        part = scene.get(pid)
        rec = extract_recessed_features(part, up)
        if rec is not None:
            hosts.append((pid, rec))
        pro = extract_protruding_features(part, up)
        if pro is not None:
            movers.append((pid, pro))

    if hosts and movers:
        for m_id, m_feat in movers:
            for h_id, h_feat in hosts:
                if m_id != h_id and len(m_feat.pins) == len(h_feat.sockets):
                    return m_id, h_id
        for m_id, m_feat in movers:
            for h_id, h_feat in hosts:
                if m_id != h_id and len(h_feat.sockets) >= len(m_feat.pins):
                    return m_id, h_id
        for m_id, _m_feat in movers:
            for h_id, _h_feat in hosts:
                if m_id != h_id:
                    return m_id, h_id

    raise RuntimeError("Could not locate Model B (rocket + launchpad) by geometry.")


# ---- Polynomial-Time N-Pin to M-Socket Rigid Registration (delegated to aigeo.facts) ----


def _apply_rigid_rocket_transform(
    rocket: RawPart,
    pivot: NDArray[np.float64],
    up: NDArray[np.float64],
    yaw_angle_deg: float,
    translation_world: NDArray[np.float64],
) -> RawPart:
    """Rigidly rotate rocket around (pivot, up) by yaw_angle_deg, then translate in world space."""
    rotated = rotate_part_around_axis(rocket, pivot, up, yaw_angle_deg)
    new_verts = np.array(
        rotated.vertices + translation_world[None, :],
        dtype=np.float64,
        copy=True,
    )
    new_verts.setflags(write=False)
    return RawPart(part_id=rocket.part_id, vertices=new_verts, faces=rocket.faces)


def solve_pin_socket_registration(
    rocket: RawPart,
    pad: RawPart,
    rocket_feat: RocketFeatures | ProtrudingPartFeatures | None,
    pad_feat: PadFeatures | RecessedHostFeatures | None,
    up_axis: NDArray[np.float64],
    *,
    dist_tol_m: float = 0.05,
    size_tol_m: float = 0.005,
    verify_3d: bool = True,
) -> RegistrationSolution:
    """Solve N-pin to M-socket rigid registration via polynomial-time anchor-pair pruning.

    Delegates directly to ``aigeo.facts.solve_feature_registration`` (no O(N!) search),
    scaling to arbitrary N features and cleanly returning ``feasible=False`` when no
    collision-free assignment exists.
    """
    _ = (rocket_feat, pad_feat)
    res = solve_feature_registration(
        rocket,
        pad,
        up_axis,
        dist_tol_m=dist_tol_m,
        size_tol_m=size_tol_m,
        verify_3d=verify_3d,
    )
    return RegistrationSolution.from_result(res)


# ---- Agent session & Pi-style deterministic tools ----


@dataclass
class T10Session:
    """Mutable branch-aware session for Task 10 precision docking & validation."""

    scene: RawScene
    facts: SceneFacts
    branches: BranchStore
    up_axis: NDArray[np.float64]
    rocket_id: str
    pad_id: str
    out_dir: Path
    pad_features: PadFeatures | None = None
    rocket_features: RocketFeatures | None = None
    registration: RegistrationSolution | None = None
    descent_report: dict[str, Any] = field(default_factory=dict)
    export_report: dict[str, Any] = field(default_factory=dict)


class _EmptyParams(BaseModel):
    pass


class _Phase1Params(BaseModel):
    src: str = Field(default="main")
    dst: str = Field(default="phase1_aligned", min_length=1)


class _Phase2Params(BaseModel):
    src: str = Field(default="phase1_aligned")
    dst: str = Field(default="phase2_docked", min_length=1)
    num_steps: int = Field(default=40, ge=10, le=200)


class _ExportValidateParams(BaseModel):
    branch_id: str = Field(default="phase2_docked", min_length=1)
    rocket_glb_name: str = Field(default="rocket_docked.glb")
    assembly_glb_name: str = Field(default="rocket_launchpad_docked.glb")


def _max_edge_length_diff(part_a: RawPart, part_b: RawPart) -> float:
    """Return max absolute difference across all triangle edge lengths (exact isometry check)."""
    va, vb = part_a.vertices, part_b.vertices
    f = part_a.faces
    diffs: list[float] = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        la = np.linalg.norm(va[f[:, j]] - va[f[:, i]], axis=1)
        lb = np.linalg.norm(vb[f[:, j]] - vb[f[:, i]], axis=1)
        diffs.append(float(np.max(np.abs(la - lb))))
    return max(diffs) if diffs else 0.0


def _sanitize_reload_report(rep: dict[str, Any], export_name: str) -> dict[str, Any]:
    """Strip absolute glb_path so tool details_hash is deterministic across replay directories."""
    clean = {k: v for k, v in rep.items() if k != "glb_path"}
    clean["export_name"] = export_name
    return clean


def _make_t10_tools() -> list[AgentTool]:
    def _exec_inspect(_p: _EmptyParams, sess: T10Session) -> ToolOutput:
        rocket = sess.branches.get_part("main", sess.rocket_id)
        pad = sess.branches.get_part("main", sess.pad_id)
        pad_feat = extract_pad_sockets(pad, sess.up_axis)
        rkt_feat = extract_rocket_pins(rocket, sess.up_axis)
        if pad_feat is None or rkt_feat is None:
            raise RuntimeError("Failed to extract pin / socket features from Model B.")
        sess.pad_features = pad_feat
        sess.rocket_features = rkt_feat
        details = {
            "rocket_id": sess.rocket_id,
            "pad_id": sess.pad_id,
            "up_axis": [round(float(x), 6) for x in sess.up_axis],
            "pad": pad_feat.to_dict(),
            "rocket": rkt_feat.to_dict(),
        }
        return ToolOutput(
            content=(
                f"Extracted features: pad={sess.pad_id} (top_h={pad_feat.pad_top_h_m:.4f}m, "
                f"{len(pad_feat.sockets)} sockets), rocket={sess.rocket_id} "
                f"(bearing_h={rkt_feat.bearing_h_m:.4f}m, {len(rkt_feat.pins)} pins)."
            ),
            details=details,
        )

    def _exec_solve_reg(_p: _EmptyParams, sess: T10Session) -> ToolOutput:
        if sess.pad_features is None or sess.rocket_features is None:
            raise ValueError("Call inspect_pin_socket_features before solve_registration.")
        rocket = sess.branches.get_part("main", sess.rocket_id)
        pad = sess.branches.get_part("main", sess.pad_id)
        reg = solve_pin_socket_registration(
            rocket, pad, sess.rocket_features, sess.pad_features, sess.up_axis
        )
        sess.registration = reg
        details = reg.to_dict()
        if not reg.feasible or reg.selected is None:
            return ToolOutput(
                content=(
                    f"Registration infeasible ({reg.algorithm}): "
                    f"reason={reg.failure_reason}, pins={reg.n_pins}, sockets={reg.n_sockets}, "
                    f"anchors={reg.anchor_pairs_tested}, "
                    f"evaluated={reg.unique_assignments_evaluated}."
                ),
                details=details,
            )
        assert reg.yaw_angle_deg is not None
        assert reg.horizontal_distance_m is not None
        assert reg.vertical_descent_m is not None
        return ToolOutput(
            content=(
                f"Valid registration ({reg.valid_count} valid / "
                f"{reg.unique_assignments_evaluated} evaluated via {reg.algorithm}, "
                f"anchors={reg.anchor_pairs_tested}): "
                f"yaw={reg.yaw_angle_deg:+.4f} deg, "
                f"horiz_dist={reg.horizontal_distance_m:.4f} m, "
                f"descent={reg.vertical_descent_m:.4f} m, "
                f"min_radial_clr={min(reg.selected.radial_clearances_m):.4f} m."
            ),
            details=details,
        )

    def _exec_phase1(params: _Phase1Params, sess: T10Session) -> ToolOutput:
        if sess.registration is None or sess.pad_features is None or sess.rocket_features is None:
            raise ValueError("Call solve_registration before execute_phase1_align.")
        reg = sess.registration
        if (
            not reg.feasible
            or reg.selected is None
            or reg.pivot_world_m is None
            or reg.rotation_axis is None
            or reg.yaw_angle_deg is None
            or reg.horizontal_translation_m is None
            or reg.horizontal_distance_m is None
            or reg.safety_lift_m is None
        ):
            raise ValueError(
                f"Cannot execute Phase 1 alignment for infeasible registration "
                f"({reg.failure_reason})."
            )
        sess.branches.fork(params.src, params.dst, note="phase1_above_pad_alignment")
        rocket = sess.branches.get_part(params.dst, sess.rocket_id)
        pad = sess.branches.get_part(params.dst, sess.pad_id)

        p1_trans = reg.horizontal_translation_m + reg.safety_lift_m * sess.up_axis
        aligned = _apply_rigid_rocket_transform(
            rocket, reg.pivot_world_m, reg.rotation_axis, reg.yaw_angle_deg, p1_trans
        )
        sess.branches.set_part(params.dst, aligned)

        vol, method = solid_intersection_volume_m3(
            aligned.vertices, aligned.faces, pad.vertices, pad.faces
        )
        proj = aligned.vertices @ sess.up_axis
        p1_min_h = float(proj.min())
        p1_max_h = float(proj.max())
        above_pad_clr = p1_min_h - sess.pad_features.pad_top_h_m
        strictly_above = above_pad_clr > 0.0
        collision_free = vol <= VOL_EPS

        details = {
            "branch_id": params.dst,
            "parent": params.src,
            "yaw_angle_deg": round(reg.yaw_angle_deg, 6),
            "horizontal_translation_m": [
                round(float(x), 6) for x in reg.horizontal_translation_m
            ],
            "horizontal_distance_m": round(reg.horizontal_distance_m, 6),
            "safety_lift_m": round(reg.safety_lift_m, 6),
            "phase1_min_h_m": round(p1_min_h, 6),
            "phase1_max_h_m": round(p1_max_h, 6),
            "clearance_above_pad_m": round(above_pad_clr, 6),
            "strictly_above_pad": strictly_above,
            "intersection_vol_m3": round(vol, 9),
            "collision_method": method,
            "collision_free": collision_free,
        }
        return ToolOutput(
            content=(
                f"Phase 1 ({params.dst}): aligned above pad (clearance={above_pad_clr:.4f} m, "
                f"collision_free={collision_free}, vol={vol:.6f} m^3)."
            ),
            details=details,
        )

    def _exec_phase2(params: _Phase2Params, sess: T10Session) -> ToolOutput:
        if sess.registration is None or sess.pad_features is None or sess.rocket_features is None:
            raise ValueError("Call execute_phase1_align before execute_phase2_descent.")
        reg = sess.registration
        if not reg.feasible or reg.selected is None or reg.vertical_descent_m is None:
            raise ValueError(
                f"Cannot execute Phase 2 descent for infeasible registration "
                f"({reg.failure_reason})."
            )
        pad_feat = sess.pad_features
        rkt_feat = sess.rocket_features
        up = sess.up_axis
        e1, e2, _ = _horizontal_basis(up)

        sess.branches.fork(params.src, params.dst, note="phase2_vertical_descent")
        p1_rocket = sess.branches.get_part(params.dst, sess.rocket_id)
        pad = sess.branches.get_part(params.dst, sess.pad_id)
        orig_rocket = sess.branches.get_part("main", sess.rocket_id)
        orig_pad = sess.branches.get_part("main", sess.pad_id)

        descent_m = reg.vertical_descent_m
        p1_min_h = float((p1_rocket.vertices @ up).min())
        min_pin_len = min(p.depth_or_length_m for p in rkt_feat.pins)

        # Build dense sample heights: uniform steps + critical pin-entry & contact heights
        h_entry = p1_min_h - pad_feat.pad_top_h_m
        critical_d = [
            0.0,
            h_entry,
            h_entry + 0.005,
            h_entry + 0.05,
            h_entry + 0.5 * min_pin_len,
            descent_m - 0.005,
            descent_m - 0.001,
            descent_m,
        ]
        uniform_d = list(np.linspace(0.0, descent_m, params.num_steps + 1))
        raw_ds = sorted(d for d in (uniform_d + critical_d) if -1e-9 <= d <= descent_m + 1e-9)
        sample_ds: list[float] = []
        for d in raw_ds:
            clamped = max(0.0, min(descent_m, float(d)))
            if not sample_ds or abs(clamped - sample_ds[-1]) > 1e-7:
                sample_ds.append(clamped)
        if abs(sample_ds[-1] - descent_m) > 1e-9:
            sample_ds.append(descent_m)

        max_inter_vol = 0.0
        collision_steps = 0
        final_vol = 0.0
        final_method = "aabb_disjoint"

        for d in sample_ds:
            v_step = p1_rocket.vertices - d * up[None, :]
            vol, method = solid_intersection_volume_m3(
                v_step, p1_rocket.faces, pad.vertices, pad.faces
            )
            if vol > max_inter_vol:
                max_inter_vol = vol
            if vol > VOL_EPS:
                collision_steps += 1
            if abs(d - descent_m) <= 1e-9:
                final_vol = vol
                final_method = method

        docked_verts = np.array(
            p1_rocket.vertices - descent_m * up[None, :], dtype=np.float64, copy=True
        )
        docked_verts.setflags(write=False)
        docked_rocket = RawPart(
            part_id=p1_rocket.part_id, vertices=docked_verts, faces=p1_rocket.faces
        )
        sess.branches.set_part(params.dst, docked_rocket)

        # Independently re-extract docked rocket bearing & pins at docked pose
        docked_feat = extract_rocket_pins(docked_rocket, up)
        if docked_feat is None:
            raise RuntimeError("Post-docking rocket feature extraction failed.")
        bearing_gap_m = abs(docked_feat.bearing_h_m - pad_feat.pad_top_h_m)

        # Independent mid-socket 2D slice check at docked pose (scales to arbitrary N pins)
        expected_pin_count = len(rkt_feat.pins)
        mid_sock_h = pad_feat.pad_top_h_m - 0.5 * min_pin_len
        docked_pin_polys = _horizontal_slice_polygons(docked_rocket, up, e1, e2, mid_sock_h)
        docked_pin_polys = [
            p
            for p in docked_pin_polys
            if not any(
                other is not p and Polygon(other.exterior).contains(p.centroid)
                for other in docked_pin_polys
            )
        ]
        if len(docked_pin_polys) != expected_pin_count:
            raise RuntimeError(
                f"Expected {expected_pin_count} docked pin cross-sections inside sockets, "
                f"found {len(docked_pin_polys)}."
            )

        docked_pin_checks: list[dict[str, Any]] = []
        all_docked_pins_inside = True
        for sock_idx in reg.selected.perm:
            sock = pad_feat.sockets[sock_idx]
            # Match docked pin polygon whose centroid is closest to this socket centroid
            best_pin = min(
                docked_pin_polys,
                key=lambda p: p.centroid.distance(sock.polygon.centroid),
            )
            outside = best_pin.difference(sock.polygon)
            strictly_in = outside.is_empty or float(outside.area) <= AREA_EPS
            rad_clr = (
                float(best_pin.distance(sock.polygon.boundary))
                if strictly_in
                else -float(math.sqrt(outside.area))
            )
            if not strictly_in or rad_clr <= 0.0:
                all_docked_pins_inside = False
            # Corresponding pin tip elevation from docked_feat
            matched_dp = min(
                docked_feat.pins,
                key=lambda dp: math.hypot(
                    dp.centroid_uv[0] - sock.centroid_uv[0],
                    dp.centroid_uv[1] - sock.centroid_uv[1],
                ),
            )
            tip_bottom_clr = matched_dp.bottom_h_m - sock.bottom_h_m
            docked_pin_checks.append(
                {
                    "socket_label": sock.label,
                    "pin_label": matched_dp.label,
                    "strictly_inside": strictly_in,
                    "radial_clearance_m": round(rad_clr, 6),
                    "tip_bottom_clearance_m": round(tip_bottom_clr, 6),
                    "centroid_offset_m": round(
                        float(best_pin.centroid.distance(sock.polygon.centroid)), 6
                    ),
                }
            )

        # Rigid-body invariance check (exact volume, area, height span, edge lengths, pad fixed)
        orig_m = mesh_volume_and_area(orig_rocket.vertices, orig_rocket.faces)
        dock_m = mesh_volume_and_area(docked_rocket.vertices, docked_rocket.faces)
        vol_diff = abs(float(dock_m["volume_m3"]) - float(orig_m["volume_m3"]))
        area_diff = abs(float(dock_m["surface_area_m2"]) - float(orig_m["surface_area_m2"]))
        orig_span = float((orig_rocket.vertices @ up).max() - (orig_rocket.vertices @ up).min())
        dock_span = float((docked_rocket.vertices @ up).max() - (docked_rocket.vertices @ up).min())
        height_span_diff = abs(dock_span - orig_span)
        edge_len_max_diff = _max_edge_length_diff(orig_rocket, docked_rocket)
        pad_max_disp = float(np.max(np.linalg.norm(pad.vertices - orig_pad.vertices, axis=1)))

        rigid_invariance_ok = (
            vol_diff <= 1e-5
            and area_diff <= 1e-5
            and height_span_diff <= 1e-5
            and edge_len_max_diff <= 1e-6
            and pad_max_disp == 0.0
        )

        details = {
            "branch_id": params.dst,
            "parent": params.src,
            "vertical_descent_m": round(descent_m, 6),
            "steps_checked": len(sample_ds),
            "collision_steps": collision_steps,
            "max_intersection_vol_m3": round(max_inter_vol, 9),
            "final_intersection_vol_m3": round(final_vol, 9),
            "final_collision_method": final_method,
            "full_descent_collision_free": (collision_steps == 0 and max_inter_vol <= VOL_EPS),
            "docked_bearing_h_m": round(docked_feat.bearing_h_m, 6),
            "pad_top_h_m": round(pad_feat.pad_top_h_m, 6),
            "bearing_gap_m": round(bearing_gap_m, 6),
            "len_tol_m": LEN_TOL,
            "bearing_contact_ok": bearing_gap_m <= LEN_TOL,
            "all_docked_pins_inside": all_docked_pins_inside,
            "min_radial_clearance_m": round(
                min(c["radial_clearance_m"] for c in docked_pin_checks), 6
            ),
            "min_tip_bottom_clearance_m": round(
                min(c["tip_bottom_clearance_m"] for c in docked_pin_checks), 6
            ),
            "docked_pin_checks": docked_pin_checks,
            "rocket_volume_m3": round(float(dock_m["volume_m3"]), 6),
            "rocket_volume_diff_m3": round(vol_diff, 9),
            "rocket_area_diff_m2": round(area_diff, 9),
            "rocket_height_span_diff_m": round(height_span_diff, 9),
            "rocket_edge_len_max_diff_m": round(edge_len_max_diff, 9),
            "pad_max_vertex_disp_m": round(pad_max_disp, 9),
            "rigid_invariance_ok": rigid_invariance_ok,
        }
        sess.descent_report = details
        return ToolOutput(
            content=(
                f"Phase 2 ({params.dst}): descent={descent_m:.4f} m across {len(sample_ds)} steps, "
                f"collision_steps={collision_steps}, bearing_gap={bearing_gap_m:.6f} m, "
                f"all_pins_inside={all_docked_pins_inside}, rigid_ok={rigid_invariance_ok}."
            ),
            details=details,
        )

    def _exec_export_validate(params: _ExportValidateParams, sess: T10Session) -> ToolOutput:
        docked = sess.branches.get_part(params.branch_id, sess.rocket_id)
        pad = sess.branches.get_part(params.branch_id, sess.pad_id)
        orig_rocket = sess.branches.get_part("main", sess.rocket_id)
        orig_pad = sess.branches.get_part("main", sess.pad_id)

        rkt_path = export_part_glb(
            docked, sess.out_dir / params.rocket_glb_name, up_axis=sess.up_axis
        )
        asm_path = sess.out_dir / params.assembly_glb_name
        export_parts_glb(
            [replace(docked, part_id="rocket_docked"), replace(pad, part_id="launchpad")],
            asm_path,
            up_axis=sess.up_axis,
        )

        up_list = list(GLTF_UP_AXIS)
        reloaded = validate_glb_batch_in_subprocess(
            [
                {"glb_path": str(rkt_path), "up_axis": up_list},
                {"glb_path": str(asm_path), "up_axis": up_list},
            ]
        )
        rel_rkt = _sanitize_reload_report(reloaded[0], params.rocket_glb_name)
        rel_asm = _sanitize_reload_report(reloaded[1], params.assembly_glb_name)

        orig_rkt_m = mesh_volume_and_area(orig_rocket.vertices, orig_rocket.faces)
        orig_pad_m = mesh_volume_and_area(orig_pad.vertices, orig_pad.faces)
        orig_rkt_vol = float(orig_rkt_m["volume_m3"])
        orig_rkt_area = float(orig_rkt_m["surface_area_m2"])
        orig_pad_vol = float(orig_pad_m["volume_m3"])
        orig_rkt_span = float(
            (orig_rocket.vertices @ sess.up_axis).max()
            - (orig_rocket.vertices @ sess.up_axis).min()
        )
        expected_asm_vol = orig_rkt_vol + orig_pad_vol
        vol_diff_rkt = abs(float(rel_rkt["volume_m3"]) - orig_rkt_vol)
        area_diff_rkt = abs(float(rel_rkt["surface_area_m2"]) - orig_rkt_area)
        span_diff_rkt = abs(float(rel_rkt["height_span_m"]) - orig_rkt_span)
        vol_diff_asm = abs(float(rel_asm["volume_m3"]) - expected_asm_vol)

        rkt_ok = (
            bool(rel_rkt["watertight"])
            and int(rel_rkt["boundary_edges"]) == 0
            and int(rel_rkt["non_manifold_edges"]) == 0
            and int(rel_rkt["duplicate_faces"]) == 0
            and vol_diff_rkt <= 1e-4
            and area_diff_rkt <= 1e-4
            and span_diff_rkt <= 1e-4
        )
        asm_ok = (
            bool(rel_asm["watertight"])
            and int(rel_asm["boundary_edges"]) == 0
            and int(rel_asm["non_manifold_edges"]) == 0
            and int(rel_asm["duplicate_faces"]) == 0
            and vol_diff_asm <= 1e-4
        )

        details = {
            "branch_id": params.branch_id,
            "rocket_glb_name": params.rocket_glb_name,
            "assembly_glb_name": params.assembly_glb_name,
            "rocket_reloaded": rel_rkt,
            "assembly_reloaded": rel_asm,
            "orig_rocket_volume_m3": round(orig_rkt_vol, 6),
            "orig_pad_volume_m3": round(orig_pad_vol, 6),
            "expected_assembly_volume_m3": round(expected_asm_vol, 6),
            "volume_diff_rocket_m3": round(vol_diff_rkt, 6),
            "area_diff_rocket_m2": round(area_diff_rkt, 6),
            "height_span_diff_rocket_m": round(span_diff_rkt, 6),
            "volume_diff_assembly_m3": round(vol_diff_asm, 6),
            "rocket_reload_ok": rkt_ok,
            "assembly_reload_ok": asm_ok,
        }
        sess.export_report = details
        return ToolOutput(
            content=(
                f"Subprocess reload verified: {params.rocket_glb_name} "
                f"(watertight={rel_rkt['watertight']}, vol={rel_rkt['volume_m3']:.5f} m^3), "
                f"{params.assembly_glb_name} "
                f"(watertight={rel_asm['watertight']}, vol={rel_asm['volume_m3']:.5f} m^3)."
            ),
            details=details,
        )

    return [
        AgentTool(
            name="inspect_pin_socket_features",
            label="Inspect Pin & Socket Features",
            description=(
                "Extract launchpad top surface, recessed sockets, rocket bearing surface, "
                "centerline pivot, and protruding bottom pins purely from 3D mesh geometry."
            ),
            params=_EmptyParams,
            execute=_exec_inspect,
            mutates=False,
        ),
        AgentTool(
            name="solve_registration",
            label="Solve Pin-Socket Registration",
            description=(
                "Solve rigid N-pin to M-socket registration in polynomial time via "
                "anchor-pair distance-invariant pruning, 2D Kabsch refinement, strict "
                "2D containment, and 3D boolean collision verification."
            ),
            params=_EmptyParams,
            execute=_exec_solve_reg,
            mutates=False,
        ),
        AgentTool(
            name="execute_phase1_align",
            label="Phase 1 Above-Pad Alignment",
            description=(
                "Fork branch from main, apply yaw rotation and horizontal translation strictly "
                "above pad top surface, and verify zero collision."
            ),
            params=_Phase1Params,
            execute=_exec_phase1,
            mutates=True,
        ),
        AgentTool(
            name="execute_phase2_descent",
            label="Phase 2 Vertical Descent & Collision Sweep",
            description=(
                "Fork branch from Phase 1, sweep vertical descent to bearing contact with "
                "continuous 3D boolean collision checking, post-docking pin/socket containment, "
                "and rigid-body invariance verification."
            ),
            params=_Phase2Params,
            execute=_exec_phase2,
            mutates=True,
        ),
        AgentTool(
            name="export_and_validate_glbs",
            label="Export & Subprocess Validate GLBs",
            description=(
                "Export docked rocket and combined assembly GLBs and reload-verify topology "
                "and volumes in a fresh Python subprocess."
            ),
            params=_ExportValidateParams,
            execute=_exec_export_validate,
            mutates=False,
        ),
        make_finish_tool(),
    ]


# ---- Task 10 main entry point ----


def run_t10(
    *,
    scene: RawScene | None = None,
    zip_path: Path | None = None,
    out_dir: Path,
    variant: str = "standard",
    seed: int = 42,
    replay_trace: Path | None = None,
) -> dict[str, Any]:
    """Run Task 10 (polynomial-time N-pin registration, two-phase docking, GLB reload check)."""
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
    rocket_id, pad_id = find_model_b_parts(scene, facts)

    session = T10Session(
        scene=scene,
        facts=facts,
        branches=BranchStore(scene),
        up_axis=up,
        rocket_id=rocket_id,
        pad_id=pad_id,
        out_dir=out_dir,
    )
    (out_dir / "facts.json").write_text(facts.to_json(), encoding="utf-8")

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)
    tools = _make_t10_tools()

    verify_hashes: dict[str, str] | None = None
    if replay_trace is not None:
        provider: Any = ReplayProvider(replay_trace)
        verify_hashes = provider.expected_details_hashes
        mode_label = "replay"
    else:

        class _DynamicT10Provider:
            def __init__(self) -> None:
                self._step = 0

            def complete(self, _model: str, ctx_in: Context) -> AssistantMessage:
                self._step += 1
                if self._step == 1:
                    return AssistantMessage(
                        text="Inspecting Model B rocket pins and launchpad recessed sockets.",
                        tool_calls=(
                            ToolCall(
                                call_id="c1",
                                name="inspect_pin_socket_features",
                                arguments={},
                            ),
                        ),
                        model="scripted-t10",
                    )
                if self._step == 2:
                    return AssistantMessage(
                        text=(
                            "Solving pin-to-socket rigid registration via polynomial-time "
                            "anchor-pair pruning."
                        ),
                        tool_calls=(
                            ToolCall(
                                call_id="c2",
                                name="solve_registration",
                                arguments={},
                            ),
                        ),
                        model="scripted-t10",
                    )
                if self._step == 3:
                    det_map = {
                        m.call_id: m.details
                        for m in ctx_in.messages
                        if hasattr(m, "call_id") and hasattr(m, "details")
                    }
                    d2 = det_map["c2"]
                    if not bool(d2.get("feasible", False)):
                        d1 = det_map["c1"]
                        rkt_d = d1["rocket"]
                        pad_d = d1["pad"]
                        report_md = (
                            f"# Task 10 刚体配准不可行诊断报告（{variant}）\n\n"
                            "## 1. 纯几何定位与特征提取\n"
                            f"- 匿名识别：运动件 `{d1['rocket_id']}`"
                            f"（支承面标高 {float(rkt_d['bearing_h_m']):.4f} m，"
                            f"底部 {len(rkt_d['pins'])} 根定位销），"
                            f"基座 `{d1['pad_id']}`"
                            f"（顶面标高 {float(pad_d['pad_top_h_m']):.4f} m，"
                            f"顶部 {len(pad_d['sockets'])} 个内凹销孔） [#c1]\n\n"
                            "## 2. 多项式锚点对剪枝配准结论\n"
                            f"- 算法：`{d2['algorithm']}`，可行性：`feasible={d2['feasible']}`，"
                            f"失败原因：`{d2['failure_reason']}` [#c2]\n"
                            f"- 剪枝统计：检测锚点对 {int(d2['anchor_pairs_tested'])} 组，"
                            f"距离剪枝 {int(d2['distance_pruned'])} 组，"
                            f"传播拒绝 {int(d2['propagation_rejected'])} 组，"
                            f"评估唯一候选 {int(d2['unique_assignments_evaluated'])} 组，"
                            f"有效解 {int(d2['valid_count'])} 组 [#c2]\n"
                        )
                        return AssistantMessage(
                            text="Registration is infeasible; submitting diagnostic report.",
                            tool_calls=(
                                ToolCall(
                                    call_id="c3",
                                    name="finish",
                                    arguments={
                                        "summary": (
                                            f"t10 ({variant}): infeasible "
                                            f"({d2['failure_reason']})"
                                        ),
                                        "report": report_md,
                                    },
                                ),
                            ),
                            model="scripted-t10",
                        )
                    return AssistantMessage(
                        text="Executing Phase 1 above-pad yaw rotation and horizontal alignment.",
                        tool_calls=(
                            ToolCall(
                                call_id="c3",
                                name="execute_phase1_align",
                                arguments={"src": "main", "dst": "phase1_aligned"},
                            ),
                        ),
                        model="scripted-t10",
                    )
                if self._step == 4:
                    return AssistantMessage(
                        text="Executing Phase 2 vertical descent with continuous collision sweep.",
                        tool_calls=(
                            ToolCall(
                                call_id="c4",
                                name="execute_phase2_descent",
                                arguments={
                                    "src": "phase1_aligned",
                                    "dst": "phase2_docked",
                                    "num_steps": 40,
                                },
                            ),
                        ),
                        model="scripted-t10",
                    )
                if self._step == 5:
                    return AssistantMessage(
                        text="Exporting docked GLBs and verifying reload in a fresh subprocess.",
                        tool_calls=(
                            ToolCall(
                                call_id="c5",
                                name="export_and_validate_glbs",
                                arguments={
                                    "branch_id": "phase2_docked",
                                    "rocket_glb_name": "rocket_docked.glb",
                                    "assembly_glb_name": "rocket_launchpad_docked.glb",
                                },
                            ),
                        ),
                        model="scripted-t10",
                    )

                det_map = {
                    m.call_id: m.details
                    for m in ctx_in.messages
                    if hasattr(m, "call_id") and hasattr(m, "details")
                }
                d1 = det_map["c1"]
                d2 = det_map["c2"]
                d3 = det_map["c3"]
                d4 = det_map["c4"]
                d5 = det_map["c5"]

                piv = d2["pivot_world_m"]
                rot_ax = d2["rotation_axis"]
                ht = d2["horizontal_translation_m"]
                rel_rkt = d5["rocket_reloaded"]
                rel_asm = d5["assembly_reloaded"]

                mapping_rows = []
                for pair in d2["selected_mapping"]:
                    p0, p1_d = float(pair["pin_dims_m"][0]), float(pair["pin_dims_m"][1])
                    s0, s1_d = float(pair["socket_dims_m"][0]), float(pair["socket_dims_m"][1])
                    mapping_rows.append(
                        f"| `{pair['pin_label']}` -> `{pair['socket_label']}` "
                        f"| {p0:.3f} x {p1_d:.3f} m ({float(pair['pin_area_m2']):.6f} m²) "
                        f"| {s0:.3f} x {s1_d:.3f} m ({float(pair['socket_area_m2']):.6f} m²) "
                        f"| {float(pair['radial_clearance_m']):.4f} m "
                        f"| {float(pair['tip_bottom_clearance_m']):.4f} m [#c2] |"
                    )

                rkt_d = d1["rocket"]
                pad_d = d1["pad"]
                n_pins = len(rkt_d["pins"])
                n_sockets = len(pad_d["sockets"])
                report_md = (
                    f"# Task 10 模型 B 火箭与发射台非对称定位销精密对接报告（{variant}）\n\n"
                    "## 1. 纯几何定位与特征提取\n"
                    f"- 匿名识别：火箭 `{d1['rocket_id']}`"
                    f"（支承面标高 {float(rkt_d['bearing_h_m']):.4f} m，"
                    f"支承面积 {float(rkt_d['bearing_surface_area_m2']):.4f} m²，"
                    f"底部 {n_pins} 根定位销），"
                    f"发射台 `{d1['pad_id']}`"
                    f"（顶面标高 {float(pad_d['pad_top_h_m']):.4f} m，"
                    f"顶面面积 {float(pad_d['top_surface_area_m2']):.4f} m²，"
                    f"顶部 {n_sockets} 个内凹销孔） [#c1]\n\n"
                    "## 2. 多项式锚点对剪枝刚体配准\n"
                    f"- 算法：`{d2['algorithm']}`；检测锚点对 {int(d2['anchor_pairs_tested'])} 组，"
                    f"距离剪枝 {int(d2['distance_pruned'])} 组，"
                    f"传播拒绝 {int(d2['propagation_rejected'])} 组，"
                    f"评估唯一候选 {int(d2['unique_assignments_evaluated'])} 组，"
                    f"仅 {int(d2['valid_bijection_count'])} 组同时满足全部 {n_pins} 销严格落入孔内"
                    "且三维布尔零穿透，"
                    f"质心配准 RMS={float(d2['centroid_rms_m']):.6f} m [#c2]\n"
                    f"- 参考轴：过火箭机身中心线支承面点 "
                    f"({float(piv[0]):.4f}, {float(piv[1]):.4f}, {float(piv[2]):.4f}) m、"
                    "方向沿场景竖直轴 "
                    f"({float(rot_ax[0]):.4f}, {float(rot_ax[1]):.4f}, "
                    f"{float(rot_ax[2]):.4f}) [#c2]\n"
                    f"- 偏航角：{float(d2['yaw_angle_deg']):.4f}°（绕 `+up` 右手定则） [#c2]\n"
                    f"- 水平平移向量："
                    f"({float(ht[0]):.4f}, {float(ht[1]):.4f}, {float(ht[2]):.4f}) m，"
                    f"水平位移距离 {float(d2['horizontal_distance_m']):.4f} m [#c2]\n"
                    f"- 垂直下降距离：{float(d2['vertical_descent_m']):.4f} m"
                    f"（安全抬升 {float(d2['safety_lift_m']):.4f} m） [#c2]\n\n"
                    "| 销-孔对应 | 销截面尺寸（面积） | 孔截面尺寸（面积） "
                    "| 径向间隙 | 孔底间隙 |\n"
                    "|---|---|---|---|---|\n"
                    + "\n".join(mapping_rows)
                    + "\n\n## 3. 两阶段运动与全程连续碰撞验收\n"
                    f"- Phase 1（发射台上方水平对准，分支 `{d3['branch_id']}`）："
                    f"销底高出发射台顶面 {float(d3['clearance_above_pad_m']):.4f} m，"
                    f"布尔相交体积 {float(d3['intersection_vol_m3']):.6f} m³，零碰撞 [#c3]\n"
                    f"- Phase 2（垂直下降对接，分支 `{d4['branch_id']}`）："
                    f"沿 `-up` 下降 {float(d4['vertical_descent_m']):.4f} m，"
                    f"全程采样 {int(d4['steps_checked'])} 个高度"
                    "（含入孔瞬间、孔中段与贴合前 1 mm），"
                    f"最大相交体积 {float(d4['max_intersection_vol_m3']):.6f} m³，"
                    f"碰撞步数 {int(d4['collision_steps'])} [#c4]\n"
                    f"- 终态贴合与间隙：支承面间隙 {float(d4['bearing_gap_m']):.6f} m"
                    f"（<= {float(d4['len_tol_m']):.3f} m），"
                    f"最小径向间隙 {float(d4['min_radial_clearance_m']):.4f} m，"
                    f"最小孔底间隙 {float(d4['min_tip_bottom_clearance_m']):.4f} m [#c4]\n"
                    f"- 刚体不变性：火箭体积变化 {float(d4['rocket_volume_diff_m3']):.6f} m³、"
                    f"边长最大偏差 {float(d4['rocket_edge_len_max_diff_m']):.6f} m、"
                    f"发射台最大顶点位移 {float(d4['pad_max_vertex_disp_m']):.6f} m [#c4]\n\n"
                    "## 4. GLB 导出与独立进程重读验收\n"
                    f"- `{d5['rocket_glb_name']}`：watertight={rel_rkt['watertight']}，"
                    f"边界边 {int(rel_rkt['boundary_edges'])}，"
                    f"重复面 {int(rel_rkt['duplicate_faces'])}，"
                    f"重读体积 {float(rel_rkt['volume_m3']):.6f} m³"
                    f"（偏差 {float(d5['volume_diff_rocket_m3']):.6f} m³） [#c5]\n"
                    f"- `{d5['assembly_glb_name']}`：watertight={rel_asm['watertight']}，"
                    f"边界边 {int(rel_asm['boundary_edges'])}，"
                    f"重复面 {int(rel_asm['duplicate_faces'])}，"
                    f"重读合体体积 {float(rel_asm['volume_m3']):.6f} m³"
                    f"（偏差 {float(d5['volume_diff_assembly_m3']):.6f} m³） [#c5]\n"
                )
                return AssistantMessage(
                    text="Submitting verified Task 10 docking report.",
                    tool_calls=(
                        ToolCall(
                            call_id="c6",
                            name="finish",
                            arguments={
                                "summary": (
                                    f"t10 ({variant}): yaw={float(d2['yaw_angle_deg']):+.2f}deg, "
                                    f"horiz={float(d2['horizontal_distance_m']):.4f}m, "
                                    f"descent={float(d2['vertical_descent_m']):.4f}m, "
                                    f"min_clr={float(d4['min_radial_clearance_m']):.4f}m"
                                ),
                                "report": report_md,
                            },
                        ),
                    ),
                    model="scripted-t10",
                )

        provider = _DynamicT10Provider()
        mode_label = "scripted"

    ctx = Context(
        system_prompt=(
            "You are AI-Geometry Agent. Register Model B rocket to launchpad purely from 3D "
            "pin/socket geometry, execute two-phase collision-free docking on forked branches, "
            "export GLBs, verify via subprocess reload, and cite exact [#call_id] provenance."
        ),
        messages=[
            UserMessage.from_text(
                "Perform asymmetric pin-socket precision docking of Model B rocket onto launchpad "
                "with full-descent collision verification and GLB reload validation."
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
        raise RuntimeError(f"Task 10 failed: {res.stop_reason}")

    (out_dir / "report.md").write_text(res.finish_report, encoding="utf-8")
    provenance = verify_report_provenance(res.finish_report, trace_path)

    reg_det = next(
        det
        for cid, det in res.tool_details_by_call_id.items()
        if res.tool_names_by_call_id.get(cid) == "solve_registration"
    )
    p1_det = next(
        (
            det
            for cid, det in res.tool_details_by_call_id.items()
            if res.tool_names_by_call_id.get(cid) == "execute_phase1_align"
        ),
        None,
    )
    p2_det = next(
        (
            det
            for cid, det in res.tool_details_by_call_id.items()
            if res.tool_names_by_call_id.get(cid) == "execute_phase2_descent"
        ),
        None,
    )
    exp_det = next(
        (
            det
            for cid, det in res.tool_details_by_call_id.items()
            if res.tool_names_by_call_id.get(cid) == "export_and_validate_glbs"
        ),
        None,
    )

    reg_feasible = bool(reg_det.get("feasible", False))
    passed = (
        reg_feasible
        and int(reg_det["valid_bijection_count"]) >= 1
        and p1_det is not None
        and p2_det is not None
        and exp_det is not None
        and bool(p1_det["collision_free"])
        and bool(p1_det["strictly_above_pad"])
        and bool(p2_det["full_descent_collision_free"])
        and bool(p2_det["bearing_contact_ok"])
        and bool(p2_det["all_docked_pins_inside"])
        and float(p2_det["min_radial_clearance_m"]) > 0.0
        and bool(p2_det["rigid_invariance_ok"])
        and bool(exp_det["rocket_reload_ok"])
        and bool(exp_det["assembly_reload_ok"])
    )

    if reg_feasible:
        reference_str = (
            f"polynomial_match({reg_det['valid_count']}/"
            f"{reg_det['unique_assignments_evaluated']}), "
            f"yaw={float(reg_det['yaw_angle_deg']):+.3f}deg, "
            f"descent={float(reg_det['vertical_descent_m']):.3f}m, "
            f"gap<=1mm, 0_collision, watertight_reload"
        )
        failure_reason = "" if passed else "t10_verification_failed"
    else:
        reference_str = f"infeasible({reg_det.get('failure_reason')})"
        failure_reason = str(reg_det.get("failure_reason") or "registration_infeasible")

    record = {
        "task": "t10",
        "variant": variant,
        "mode": mode_label,
        "model": mode_label,
        "run_id": out_dir.name,
        "turns": res.turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "rocket_id": rocket_id,
        "pad_id": pad_id,
        "feasible": reg_feasible,
        "registration": reg_det,
        "phase1": p1_det,
        "phase2": p2_det,
        "exports": exp_det,
        "provenance": provenance,
        "reference": reference_str,
        "passed_acceptance": passed,
        "failure_reason": failure_reason,
    }
    (out_dir / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return record
