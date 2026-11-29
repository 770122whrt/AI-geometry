"""Room local coordinate frame (origin, u, v, up) derived purely from floor and wall geometry."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from shapely.geometry import Polygon

from aigeo.io import RawPart
from aigeo.kernel import (
    LEN_TOL,
    NORMAL_DOT_TOL,
    footprint_center_uv,
    project_mesh_footprint,
    project_points_uv,
)


@dataclass(frozen=True)
class RoomFrame:
    """Right-handed local room frame (SI units: meters).

    Convention (FAQ #2):
      - up_axis: perpendicular to floor, pointing into room.
      - v_axis: from open front floor boundary toward back wall (depth direction).
      - u_axis: v_axis x up_axis, from left wall inner face toward right wall (width direction).
      - origin: intersection of left wall inner face (u=0), front floor edge (v=0), floor top (h=0).
    """

    origin: NDArray[np.float64]
    u_axis: NDArray[np.float64]
    v_axis: NDArray[np.float64]
    up_axis: NDArray[np.float64]
    net_width_m: float
    net_depth_m: float
    wall_height_m: float
    left_wall_id: str | None
    right_wall_id: str | None
    back_wall_id: str | None
    front_wall_id: str | None
    frame_ambiguity: str | None = None

    def world_to_local(self, points: NDArray[np.float64]) -> NDArray[np.float64]:
        """Transform world points (N, 3) into room local coordinates (u, v, h) in meters."""
        rel = np.asarray(points, dtype=np.float64) - self.origin
        basis = np.vstack([self.u_axis, self.v_axis, self.up_axis])
        return rel @ basis.T

    def local_to_world(self, uvh: NDArray[np.float64]) -> NDArray[np.float64]:
        """Transform room local coordinates (u, v, h) into world coordinates in meters."""
        basis = np.vstack([self.u_axis, self.v_axis, self.up_axis])
        return self.origin + np.asarray(uvh, dtype=np.float64) @ basis

    def to_dict(self) -> dict:
        """Serialize frame to JSON-compatible dict."""
        return {
            "origin": [round(float(x), 6) for x in self.origin],
            "u_axis": [round(float(x), 6) for x in self.u_axis],
            "v_axis": [round(float(x), 6) for x in self.v_axis],
            "up_axis": [round(float(x), 6) for x in self.up_axis],
            "net_width_m": round(self.net_width_m, 6),
            "net_depth_m": round(self.net_depth_m, 6),
            "wall_height_m": round(self.wall_height_m, 6),
            "left_wall_id": self.left_wall_id,
            "right_wall_id": self.right_wall_id,
            "back_wall_id": self.back_wall_id,
            "front_wall_id": self.front_wall_id,
            "frame_ambiguity": self.frame_ambiguity,
        }


def _orthonormal_plane_basis(
    up: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Build an arbitrary deterministic right-handed basis (e1, e2) orthogonal to up."""
    u = up / np.linalg.norm(up)
    # Pick coordinate axis least aligned with up
    ref = np.array([1.0, 0.0, 0.0]) if abs(float(u[0])) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(ref, u)
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    e2 = e2 / np.linalg.norm(e2)
    return e1, e2


def _floor_rectangle_edges(
    floor: RawPart,
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    origin0: NDArray[np.float64],
) -> list[tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]]:
    """Return 4 floor boundary edges as (p0_2d, p1_2d, inward_normal_2d)."""
    fp = project_mesh_footprint(floor.vertices, floor.faces, origin0, e1, e2)
    rect = fp.minimum_rotated_rectangle
    if not isinstance(rect, Polygon):
        raise ValueError("Floor footprint did not yield a rectangular bounding polygon.")
    coords = np.asarray(rect.exterior.coords[:-1], dtype=np.float64)
    center = coords.mean(axis=0)

    edges: list[tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]] = []
    for i in range(4):
        p0 = coords[i]
        p1 = coords[(i + 1) % 4]
        edge_vec = p1 - p0
        length = float(np.linalg.norm(edge_vec))
        if length < LEN_TOL:
            continue
        tangent = edge_vec / length
        n_cand = np.array([-tangent[1], tangent[0]], dtype=np.float64)
        mid = 0.5 * (p0 + p1)
        if float(np.dot(center - mid, n_cand)) < 0.0:
            n_cand = -n_cand
        edges.append((p0, p1, n_cand))
    if len(edges) != 4:
        raise ValueError(f"Expected 4 floor rectangle edges, got {len(edges)}.")
    return edges


def build_room_frame(
    floor: RawPart,
    walls: Sequence[RawPart],
    up_axis: NDArray[np.float64],
) -> RoomFrame:
    """Derive room local coordinate frame (u, v, up) purely from floor and wall meshes.

    Handles standard 3-wall rooms (1 open front edge) and reserves a frame_ambiguity
    branch for 4-wall closed rooms (plan D11).
    """
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    floor_h = floor.vertices @ up
    floor_top_h = float(floor_h.max())
    origin0 = floor.vertices.mean(axis=0)
    origin0 = origin0 + (floor_top_h - float(origin0 @ up)) * up

    e1, e2 = _orthonormal_plane_basis(up)
    edges = _floor_rectangle_edges(floor, e1, e2, origin0)

    # Match each wall to the floor edge whose boundary it sits along
    floor_edge_lens = [float(np.linalg.norm(p1 - p0)) for p0, p1, _ in edges]
    min_floor_span = min(floor_edge_lens) if floor_edge_lens else 1.0
    max_wall_inset = max(0.35, min(0.60, 0.25 * min_floor_span))

    edge_walls: list[list[RawPart]] = [[], [], [], []]
    for wall in walls:
        pts_2d = project_points_uv(wall.vertices, origin0, e1, e2)
        w_center = pts_2d.mean(axis=0)
        best_edge_idx = -1
        best_score = np.inf
        for idx, (p0, p1, n_in) in enumerate(edges):
            # Signed distance of wall points along inward normal from the floor edge
            signed_d = (pts_2d - p0) @ n_in
            # A wall sitting outside/flush with edge has inner face near 0;
            # a wall resting on top of floor has outer face near 0 and inner face <= thickness.
            inner_gap = abs(float(signed_d.max()))
            outer_gap = abs(float(signed_d.min()))
            edge_gap = min(inner_gap, outer_gap)
            if inner_gap > max_wall_inset:
                continue
            # Wall thin direction should align with n_in: span along n_in < span along edge
            t_vec = (p1 - p0) / np.linalg.norm(p1 - p0)
            span_n = float(signed_d.max() - signed_d.min())
            span_t = float(((pts_2d - p0) @ t_vec).max() - ((pts_2d - p0) @ t_vec).min())
            if span_n >= span_t:
                continue
            # Also verify center sits outside or near edge (not across the room)
            c_signed = float((w_center - p0) @ n_in)
            if c_signed > max_wall_inset:
                continue
            if edge_gap < best_score:
                best_score = edge_gap
                best_edge_idx = idx
        if best_edge_idx >= 0:
            edge_walls[best_edge_idx].append(wall)

    open_edges = [i for i, ws in enumerate(edge_walls) if len(ws) == 0]
    ambiguity: str | None = None
    if len(open_edges) == 1:
        front_idx = open_edges[0]
    elif len(open_edges) == 0:
        # Four-wall closed room: disambiguate via unique entrance door wall if present
        from aigeo.facts.relations import detect_slab_through_openings

        door_edge_indices: list[int] = []
        for idx, ws in enumerate(edge_walls):
            if any(
                any(op.touches_slab_bottom for op in detect_slab_through_openings(w, up))
                for w in ws
            ):
                door_edge_indices.append(idx)
        if len(door_edge_indices) == 1:
            front_idx = door_edge_indices[0]
            ambiguity = "four_walls_anchored_to_door_wall"
        else:
            ambiguity = "four_walls_no_open_side"
            front_idx = 0
    else:
        ambiguity = f"unexpected_open_edge_count:{len(open_edges)}"
        front_idx = open_edges[0]

    front_p0, _front_p1, front_n_in = edges[front_idx]
    v_axis = front_n_in[0] * e1 + front_n_in[1] * e2
    v_axis = v_axis / np.linalg.norm(v_axis)
    # Looking along v_axis with up upward: right-hand horizontal vector is v x up
    u_axis = np.cross(v_axis, up)
    u_axis = u_axis / np.linalg.norm(u_axis)
    # Re-orthogonalize v_axis
    v_axis = np.cross(up, u_axis)
    v_axis = v_axis / np.linalg.norm(v_axis)

    # Identify left, right, back, front walls by matching edge inward normals against +/-u, +/-v
    def _edge_wall_id_for_inward(
        target_dir_3d: NDArray[np.float64],
    ) -> tuple[str | None, RawPart | None]:
        t2d = np.array([float(target_dir_3d @ e1), float(target_dir_3d @ e2)], dtype=np.float64)
        for idx, (_p0, _p1, n_in) in enumerate(edges):
            if float(np.dot(n_in, t2d)) >= NORMAL_DOT_TOL:
                if edge_walls[idx]:
                    return edge_walls[idx][0].part_id, edge_walls[idx][0]
                return None, None
        return None, None

    left_id, left_wall = _edge_wall_id_for_inward(u_axis)
    right_id, right_wall = _edge_wall_id_for_inward(-u_axis)
    back_id, back_wall = _edge_wall_id_for_inward(-v_axis)
    front_id, front_wall = _edge_wall_id_for_inward(v_axis)

    # Exact origin from floor top (h=0), front wall/floor edge (v=0), left wall inner face (u=0)
    floor_u = floor.vertices @ u_axis
    floor_v = floor.vertices @ v_axis
    u_left = (
        float((left_wall.vertices @ u_axis).max())
        if left_wall is not None
        else float(floor_u.min())
    )
    u_right = (
        float((right_wall.vertices @ u_axis).min())
        if right_wall is not None
        else float(floor_u.max())
    )
    v_front = (
        float((front_wall.vertices @ v_axis).max())
        if front_wall is not None
        else float(floor_v.min())
    )
    v_back = (
        float((back_wall.vertices @ v_axis).min())
        if back_wall is not None
        else float(floor_v.max())
    )

    origin = u_left * u_axis + v_front * v_axis + floor_top_h * up

    wall_heights = [float((w.vertices @ up).max()) - floor_top_h for w in walls]
    wall_height_m = float(max(wall_heights)) if wall_heights else 0.0

    return RoomFrame(
        origin=origin,
        u_axis=u_axis,
        v_axis=v_axis,
        up_axis=up,
        net_width_m=u_right - u_left,
        net_depth_m=v_back - v_front,
        wall_height_m=wall_height_m,
        left_wall_id=left_id,
        right_wall_id=right_id,
        back_wall_id=back_id,
        front_wall_id=front_id,
        frame_ambiguity=ambiguity,
    )


def place_part_at_uv(
    part: RawPart,
    frame: RoomFrame,
    target_u_m: float,
    target_v_m: float,
) -> RawPart:
    """Translate a copy of part so its (u, v) footprint center is (target_u_m, target_v_m)
    and its lowest point rests on floor top (h=0), preserving shape and orientation (FAQ #6).
    """
    fp = project_mesh_footprint(part.vertices, part.faces, frame.origin, frame.u_axis, frame.v_axis)
    cur_u, cur_v = footprint_center_uv(fp)
    cur_h_min = float(((part.vertices - frame.origin) @ frame.up_axis).min())

    delta = (
        (target_u_m - cur_u) * frame.u_axis
        + (target_v_m - cur_v) * frame.v_axis
        + (0.0 - cur_h_min) * frame.up_axis
    )
    new_verts = np.array(part.vertices + delta[None, :], dtype=np.float64, copy=True)
    new_verts.setflags(write=False)
    return RawPart(part_id=part.part_id, vertices=new_verts, faces=part.faces)


def translate_part_uv(
    part: RawPart,
    frame: RoomFrame,
    du_m: float,
    dv_m: float,
    *,
    keep_on_floor: bool = True,
) -> RawPart:
    """Translate a copy of part by (du_m, dv_m) in room frame (u, v) coordinates (meters)."""
    dh = 0.0
    if keep_on_floor:
        cur_h_min = float(((part.vertices - frame.origin) @ frame.up_axis).min())
        dh = -cur_h_min
    delta = du_m * frame.u_axis + dv_m * frame.v_axis + dh * frame.up_axis
    new_verts = np.array(part.vertices + delta[None, :], dtype=np.float64, copy=True)
    new_verts.setflags(write=False)
    return RawPart(part_id=part.part_id, vertices=new_verts, faces=part.faces)


def rotate_part_around_axis(
    part: RawPart,
    pivot: NDArray[np.float64],
    axis: NDArray[np.float64],
    angle_deg: float,
) -> RawPart:
    """Rigidly rotate a RawPart around (pivot, axis) by angle_deg (degrees, right-hand rule)."""
    from scipy.spatial.transform import Rotation

    ax = np.asarray(axis, dtype=np.float64)
    ax = ax / np.linalg.norm(ax)
    piv = np.asarray(pivot, dtype=np.float64)
    rot = Rotation.from_rotvec(np.deg2rad(angle_deg) * ax).as_matrix()
    new_verts = np.array((part.vertices - piv[None, :]) @ rot.T + piv[None, :], dtype=np.float64)
    new_verts.setflags(write=False)
    return RawPart(part_id=part.part_id, vertices=new_verts, faces=part.faces)
