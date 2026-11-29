"""Pure numpy + Pillow software renderer for V1/V2 visual verification (no OpenGL)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import trimesh
from numpy.typing import NDArray
from PIL import Image, ImageColor, ImageDraw, ImageFont
from shapely.geometry import LineString, MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize

from aigeo.io import RawPart
from aigeo.kernel import (
    REL_TOL,
    VOL_EPS,
    footprint_center_uv,
    project_mesh_footprint,
    solid_intersection_volume_m3,
)
from aigeo.spatial_map.frame import RoomFrame
from aigeo.spatial_map.openings import WallOpening

# Strictly neutral pastel/gray tones assigned deterministically by sorted anonymous part_id.
# Never reflects source materials, colors, or semantic categories (Dev Conventions §6.5).
NEUTRAL_PALETTE: tuple[tuple[int, int, int], ...] = (
    (208, 213, 221),
    (184, 194, 204),
    (217, 214, 206),
    (196, 203, 198),
    (206, 200, 212),
    (192, 202, 214),
    (215, 205, 198),
    (186, 198, 196),
    (202, 206, 214),
    (212, 212, 204),
    (190, 192, 202),
    (218, 210, 210),
    (196, 208, 206),
    (208, 204, 194),
    (188, 196, 208),
    (204, 198, 206),
)


@dataclass(frozen=True)
class RenderArrow2D:
    """Optional 2D displacement arrow in room (u, v) coordinates (meters)."""

    start_uv: tuple[float, float]
    end_uv: tuple[float, float]
    label: str = ""


def assign_neutral_colors(parts: Sequence[RawPart]) -> dict[str, tuple[int, int, int]]:
    """Assign deterministic neutral RGB tones strictly by sorted anonymous part_id."""
    unique_ids = sorted({p.part_id for p in parts})
    return {pid: NEUTRAL_PALETTE[i % len(NEUTRAL_PALETTE)] for i, pid in enumerate(unique_ids)}


def _load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _unit(vec: NDArray[np.float64]) -> NDArray[np.float64]:
    arr = np.asarray(vec, dtype=np.float64)
    norm = float(np.linalg.norm(arr))
    if norm < 1e-12:
        return np.array([1.0, 0.0, 0.0], dtype=np.float64)
    return arr / norm


def _draw_arrow_2d(
    draw: ImageDraw.ImageDraw,
    p0: tuple[float, float],
    p1: tuple[float, float],
    *,
    color: tuple[int, int, int] | tuple[int, int, int, int],
    width: int = 3,
    head_len: float = 11.0,
    head_width: float = 6.5,
) -> None:
    """Draw a 2D line segment with a filled triangular arrowhead at p1."""
    x0, y0 = p0
    x1, y1 = p1
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    if length < 1e-3:
        return
    ux, uy = dx / length, dy / length
    hl = min(head_len, length * 0.45)
    bx, by = x1 - ux * hl, y1 - uy * hl
    draw.line([(x0, y0), (bx, by)], fill=color, width=width)
    px, py = -uy * head_width, ux * head_width
    head = [(x1, y1), (bx + px, by + py), (bx - px, by - py)]
    draw.polygon(head, fill=color)


def _draw_dashed_polyline(
    draw: ImageDraw.ImageDraw,
    points: Sequence[tuple[float, float]],
    *,
    color: tuple[int, int, int] | tuple[int, int, int, int],
    width: int = 2,
    dash_px: float = 8.0,
    gap_px: float = 5.0,
) -> None:
    """Draw a dashed 2D polyline with continuous dash phase across curve segments."""
    if len(points) < 2:
        return
    period = dash_px + gap_px
    phase = 0.0
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        seg_len = math.hypot(x1 - x0, y1 - y0)
        if seg_len < 1e-3:
            continue
        ux, uy = (x1 - x0) / seg_len, (y1 - y0) / seg_len
        pos = 0.0
        while pos < seg_len:
            in_dash = phase < dash_px
            rem = (dash_px - phase) if in_dash else (period - phase)
            step = min(rem, seg_len - pos)
            if in_dash and step > 1e-3:
                sx, sy = x0 + ux * pos, y0 + uy * pos
                ex, ey = x0 + ux * (pos + step), y0 + uy * (pos + step)
                draw.line([(sx, sy), (ex, ey)], fill=color, width=width)
            pos += step
            phase = (phase + step) % period


def _draw_label_pill(
    draw: ImageDraw.ImageDraw,
    pos: tuple[float, float],
    text: str,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
    *,
    text_color: tuple[int, int, int] = (15, 23, 42),
    bg_color: tuple[int, int, int] = (255, 255, 255),
    border_color: tuple[int, int, int] = (148, 163, 184),
    pad_x: int = 4,
    pad_y: int = 2,
) -> None:
    """Draw a crisp readable text pill centered around pos."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    cx, cy = pos
    x0 = cx - tw * 0.5 - pad_x
    y0 = cy - th * 0.5 - pad_y
    x1 = cx + tw * 0.5 + pad_x
    y1 = cy + th * 0.5 + pad_y
    draw.rectangle([x0, y0, x1, y1], fill=bg_color, outline=border_color, width=1)
    draw.text((x0 + pad_x - bbox[0], y0 + pad_y - bbox[1]), text, fill=text_color, font=font)


def _deoverlap_labels(
    items: list[tuple[float, float, str]],
    *,
    width: int,
    height: int,
    min_dy: float = 17.0,
    min_dx: float = 34.0,
) -> list[tuple[float, float, str]]:
    """Nudge overlapping 2D label positions deterministically so anonymous IDs stay legible."""
    placed: list[tuple[float, float, str]] = []
    for x, y, label in sorted(items, key=lambda t: (round(t[1], 1), round(t[0], 1), t[2])):
        px = float(np.clip(x, 26.0, width - 26.0))
        py = float(np.clip(y, 44.0, height - 22.0))
        for _ in range(12):
            conflict = any(abs(px - ox) < min_dx and abs(py - oy) < min_dy for ox, oy, _ in placed)
            if not conflict:
                break
            py = float(np.clip(py + min_dy, 44.0, height - 22.0))
        placed.append((px, py, label))
    return placed


def _camera_room_basis(
    frame: RoomFrame,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Build a right-handed viewing basis (cam_right, cam_fwd, cam_up) from (v_axis, up_axis).

    Using v_axis x up_axis for cam_right keeps physical room orientation truthful even when
    frame.u_axis is intentionally mirrored in error-injection tests, making the flipped +u
    arrow immediately visible against the room geometry.
    """
    cam_fwd = _unit(frame.v_axis)
    cam_up = _unit(frame.up_axis)
    cam_right = _unit(np.cross(cam_fwd, cam_up))
    cam_up = _unit(np.cross(cam_right, cam_fwd))
    return cam_right, cam_fwd, cam_up


def _room_floor_corners(frame: RoomFrame) -> NDArray[np.float64]:
    width, depth = frame.net_width_m, frame.net_depth_m
    return frame.local_to_world(
        np.array([[0, 0, 0], [width, 0, 0], [width, depth, 0], [0, depth, 0]])
    )


def _draw_room_margins(
    draw: ImageDraw.ImageDraw,
    corners: NDArray[np.float64],
    frame: RoomFrame,
    width: int,
) -> None:
    """Attach room-axis labels to their projected boundaries, including mirrored frames."""
    font = _load_font(max(7, min(14, width // 55)))
    center = corners.mean(axis=0)
    left = "LEFT WALL (u=0)" if frame.left_wall_id else "LEFT EDGE (u=0)"
    right = "RIGHT WALL (u=W)" if frame.right_wall_id else "RIGHT EDGE (u=W)"
    back = "BACK WALL (v=D)" if frame.back_wall_id else "BACK EDGE (v=D)"
    front = "FRONT WALL (v=0)" if frame.front_wall_id else "OPEN FRONT (v=0)"
    for start, end, text, horizontal in (
        (0, 3, left, True),
        (1, 2, right, True),
        (2, 3, back, False),
        (0, 1, front, False),
    ):
        mid = 0.5 * (corners[start] + corners[end])
        offset = np.zeros(2)
        text_x0, _, text_x1, _ = draw.textbbox((0, 0), text, font=font)
        half_width = (text_x1 - text_x0) * 0.5
        if horizontal:
            offset[0] = math.copysign(half_width + 18.0, mid[0] - center[0])
        else:
            offset[1] = math.copysign(28.0, mid[1] - center[1])
        anchor = mid + offset
        inset = min(width * 0.5, half_width + 6.0)
        anchor[0] = np.clip(anchor[0], inset, width - inset)
        draw.line([tuple(mid), tuple(anchor)], fill=(71, 85, 105), width=1)
        _draw_label_pill(draw, tuple(anchor), text, font)


def _subdivide_large_triangles(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    *,
    max_edge_m: float = 0.85,
    max_passes: int = 3,
) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Midpoint-subdivide large triangles to prevent painter's algorithm depth sorting artifacts."""
    verts = vertices
    tris = faces
    for _ in range(max_passes):
        if tris.shape[0] == 0:
            break
        v0 = verts[tris[:, 0]]
        v1 = verts[tris[:, 1]]
        v2 = verts[tris[:, 2]]
        e01 = np.linalg.norm(v1 - v0, axis=1)
        e12 = np.linalg.norm(v2 - v1, axis=1)
        e20 = np.linalg.norm(v0 - v2, axis=1)
        need = np.maximum(np.maximum(e01, e12), e20) > max_edge_m
        if not np.any(need):
            break
        keep_tris = tris[~need]
        split_tris = tris[need]
        sv0 = verts[split_tris[:, 0]]
        sv1 = verts[split_tris[:, 1]]
        sv2 = verts[split_tris[:, 2]]
        m01 = 0.5 * (sv0 + sv1)
        m12 = 0.5 * (sv1 + sv2)
        m20 = 0.5 * (sv2 + sv0)
        base_idx = verts.shape[0]
        n_split = split_tris.shape[0]
        i01 = np.arange(base_idx, base_idx + n_split, dtype=np.int64)
        i12 = np.arange(base_idx + n_split, base_idx + 2 * n_split, dtype=np.int64)
        i20 = np.arange(base_idx + 2 * n_split, base_idx + 3 * n_split, dtype=np.int64)
        verts = np.vstack([verts, m01, m12, m20])
        a, b, c = split_tris[:, 0], split_tris[:, 1], split_tris[:, 2]
        new_tris = np.vstack(
            [
                np.column_stack([a, i01, i20]),
                np.column_stack([i01, b, i12]),
                np.column_stack([i20, i12, c]),
                np.column_stack([i01, i12, i20]),
            ]
        )
        tris = np.vstack([keep_tris, new_tris]) if keep_tris.shape[0] > 0 else new_tris
    return verts, tris


def _render_v1_perspective(
    parts: Sequence[RawPart],
    frame: RoomFrame,
    colors: dict[str, tuple[int, int, int]],
    out_path: Path,
    *,
    width: int = 960,
    height: int = 720,
    annotate: bool = True,
) -> Path:
    """Render perspective V1 view from the open front side (v < 0) using painter's algorithm."""
    img = Image.new("RGB", (width, height), (248, 250, 252))
    draw = ImageDraw.Draw(img)
    title_font = _load_font(16)
    label_font = _load_font(12)
    axis_font = _load_font(14)

    cam_right, cam_fwd, cam_up = _camera_room_basis(frame)
    axis_len = max(0.75, min(frame.net_width_m, frame.net_depth_m) * 0.25)
    axis_pts = np.vstack(
        [
            frame.origin,
            frame.origin + axis_len * _unit(frame.u_axis),
            frame.origin + axis_len * _unit(frame.v_axis),
            frame.origin + axis_len * _unit(frame.up_axis),
        ]
    )

    if parts:
        all_verts = np.vstack([p.vertices for p in parts] + [axis_pts])
    else:
        all_verts = axis_pts

    basis = np.vstack([cam_right, cam_fwd, cam_up])
    rel_all = (all_verts - frame.origin) @ basis.T
    rmin = rel_all.min(axis=0)
    rmax = rel_all.max(axis=0)
    center_local = 0.5 * (rmin + rmax)
    spans = np.maximum(rmax - rmin, 1.0)
    room_center = frame.origin + center_local @ basis

    # Position camera outside the open front side (v < 0), slightly elevated looking into room
    dist = 0.5 * float(spans[1]) + max(float(spans[0]), float(spans[2])) * 1.18
    cam_pos = room_center - dist * cam_fwd + (0.28 * float(spans[2])) * cam_up
    look_target = room_center - (0.04 * float(spans[2])) * cam_up

    view_fwd = _unit(look_target - cam_pos)
    view_right = _unit(np.cross(view_fwd, cam_up))
    view_up = _unit(np.cross(view_right, view_fwd))
    view_mat = np.vstack([view_right, view_up, view_fwd])

    # Auto-fit focal length so all room vertices and axis arrows stay comfortably inside viewport
    cam_all = (all_verts - cam_pos) @ view_mat.T
    valid_z = np.maximum(cam_all[:, 2], 0.1)
    nx = cam_all[:, 0] / valid_z
    ny = cam_all[:, 1] / valid_z
    max_nx = max(float(np.max(np.abs(nx))), 1e-3)
    max_ny = max(float(np.max(np.abs(ny))), 1e-3)

    top_bar = 38.0
    usable_w = width - 96.0
    usable_h = height - top_bar - 72.0
    cx_img = width * 0.5
    cy_img = top_bar + usable_h * 0.5 + 16.0
    focal = min((usable_w * 0.5) / max_nx, (usable_h * 0.5) / max_ny)

    def project_points(pts: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        c = (pts - cam_pos) @ view_mat.T
        z = c[:, 2]
        safe_z = np.where(z > 0.05, z, 0.05)
        u_px = cx_img + focal * (c[:, 0] / safe_z)
        v_px = cy_img - focal * (c[:, 1] / safe_z)
        return np.column_stack([u_px, v_px]), z

    light_dir = _unit(-0.35 * view_right - 0.65 * view_fwd + 0.70 * view_up)

    tri_depths: list[NDArray[np.float64]] = []
    tri_polys: list[NDArray[np.float64]] = []
    tri_fills: list[tuple[int, int, int]] = []
    tri_outlines: list[tuple[int, int, int] | None] = []
    label_candidates: list[tuple[float, float, str]] = []

    for part in sorted(parts, key=lambda p: p.part_id):
        if part.faces.shape[0] == 0:
            continue
        base_rgb = np.asarray(colors[part.part_id], dtype=np.float64)
        verts_s, f = _subdivide_large_triangles(part.vertices, part.faces)
        proj_v, z_v = project_points(verts_s)

        v0 = verts_s[f[:, 0]]
        v1 = verts_s[f[:, 1]]
        v2 = verts_s[f[:, 2]]
        z_tri = (z_v[f[:, 0]] + z_v[f[:, 1]] + z_v[f[:, 2]]) / 3.0
        mask = (z_v[f[:, 0]] > 0.05) & (z_v[f[:, 1]] > 0.05) & (z_v[f[:, 2]] > 0.05)
        if not np.any(mask):
            continue

        v0, v1, v2 = v0[mask], v1[mask], v2[mask]
        f_vis = f[mask]
        z_vis = z_tri[mask]

        normals = np.cross(v1 - v0, v2 - v0)
        n_norm = np.linalg.norm(normals, axis=1, keepdims=True)
        normals = np.divide(normals, np.maximum(n_norm, 1e-12))
        ndotl = np.abs(normals @ light_dir)
        shades = 0.50 + 0.48 * ndotl

        polys_vis = np.stack([proj_v[f_vis[:, 0]], proj_v[f_vis[:, 1]], proj_v[f_vis[:, 2]]], 1)
        draw_outline = part.faces.shape[0] <= 120 and verts_s.shape[0] == part.vertices.shape[0]

        tri_depths.append(z_vis)
        tri_polys.append(polys_vis)
        for s in shades:
            r = int(np.clip(base_rgb[0] * s, 0, 255))
            g = int(np.clip(base_rgb[1] * s, 0, 255))
            b = int(np.clip(base_rgb[2] * s, 0, 255))
            tri_fills.append((r, g, b))
            tri_outlines.append(
                (int(r * 0.72), int(g * 0.72), int(b * 0.72)) if draw_outline else None
            )

        cen = part.vertices.mean(axis=0, keepdims=True)
        cen_px, cen_z = project_points(cen)
        if float(cen_z[0]) > 0.05:
            label_candidates.append((float(cen_px[0, 0]), float(cen_px[0, 1]), part.part_id))

    if tri_depths:
        depths_all = np.concatenate(tri_depths)
        polys_all = np.concatenate(tri_polys, axis=0)
        order = np.argsort(-depths_all, kind="mergesort")
        for idx in order:
            poly = polys_all[idx]
            pts = [
                (float(poly[0, 0]), float(poly[0, 1])),
                (float(poly[1, 0]), float(poly[1, 1])),
                (float(poly[2, 0]), float(poly[2, 1])),
            ]
            draw.polygon(pts, fill=tri_fills[int(idx)], outline=tri_outlines[int(idx)])

    if annotate and label_candidates:
        for lx, ly, pid in _deoverlap_labels(label_candidates, width=width, height=height):
            _draw_label_pill(draw, (lx, ly), pid, label_font)

    # Draw local room frame triad (u, v, up) clearly on top of geometry and part labels
    ax_px, _ = project_points(axis_pts)
    o_px = (float(ax_px[0, 0]), float(ax_px[0, 1]))
    axes_spec = (
        (ax_px[1], "+u", (220, 38, 38)),
        (ax_px[2], "+v", (13, 148, 136)),
        (ax_px[3], "+up", (37, 99, 235)),
    )
    for tip, lbl, col in axes_spec:
        t_px = (float(tip[0]), float(tip[1]))
        _draw_arrow_2d(draw, o_px, t_px, color=col, width=3)
        dx, dy = t_px[0] - o_px[0], t_px[1] - o_px[1]
        dlen = max(math.hypot(dx, dy), 1.0)
        lx = t_px[0] + 14.0 * (dx / dlen)
        ly = t_px[1] + 14.0 * (dy / dlen)
        _draw_label_pill(draw, (lx, ly), lbl, axis_font, text_color=col, border_color=col)

    draw.rectangle([0, 0, width, 34], fill=(241, 245, 249))
    draw.text(
        (14, 8),
        "V1 Perspective (open front -> back, neutral colors by anonymous part_id)",
        fill=(15, 23, 42),
        font=title_font,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def _render_v1_topview(
    parts: Sequence[RawPart],
    frame: RoomFrame,
    colors: dict[str, tuple[int, int, int]],
    out_path: Path,
    *,
    width: int = 900,
    height: int = 760,
    annotate: bool = True,
) -> Path:
    """Render orthographic top-down V1 view along -up_axis with anonymous part_ids and +u/+v."""
    img = Image.new("RGB", (width, height), (248, 250, 252))
    draw = ImageDraw.Draw(img)
    title_font = _load_font(16)
    label_font = _load_font(12)
    axis_font = _load_font(14)

    cam_right, cam_fwd, cam_up = _camera_room_basis(frame)
    axis_len = max(0.75, min(frame.net_width_m, frame.net_depth_m) * 0.25)
    axis_pts = np.vstack(
        [
            frame.origin,
            frame.origin + axis_len * _unit(frame.u_axis),
            frame.origin + axis_len * _unit(frame.v_axis),
        ]
    )
    corners = _room_floor_corners(frame)
    all_verts = np.vstack([p.vertices for p in parts] + [axis_pts, corners])

    basis_2d = np.vstack([cam_right, cam_fwd])
    xy_all = (all_verts - frame.origin) @ basis_2d.T
    xmin, ymin = float(xy_all[:, 0].min()), float(xy_all[:, 1].min())
    xmax, ymax = float(xy_all[:, 0].max()), float(xy_all[:, 1].max())
    span_x = max(xmax - xmin, 1.0)
    span_y = max(ymax - ymin, 1.0)

    top_bar = 38.0
    pad_x = min(170.0, 0.23 * width) if annotate else 58.0
    pad_y = 58.0
    scale = min((width - 2.0 * pad_x) / span_x, (height - top_bar - 2.0 * pad_y) / span_y)
    ox_px = (width - span_x * scale) * 0.5 - xmin * scale
    oy_px = top_bar + (height - top_bar - span_y * scale) * 0.5 + ymax * scale

    def project_2d(pts: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        rel = pts - frame.origin
        xy = rel @ basis_2d.T
        h = rel @ cam_up
        px = ox_px + xy[:, 0] * scale
        py = oy_px - xy[:, 1] * scale
        return np.column_stack([px, py]), h

    light_dir = _unit(0.20 * cam_right - 0.20 * cam_fwd + 0.96 * cam_up)

    tri_heights: list[NDArray[np.float64]] = []
    tri_polys: list[NDArray[np.float64]] = []
    tri_fills: list[tuple[int, int, int]] = []
    tri_outlines: list[tuple[int, int, int] | None] = []
    label_candidates: list[tuple[float, float, str]] = []

    for part in sorted(parts, key=lambda p: p.part_id):
        if part.faces.shape[0] == 0:
            continue
        base_rgb = np.asarray(colors[part.part_id], dtype=np.float64)
        proj_v, h_v = project_2d(part.vertices)
        f = part.faces
        v0 = part.vertices[f[:, 0]]
        v1 = part.vertices[f[:, 1]]
        v2 = part.vertices[f[:, 2]]

        normals = np.cross(v1 - v0, v2 - v0)
        n_norm = np.linalg.norm(normals, axis=1, keepdims=True)
        normals = np.divide(normals, np.maximum(n_norm, 1e-12))
        ndotl = np.abs(normals @ light_dir)
        shades = 0.58 + 0.40 * ndotl

        h_tri = (h_v[f[:, 0]] + h_v[f[:, 1]] + h_v[f[:, 2]]) / 3.0
        polys = np.stack([proj_v[f[:, 0]], proj_v[f[:, 1]], proj_v[f[:, 2]]], axis=1)
        draw_outline = part.faces.shape[0] <= 120

        tri_heights.append(h_tri)
        tri_polys.append(polys)
        for s in shades:
            r = int(np.clip(base_rgb[0] * s, 0, 255))
            g = int(np.clip(base_rgb[1] * s, 0, 255))
            b = int(np.clip(base_rgb[2] * s, 0, 255))
            tri_fills.append((r, g, b))
            tri_outlines.append(
                (int(r * 0.72), int(g * 0.72), int(b * 0.72)) if draw_outline else None
            )

        cen_px, _ = project_2d(part.vertices.mean(axis=0, keepdims=True))
        label_candidates.append((float(cen_px[0, 0]), float(cen_px[0, 1]), part.part_id))

    if tri_heights:
        heights_all = np.concatenate(tri_heights)
        polys_all = np.concatenate(tri_polys, axis=0)
        # Painter's algorithm: lowest height first, highest on top
        order = np.argsort(heights_all, kind="mergesort")
        for idx in order:
            poly = polys_all[idx]
            pts = [
                (float(poly[0, 0]), float(poly[0, 1])),
                (float(poly[1, 0]), float(poly[1, 1])),
                (float(poly[2, 0]), float(poly[2, 1])),
            ]
            draw.polygon(pts, fill=tri_fills[int(idx)], outline=tri_outlines[int(idx)])

    ax_px, _ = project_2d(axis_pts)
    o_px = (float(ax_px[0, 0]), float(ax_px[0, 1]))
    for tip, lbl, col in (
        (ax_px[1], "+u", (220, 38, 38)),
        (ax_px[2], "+v", (13, 148, 136)),
    ):
        t_px = (float(tip[0]), float(tip[1]))
        _draw_arrow_2d(draw, o_px, t_px, color=col, width=3)
        dx, dy = t_px[0] - o_px[0], t_px[1] - o_px[1]
        dlen = max(math.hypot(dx, dy), 1.0)
        lx = t_px[0] + 15.0 * (dx / dlen)
        ly = t_px[1] + 15.0 * (dy / dlen)
        _draw_label_pill(draw, (lx, ly), lbl, axis_font, text_color=col, border_color=col)

    if annotate and label_candidates:
        for lx, ly, pid in _deoverlap_labels(label_candidates, width=width, height=height):
            _draw_label_pill(draw, (lx, ly), pid, label_font)
    if annotate:
        projected_corners, _ = project_2d(corners)
        _draw_room_margins(draw, projected_corners, frame, width)

    draw.rectangle([0, 0, width, 34], fill=(241, 245, 249))
    draw.text(
        (14, 8),
        "V1 Orthographic Top-View (-up axis, neutral colors by anonymous part_id)",
        fill=(15, 23, 42),
        font=title_font,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def render_room_v1_views(
    parts: Sequence[RawPart],
    frame: RoomFrame,
    out_dir: Path | str,
    *,
    prefix: str = "v1",
    annotate: bool = True,
) -> dict[str, Path]:
    """Render neutral-colored V1 perspective and top-down PNGs into out_dir (SI units: meters).

    Assigns pastel/gray colors strictly by sorted anonymous part_id (zero material leakage).
    """
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    colors = assign_neutral_colors(parts)

    persp_path = _render_v1_perspective(
        parts,
        frame,
        colors,
        out_root / f"{prefix}_perspective.png",
        annotate=annotate,
    )
    top_path = _render_v1_topview(
        parts,
        frame,
        colors,
        out_root / f"{prefix}_topview.png",
        annotate=annotate,
    )
    return {"perspective": persp_path, "topview": top_path}


def _iter_polygons(geom: BaseGeometry) -> list[Polygon]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]


def _parse_rgb(color: str | tuple[int, int, int]) -> tuple[int, int, int]:
    if isinstance(color, tuple):
        return (int(color[0]), int(color[1]), int(color[2]))
    rgb = ImageColor.getrgb(color)
    return (int(rgb[0]), int(rgb[1]), int(rgb[2]))


def _unpack_arrow(arr: Any) -> tuple[tuple[float, float], tuple[float, float], str]:
    if isinstance(arr, dict):
        return (
            (float(arr["start_uv"][0]), float(arr["start_uv"][1])),
            (float(arr["end_uv"][0]), float(arr["end_uv"][1])),
            str(arr.get("label", "")),
        )
    if isinstance(arr, tuple):
        s, e = arr[0], arr[1]
        lbl = str(arr[2]) if len(arr) >= 3 else ""
        return (float(s[0]), float(s[1])), (float(e[0]), float(e[1])), lbl
    return (
        (float(arr.start_uv[0]), float(arr.start_uv[1])),
        (float(arr.end_uv[0]), float(arr.end_uv[1])),
        str(getattr(arr, "label", "")),
    )


def render_topview_evidence_png(
    frame: RoomFrame,
    walls: Sequence[RawPart],
    door_openings: Sequence[WallOpening],
    furniture: Sequence[RawPart],
    out_path: Path | str,
    *,
    door_clearance_m: float = 1.0,
    title: str = "",
    arrows: Sequence[Any] = (),
    extra_furniture: Sequence[tuple[RawPart, str | tuple[int, int, int], str]] = (),
) -> Path:
    """Render V2 evidence top-view PNG in room (u, v) coordinates (meters, pure Pillow)."""
    scale = 120.0  # pixels per meter
    margin_m = 0.70
    top_bar = 44.0
    footer_h = 34.0
    raw_w_px = int(round((frame.net_width_m + 2.0 * margin_m) * scale))
    w_px = max(640, raw_w_px)
    x_offset_px = 0.5 * (w_px - raw_w_px)
    h_px = int(round((frame.net_depth_m + 2.0 * margin_m) * scale + top_bar + footer_h))

    def to_px(u: float, v: float) -> tuple[float, float]:
        px = x_offset_px + (u + margin_m) * scale
        py = top_bar + (frame.net_depth_m + margin_m - v) * scale
        return px, py

    base = Image.new("RGBA", (w_px, h_px), (255, 255, 255, 255))
    overlay = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)
    ov_draw = ImageDraw.Draw(overlay)

    title_font = _load_font(16)
    label_font = _load_font(12)
    axis_font = _load_font(13)

    # Header bar
    draw.rectangle([0, 0, w_px, int(top_bar - 4)], fill=(241, 245, 249, 255))
    header_text = title or "Room Top-View Evidence (V2)"
    draw.text((14, 11), header_text, fill=(15, 23, 42, 255), font=title_font)

    # Floor rectangle [0, net_width] x [0, net_depth]
    f_tl = to_px(0.0, frame.net_depth_m)
    f_br = to_px(frame.net_width_m, 0.0)
    draw.rectangle(
        [f_tl[0], f_tl[1], f_br[0], f_br[1]],
        fill=(248, 250, 252, 255),
        outline=(51, 65, 85, 255),
        width=2,
    )

    # Walls projected onto (u, v)
    for wall in walls:
        wfp = project_mesh_footprint(
            wall.vertices, wall.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        for poly in _iter_polygons(wfp):
            pts = [to_px(x, y) for x, y in poly.exterior.coords]
            draw.polygon(pts, fill=(148, 163, 184, 255), outline=(71, 85, 105, 255))

    # Door clearance shaded forbidden zone + dashed border + door threshold bar
    floor_box = box(0.0, 0.0, frame.net_width_m, frame.net_depth_m)
    for opening in door_openings:
        seg = LineString([opening.threshold_p0_uv, opening.threshold_p1_uv])
        zone = seg.buffer(door_clearance_m, quad_segs=24).intersection(floor_box)
        for poly in _iter_polygons(zone):
            pts = [to_px(x, y) for x, y in poly.exterior.coords]
            ov_draw.polygon(pts, fill=(239, 68, 68, 46))
            _draw_dashed_polyline(ov_draw, pts, color=(220, 38, 38, 220), width=2)

    # Primary furniture footprints
    primary_labels: list[tuple[float, float, str, tuple[int, int, int]]] = []
    for item in furniture:
        fp = project_mesh_footprint(
            item.vertices, item.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        for poly in _iter_polygons(fp):
            pts = [to_px(x, y) for x, y in poly.exterior.coords]
            ov_draw.polygon(pts, fill=(59, 130, 246, 115), outline=(29, 78, 216, 255))
        if not fp.is_empty:
            uc, vc = footprint_center_uv(fp)
            cx, cy = to_px(uc, vc)
            ov_draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(30, 58, 138, 255))
            primary_labels.append(
                (cx, cy - 38.0, f"{item.part_id} ({uc:.2f}, {vc:.2f})", (30, 58, 138))
            )

    # Optional secondary footprints (e.g., repaired position)
    for item, color_spec, lbl in extra_furniture:
        rgb = _parse_rgb(color_spec)
        fp = project_mesh_footprint(
            item.vertices, item.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        for poly in _iter_polygons(fp):
            pts = [to_px(x, y) for x, y in poly.exterior.coords]
            ov_draw.polygon(pts, fill=(*rgb, 90), outline=(*rgb, 255))
        if not fp.is_empty:
            uc, vc = footprint_center_uv(fp)
            cx, cy = to_px(uc, vc)
            ov_draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(*rgb, 255))
            primary_labels.append((cx, cy + 38.0, f"{lbl} ({uc:.2f}, {vc:.2f})", rgb))

    # Composite translucent overlay cleanly onto base
    composed = Image.alpha_composite(base, overlay).convert("RGB")
    cdraw = ImageDraw.Draw(composed)

    # Door threshold bars and labels on top of shading
    for opening in door_openings:
        p0 = to_px(*opening.threshold_p0_uv)
        p1 = to_px(*opening.threshold_p1_uv)
        cdraw.line([p0, p1], fill=(220, 38, 38), width=6)
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        _draw_label_pill(
            cdraw,
            (max(28.0, mx - 38.0), my),
            "Door",
            label_font,
            text_color=(185, 28, 28),
            border_color=(220, 38, 38),
        )

    # Optional displacement arrows
    for arr in arrows:
        s_uv, e_uv, lbl = _unpack_arrow(arr)
        s_px = to_px(*s_uv)
        e_px = to_px(*e_uv)
        _draw_arrow_2d(
            cdraw,
            s_px,
            e_px,
            color=(29, 78, 216),
            width=4,
            head_len=14.0,
            head_width=8.0,
        )
        if lbl:
            mx, my = 0.5 * (s_px[0] + e_px[0]), 0.5 * (s_px[1] + e_px[1])
            dx = abs(e_px[0] - s_px[0])
            dy = abs(e_px[1] - s_px[1])
            if dy > dx:
                # Vertical arrow (e.g., +v narrow room): offset pill cleanly to the right
                primary_labels.append((mx + 82.0, my, lbl, (29, 78, 216)))
            else:
                primary_labels.append((mx, my - 20.0, lbl, (29, 78, 216)))

    # Local frame axes (+u, +v) at origin (0, 0)
    o_px = to_px(0.0, 0.0)
    u_px = to_px(0.75, 0.0)
    v_px = to_px(0.0, 0.75)
    _draw_arrow_2d(cdraw, o_px, u_px, color=(15, 118, 110), width=3)
    _draw_arrow_2d(cdraw, o_px, v_px, color=(15, 118, 110), width=3)
    _draw_label_pill(
        cdraw,
        (u_px[0] + 40.0, u_px[1] + 2.0),
        "+u (right)",
        axis_font,
        text_color=(15, 118, 110),
        border_color=(15, 118, 110),
    )
    _draw_label_pill(
        cdraw,
        (v_px[0] + 46.0, v_px[1] + 4.0),
        "+v (inward)",
        axis_font,
        text_color=(15, 118, 110),
        border_color=(15, 118, 110),
    )

    if primary_labels:
        color_by_text = {text: col for _, _, text, col in primary_labels}
        placed = _deoverlap_labels(
            [(lx, ly, text) for lx, ly, text, _ in primary_labels],
            width=w_px,
            height=int(h_px - footer_h),
            min_dx=110.0,
            min_dy=26.0,
        )
        for lx, ly, text in placed:
            col = color_by_text.get(text, (30, 58, 138))
            _draw_label_pill(cdraw, (lx, ly), text, label_font, text_color=col, border_color=col)

    # Footer legend
    cdraw.text(
        (14, h_px - 24),
        (
            f"Room: {frame.net_width_m:.3f} m x {frame.net_depth_m:.3f} m | "
            f"Door clearance: {door_clearance_m:.2f} m (dashed red) | Open front edge v=0"
        ),
        fill=(71, 85, 105),
        font=label_font,
    )

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    composed.save(out_p, format="PNG")
    return out_p


# ---- Universal Neutral 3D Software Renderer (model-agnostic: iso/top/front/side/slice) ----

SceneViewType = Literal["iso", "top", "front", "side", "slice"]
_VALID_VIEW_TYPES: tuple[str, ...] = ("iso", "top", "front", "side", "slice")


def _universal_basis(
    up_axis: NDArray[np.float64] | Sequence[float],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Build deterministic right-handed orthonormal frame (e1, e2, up) with e1 x e2 = up."""
    up = _unit(np.asarray(up_axis, dtype=np.float64))
    ref = (
        np.array([1.0, 0.0, 0.0], dtype=np.float64)
        if abs(float(up[0])) < 0.9
        else np.array([0.0, 1.0, 0.0], dtype=np.float64)
    )
    e1 = _unit(np.cross(ref, up))
    e2 = _unit(np.cross(up, e1))
    return e1, e2, up


def _camera_frame_for_view(
    view_type: str,
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    up: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Return orthonormal screen basis (view_right, view_up, view_fwd) looking along view_fwd."""
    if view_type in ("top", "slice"):
        return e1, e2, -up
    if view_type == "front":
        return e1, up, e2
    if view_type == "side":
        return -e2, up, e1
    if view_type == "iso":
        az = math.radians(35.0)
        el = math.radians(28.0)
        cam_dir = math.cos(el) * (math.sin(az) * e1 - math.cos(az) * e2) + math.sin(el) * up
        view_fwd = -_unit(cam_dir)
        view_right = _unit(np.cross(view_fwd, up))
        view_up = _unit(np.cross(view_right, view_fwd))
        return view_right, view_up, view_fwd
    raise ValueError(f"Unsupported view_type: {view_type!r}. Expected one of {_VALID_VIEW_TYPES}.")


def _simplify_mesh_grid(
    vertices: NDArray[np.float64],
    faces: NDArray[np.int64],
    target_faces: int,
) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Fast hole-free Rossignac-Borrel vertex-clustering simplification in pure numpy."""
    if faces.shape[0] <= target_faces or vertices.shape[0] < 4:
        return vertices, faces

    vmin = vertices.min(axis=0)
    vmax = vertices.max(axis=0)
    span = np.maximum(vmax - vmin, 1e-9)
    # Estimate grid resolution from target face budget (~6 * res^2 for closed surface)
    res = max(8, int(math.sqrt(max(target_faces, 64) / 5.5)))

    cur_v = vertices
    cur_f = faces
    for _ in range(3):
        scaled = (vertices - vmin[None, :]) / span[None, :]
        q = np.clip(np.floor(scaled * res).astype(np.int64), 0, res)
        _, inverse, counts = np.unique(q, axis=0, return_inverse=True, return_counts=True)
        n_cells = int(counts.shape[0])
        new_v = np.zeros((n_cells, 3), dtype=np.float64)
        np.add.at(new_v, inverse, vertices)
        new_v /= counts[:, None]

        remapped = inverse[faces]
        non_deg = (
            (remapped[:, 0] != remapped[:, 1])
            & (remapped[:, 1] != remapped[:, 2])
            & (remapped[:, 2] != remapped[:, 0])
        )
        new_f = remapped[non_deg]
        if new_f.shape[0] == 0:
            break
        cur_v, cur_f = new_v, new_f
        if cur_f.shape[0] <= target_faces:
            break
        res = max(6, int(res * 0.72))

    return cur_v, cur_f


def _extract_silhouette_edges(
    faces: NDArray[np.int64],
    is_front: NDArray[np.bool_],
) -> NDArray[np.int64]:
    """Return (K, 2) vertex index pairs for boundary or front/back silhouette edges."""
    if faces.shape[0] == 0:
        return np.empty((0, 2), dtype=np.int64)
    e01 = faces[:, [0, 1]]
    e12 = faces[:, [1, 2]]
    e20 = faces[:, [2, 0]]
    all_edges = np.vstack([e01, e12, e20])
    all_edges = np.sort(all_edges, axis=1)
    edge_front = np.concatenate([is_front, is_front, is_front])

    # Sort edges lexicographically to group shared undirected edges
    max_v = int(faces.max()) + 1
    keys = all_edges[:, 0] * max_v + all_edges[:, 1]
    order = np.argsort(keys, kind="mergesort")
    sorted_keys = keys[order]
    sorted_edges = all_edges[order]
    sorted_front = edge_front[order]

    # Identify unique groups
    uniq_idx = np.concatenate([[0], np.flatnonzero(sorted_keys[1:] != sorted_keys[:-1]) + 1])
    counts = np.diff(np.append(uniq_idx, len(sorted_keys)))

    # Keep boundary edges (count == 1) and silhouette edges (count == 2 with mixed front/back)
    sil_indices: list[int] = []
    for start, cnt in zip(uniq_idx, counts, strict=True):
        if cnt == 1:
            sil_indices.append(int(start))
        elif cnt == 2 and bool(sorted_front[start]) != bool(sorted_front[start + 1]):
            sil_indices.append(int(start))

    if not sil_indices:
        return np.empty((0, 2), dtype=np.int64)
    return sorted_edges[np.array(sil_indices, dtype=np.int64)]


def _draw_scale_bar(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    px_per_m: float,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
) -> None:
    """Draw a clean metric scale bar in the bottom-right corner."""
    if px_per_m <= 1e-6:
        return
    candidates = (0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0)
    bar_m = candidates[0]
    best_err = float("inf")
    for c in candidates:
        px = c * px_per_m
        if 55.0 <= px <= 180.0:
            err = abs(px - 110.0)
            if err < best_err:
                best_err = err
                bar_m = c
    if best_err == float("inf"):
        bar_m = min(candidates, key=lambda c: abs(c * px_per_m - 100.0))

    bar_px = max(24.0, min(200.0, bar_m * px_per_m))
    x1 = float(width - 24)
    x0 = x1 - bar_px
    y = float(height - 26)

    box_x0 = x0 - 10.0
    box_y0 = y - 26.0
    draw.rectangle(
        [box_x0, box_y0, x1 + 10.0, y + 12.0],
        fill=(255, 255, 255),
        outline=(203, 213, 225),
        width=1,
    )
    ink = (30, 41, 59)
    draw.line([(x0, y), (x1, y)], fill=ink, width=3)
    draw.line([(x0, y - 5), (x0, y + 5)], fill=ink, width=2)
    draw.line([(x1, y - 5), (x1, y + 5)], fill=ink, width=2)
    lbl = f"{bar_m:.2f} m" if bar_m < 1.0 else f"{bar_m:.1f} m"
    bbox = draw.textbbox((0, 0), lbl, font=font)
    tw = bbox[2] - bbox[0]
    draw.text((0.5 * (x0 + x1) - 0.5 * tw, y - 22.0), lbl, fill=ink, font=font)


def _draw_corner_compass(
    draw: ImageDraw.ImageDraw,
    height: int,
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    up: NDArray[np.float64],
    view_right: NDArray[np.float64],
    view_up: NDArray[np.float64],
    view_fwd: NDArray[np.float64],
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
) -> None:
    """Draw a clear coordinate triad (+e1, +e2, +up) orientation compass in the bottom-left."""
    bx0, by0, bx1, by1 = 14.0, float(height - 122), 146.0, float(height - 14)
    draw.rectangle([bx0, by0, bx1, by1], fill=(255, 255, 255), outline=(203, 213, 225), width=1)
    cx = 0.5 * (bx0 + bx1) - 4.0
    cy = 0.5 * (by0 + by1) + 4.0
    arm = 32.0

    axes_spec = (
        (e1, "+e1", (185, 28, 28)),
        (e2, "+e2", (13, 148, 136)),
        (up, "+up", (29, 78, 216)),
    )
    out_of_plane_notes: list[tuple[str, tuple[int, int, int]]] = []
    for vec, label, col in axes_spec:
        dx = float(vec @ view_right)
        dy = -float(vec @ view_up)
        mag = math.hypot(dx, dy)
        if mag < 0.15:
            out_dot = float(vec @ (-view_fwd))
            sym = "(.)" if out_dot >= 0.0 else "(x)"
            out_of_plane_notes.append((f"{sym} {label}", col))
            # Draw small concentric dot/cross marker at triad origin
            r = 5.0
            draw.ellipse(
                [cx - r, cy - r, cx + r, cy + r],
                fill=(255, 255, 255),
                outline=col,
                width=2,
            )
            if out_dot >= 0.0:
                draw.ellipse([cx - 2.0, cy - 2.0, cx + 2.0, cy + 2.0], fill=col)
            else:
                draw.line([(cx - 3.0, cy - 3.0), (cx + 3.0, cy + 3.0)], fill=col, width=1)
                draw.line([(cx - 3.0, cy + 3.0), (cx + 3.0, cy - 3.0)], fill=col, width=1)
        else:
            tx = cx + dx * arm
            ty = cy + dy * arm
            _draw_arrow_2d(
                draw, (cx, cy), (tx, ty), color=col, width=2, head_len=8.0, head_width=4.5
            )
            lx = cx + (dx / mag) * (mag * arm + 14.0)
            ly = cy + (dy / mag) * (mag * arm + 12.0)
            bbox = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((lx - 0.5 * tw, ly - 0.5 * th), label, fill=col, font=font)

    for idx, (note, col) in enumerate(out_of_plane_notes):
        draw.text((bx0 + 6.0, by0 + 4.0 + idx * 14.0), note, fill=col, font=font)


def _render_scene_slice(
    parts: Sequence[RawPart],
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    up: NDArray[np.float64],
    colors: dict[str, tuple[int, int, int]],
    highlight_set: set[str],
    out_path: Path,
    *,
    slice_height_m: float | None,
    title: str,
    width: int,
    height: int,
) -> dict[str, Any]:
    """Cut every part with horizontal plane p . up == slice_height_m and render 2D cross-section."""
    if slice_height_m is None:
        if parts:
            h_min = min(float((p.vertices @ up).min()) for p in parts if p.vertices.shape[0] > 0)
            h_max = max(float((p.vertices @ up).max()) for p in parts if p.vertices.shape[0] > 0)
            actual_h = 0.5 * (h_min + h_max)
        else:
            actual_h = 0.0
    else:
        actual_h = float(slice_height_m)

    plane_origin = actual_h * up
    part_polys: dict[str, list[Polygon]] = {}
    part_raw_segs: dict[str, list[tuple[tuple[float, float], tuple[float, float]]]] = {}
    all_pts_2d: list[NDArray[np.float64]] = []

    for part in sorted(parts, key=lambda p: p.part_id):
        if part.faces.shape[0] == 0:
            continue
        h_vals = part.vertices @ up
        if float(h_vals.max()) < actual_h - 1e-6 or float(h_vals.min()) > actual_h + 1e-6:
            continue
        mesh = part.to_trimesh()
        lines = trimesh.intersections.mesh_plane(mesh, plane_normal=up, plane_origin=plane_origin)
        if lines is None or len(lines) == 0:
            continue

        rel = lines - plane_origin[None, None, :]
        pts2 = np.stack([rel @ e1, rel @ e2], axis=-1)
        all_pts_2d.append(pts2.reshape(-1, 2))

        pts2_r = np.round(pts2, 9)
        segs_ls = [
            LineString([tuple(seg[0]), tuple(seg[1])])
            for seg in pts2_r
            if not np.allclose(seg[0], seg[1], atol=1e-9)
        ]
        polys = [
            p
            for p in polygonize(segs_ls)
            if isinstance(p, Polygon) and p.is_valid and p.area > 1e-8
        ]
        if polys:
            part_polys[part.part_id] = polys
        else:
            part_raw_segs[part.part_id] = [
                ((float(seg[0, 0]), float(seg[0, 1])), (float(seg[1, 0]), float(seg[1, 1])))
                for seg in pts2
                if not np.allclose(seg[0], seg[1], atol=1e-9)
            ]

    bg_rgb = (248, 250, 252)
    img = Image.new("RGB", (width, height), bg_rgb)
    draw = ImageDraw.Draw(img)
    title_font = _load_font(15)
    label_font = _load_font(12)
    axis_font = _load_font(11)

    if not all_pts_2d and parts:
        # Fallback framing from full 3D projection if slice missed all parts
        for p in parts:
            if p.vertices.shape[0] > 0:
                rel = p.vertices - plane_origin[None, :]
                all_pts_2d.append(np.column_stack([rel @ e1, rel @ e2]))

    top_bar = 38.0
    pad_x = 76.0
    pad_y = 66.0
    zoomed_nested = False
    if all_pts_2d:
        pts_cat = np.vstack(all_pts_2d)
        xmin, ymin = float(pts_cat[:, 0].min()), float(pts_cat[:, 1].min())
        xmax, ymax = float(pts_cat[:, 0].max()), float(pts_cat[:, 1].max())
        full_span = max(xmax - xmin, ymax - ymin, 1e-3)

        # Auto-zoom tightly onto nested smaller part when multi-part clearance features
        # occupy < 55% of the host cross-section (keeps mm-scale clearance gaps crisp).
        if len(part_polys) >= 2:
            ranked_pids = sorted(
                part_polys.keys(),
                key=lambda pid: (max(p.area for p in part_polys[pid]), pid),
            )
            inner_polys = part_polys[ranked_pids[0]]
            inner_bounds = [p.bounds for p in inner_polys]
            ix0 = min(b[0] for b in inner_bounds)
            iy0 = min(b[1] for b in inner_bounds)
            ix1 = max(b[2] for b in inner_bounds)
            iy1 = max(b[3] for b in inner_bounds)
            inner_span = max(ix1 - ix0, iy1 - iy0, 1e-3)
            if inner_span < 0.55 * full_span:
                margin = max(0.18 * inner_span, 0.04)
                xmin, xmax = ix0 - margin, ix1 + margin
                ymin, ymax = iy0 - margin, iy1 + margin
                zoomed_nested = True

        span_x = max(xmax - xmin, 1e-3)
        span_y = max(ymax - ymin, 1e-3)
        usable_w = max(width - 2.0 * pad_x, 100.0)
        usable_h = max(height - top_bar - 2.0 * pad_y, 100.0)
        scale = min(usable_w / span_x, usable_h / span_y)
        cx_w = 0.5 * (xmin + xmax)
        cy_w = 0.5 * (ymin + ymax)
        cx_img = 0.5 * width
        cy_img = top_bar + 0.5 * (height - top_bar)
    else:
        scale = 100.0
        cx_w, cy_w = 0.0, 0.0
        cx_img, cy_img = 0.5 * width, top_bar + 0.5 * (height - top_bar)

    def to_px(x: float, y: float) -> tuple[float, float]:
        return cx_img + (x - cx_w) * scale, cy_img - (y - cy_w) * scale

    label_candidates: list[tuple[float, float, str, bool]] = []

    # Draw polygonized parts in descending total area order using per-part even-odd masks
    # so interior holes (e.g. launchpad sockets) remain transparent and reveal nested parts (pins).
    ordered_poly_pids = sorted(
        part_polys.keys(),
        key=lambda pid: (-max(p.area for p in part_polys[pid]), pid),
    )
    for rank_idx, pid in enumerate(ordered_poly_pids):
        polys = part_polys[pid]
        is_hl = pid in highlight_set
        if zoomed_nested and rank_idx > 0:
            # Darker neutral slate for nested inner parts so clearance gaps stay razor-sharp
            fill_rgb = (132, 148, 168)
            outline_rgb = (30, 41, 59)
            outline_w = 1
        elif zoomed_nested and rank_idx == 0:
            fill_rgb = (218, 224, 232)
            outline_rgb = (71, 85, 105)
            outline_w = 1
        else:
            fill_rgb = colors[pid]
            outline_rgb = (30, 41, 59) if is_hl else (71, 85, 105)
            outline_w = 3 if is_hl else 2

        # Compute containment nesting depth within the same part (even=solid, odd=hole)
        depths: list[int] = []
        for i, pi in enumerate(polys):
            rep = pi.representative_point()
            d = sum(
                1
                for j, pj in enumerate(polys)
                if i != j and pj.area > pi.area and pj.contains(rep)
            )
            depths.append(d)

        mask = Image.new("L", (width, height), 0)
        mdraw = ImageDraw.Draw(mask)
        ordered_rings = sorted(zip(depths, polys, strict=True), key=lambda t: (t[0], -t[1].area))
        for depth, poly in ordered_rings:
            pts = [to_px(float(x), float(y)) for x, y in poly.exterior.coords]
            if len(pts) >= 3:
                mdraw.polygon(pts, fill=255 if (depth % 2 == 0) else 0)

        solid_layer = Image.new("RGB", (width, height), fill_rgb)
        img.paste(solid_layer, (0, 0), mask)
        draw = ImageDraw.Draw(img)

        for poly in polys:
            pts = [to_px(float(x), float(y)) for x, y in poly.exterior.coords]
            if len(pts) >= 2:
                draw.line(pts, fill=outline_rgb, width=outline_w)

        largest = max(polys, key=lambda p: p.area)
        rp = largest.representative_point()
        lx, ly = to_px(float(rp.x), float(rp.y))
        label_candidates.append((lx, ly, pid, is_hl))

    # Draw unclosed raw line segments
    for pid in sorted(part_raw_segs.keys()):
        segs = part_raw_segs[pid]
        is_hl = pid in highlight_set
        seg_col = (30, 41, 59) if is_hl else (71, 85, 105)
        seg_w = 3 if is_hl else 2
        xs: list[float] = []
        ys: list[float] = []
        for p0, p1 in segs:
            q0 = to_px(p0[0], p0[1])
            q1 = to_px(p1[0], p1[1])
            draw.line([q0, q1], fill=seg_col, width=seg_w)
            xs.extend([q0[0], q1[0]])
            ys.extend([q0[1], q1[1]])
        if xs:
            label_candidates.append((float(np.mean(xs)), float(np.mean(ys)), pid, is_hl))

    if not part_polys and not part_raw_segs:
        msg = f"No geometry intersected at h = {actual_h:.4f} m"
        _draw_label_pill(draw, (0.5 * width, 0.5 * height), msg, title_font)

    if label_candidates:
        hl_map = {pid: hl for _, _, pid, hl in label_candidates}
        placed = _deoverlap_labels(
            [(lx, ly, pid) for lx, ly, pid, _ in label_candidates],
            width=width,
            height=height,
        )
        for lx, ly, pid in placed:
            is_hl = hl_map.get(pid, False)
            _draw_label_pill(
                draw,
                (lx, ly),
                pid,
                label_font,
                text_color=(15, 23, 42),
                bg_color=(226, 232, 240) if is_hl else (255, 255, 255),
                border_color=(30, 41, 59) if is_hl else (148, 163, 184),
            )

    _draw_corner_compass(draw, height, e1, e2, up, e1, e2, -up, axis_font)
    _draw_scale_bar(draw, width, height, scale, axis_font)

    header = (
        f"{title} | h = {actual_h:.4f} m"
        if title
        else f"Horizontal Cross-Section Slice | h = {actual_h:.4f} m"
    )
    draw.rectangle([0, 0, width, 34], fill=(241, 245, 249))
    draw.text((14, 8), header, fill=(15, 23, 42), font=title_font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return {
        "path": str(out_path),
        "view_type": "slice",
        "part_count": len(parts),
        "slice_height_m": round(float(actual_h), 6),
        "size_px": [int(width), int(height)],
    }


def _rasterize_triangles(
    pixels: NDArray[np.uint8],
    z_buffer: NDArray[np.float64],
    triangles: NDArray[np.float64],
    depths: NDArray[np.float64],
    colors: NDArray[np.uint8],
) -> None:
    """Write the nearest triangle color/depth at each orthographic pixel center."""
    height, width = z_buffer.shape
    lo = np.maximum(np.ceil(triangles.min(axis=1) - 0.5).astype(np.int64), 0)
    hi = np.minimum(np.floor(triangles.max(axis=1) - 0.5).astype(np.int64) + 1, [width, height])
    v0 = triangles[:, 0] - triangles[:, 2]
    v1 = triangles[:, 1] - triangles[:, 2]
    denom = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
    visible = np.flatnonzero(np.all(lo < hi, axis=1) & (np.abs(denom) > 1e-12))
    # Batch the dense mesh's small triangles so interpreter overhead stays bounded.
    spans = hi - lo
    counts = spans[:, 0] * spans[:, 1]
    small = visible[counts[visible] <= 256]
    flat_depth = z_buffer.reshape(-1)
    flat_pixels = pixels.reshape((-1, 3))
    for start in range(0, len(small), 512):
        ids = small[start : start + 512]
        size = counts[ids]
        begins = np.cumsum(size) - size
        sample_ids = np.repeat(ids, size)
        run = np.arange(int(size.sum())) - np.repeat(begins, size)
        iy, ix = np.divmod(run, spans[sample_ids, 0])
        ix += lo[sample_ids, 0]
        iy += lo[sample_ids, 1]
        x = ix + 0.5 - triangles[sample_ids, 2, 0]
        y = iy + 0.5 - triangles[sample_ids, 2, 1]
        w0 = (x * v1[sample_ids, 1] - y * v1[sample_ids, 0]) / denom[sample_ids]
        w1 = (y * v0[sample_ids, 0] - x * v0[sample_ids, 1]) / denom[sample_ids]
        covered = (w0 >= -1e-10) & (w1 >= -1e-10) & (w0 + w1 <= 1.0 + 1e-10)
        za, zb, zc = depths[sample_ids[covered]].T
        depth = zc + w0[covered] * (za - zc) + w1[covered] * (zb - zc)
        pixel_ids = iy[covered] * width + ix[covered]
        near = depth < flat_depth[pixel_ids]
        np.minimum.at(flat_depth, pixel_ids[near], depth[near])
        winner = near & (depth == flat_depth[pixel_ids])
        flat_pixels[pixel_ids[winner]] = colors[sample_ids[covered][winner]]

    x_centers = np.arange(width) + 0.5
    y_centers = np.arange(height) + 0.5
    for i in visible[counts[visible] > 256]:
        x0, y0 = lo[i]
        x1, y1 = hi[i]
        ax, ay = v0[i]
        bx, by = v1[i]
        ox, oy = triangles[i, 2]
        x = x_centers[None, x0:x1] - ox
        y = y_centers[y0:y1, None] - oy
        w0 = (x * by - y * bx) / denom[i]
        w1 = (y * ax - x * ay) / denom[i]
        covered = (w0 >= -1e-10) & (w1 >= -1e-10) & (w0 + w1 <= 1.0 + 1e-10)
        za, zb, zc = depths[i]
        depth = zc + w0 * (za - zc) + w1 * (zb - zc)
        z_region = z_buffer[y0:y1, x0:x1]
        near = covered & (depth < z_region)
        z_region[near] = depth[near]
        pixels[y0:y1, x0:x1][near] = colors[i]


def _ghost_enclosures(
    meshes: dict[str, trimesh.Trimesh],
) -> tuple[set[str], NDArray[np.float64] | None]:
    """Find closed enclosures and a direction to view the first partial overlap."""
    volumes = {pid: abs(float(mesh.volume)) for pid, mesh in meshes.items() if mesh.is_watertight}
    ranked = sorted((pid for pid in volumes if volumes[pid] > VOL_EPS), key=volumes.__getitem__)
    ghosted: set[str] = set()
    protrusion_hint = None
    for i, inner_id in enumerate(ranked):
        inner = meshes[inner_id]
        threshold = 0.5 * volumes[inner_id]
        for outer_id in ranked[i + 1 :]:
            if outer_id in ghosted or volumes[outer_id] <= volumes[inner_id] + VOL_EPS:
                continue
            outer = meshes[outer_id]
            lo = np.maximum(outer.bounds[0], inner.bounds[0])
            hi = np.minimum(outer.bounds[1], inner.bounds[1])
            if np.prod(np.maximum(hi - lo, 0.0)) <= threshold:
                continue
            volume, _ = solid_intersection_volume_m3(
                outer.vertices, outer.faces, inner.vertices, inner.faces
            )
            if volume > threshold:
                ghosted.add(outer_id)
                if protrusion_hint is None and volume < (1.0 - REL_TOL) * volumes[inner_id]:
                    protrusion_hint = inner.centroid - outer.centroid
    return ghosted, protrusion_hint


def _overlay_ghost_wireframe(
    pixels: NDArray[np.uint8],
    solid_depth: NDArray[np.float64],
    shell_depth: NDArray[np.float64],
    edges: Sequence[NDArray[np.float64]],
    depth_slop_m: float,
) -> None:
    """Show front edges clearly, with paler rear edges clipped by solid foreground."""
    height, width = solid_depth.shape
    ink = np.array([39, 55, 74])
    for edge in edges:
        steps = max(2, int(np.ceil(np.max(np.abs(edge[1, :2] - edge[0, :2])))) + 1)
        samples = np.linspace(edge[0], edge[1], steps)
        x, y = np.floor(samples[:, :2].T).astype(np.int64)
        valid = (x >= 0) & (x < width) & (y >= 0) & (y < height)
        x, y, depth = x[valid], y[valid], samples[valid, 2]
        clear = depth <= solid_depth[y, x] + depth_slop_m
        x, y, depth = x[clear], y[clear], depth[clear]
        front = depth <= shell_depth[y, x] + depth_slop_m
        alpha = np.where(front, 0.78, 0.30)[:, None]
        pixels[y, x] = np.rint((1.0 - alpha) * pixels[y, x] + alpha * ink).astype(np.uint8)


def _render_scene_ortho(
    parts: Sequence[RawPart],
    view_type: Literal["iso", "top", "front", "side"],
    e1: NDArray[np.float64],
    e2: NDArray[np.float64],
    up: NDArray[np.float64],
    colors: dict[str, tuple[int, int, int]],
    highlight_set: set[str],
    out_path: Path,
    *,
    title: str,
    width: int,
    height: int,
    room_frame: RoomFrame | None,
) -> dict[str, Any]:
    """Render orthographic 3D geometry with neutral shading and depth-tested pixels."""
    if room_frame is not None:
        e1, e2, up = _camera_room_basis(room_frame)
    view_right, view_up, view_fwd = _camera_frame_for_view(view_type, e1, e2, up)
    non_empty = [p for p in sorted(parts, key=lambda x: x.part_id) if p.vertices.shape[0] > 0]
    meshes = {p.part_id: p.to_trimesh() for p in non_empty if len(p.faces)}
    ghosted, protrusion_hint = _ghost_enclosures(meshes) if view_type == "iso" else (set(), None)
    if protrusion_hint is not None:
        horizontal_fwd = view_fwd - (view_fwd @ up) * up
        if (protrusion_hint @ horizontal_fwd) > 0.0:
            view_right, view_up, view_fwd = _camera_frame_for_view(view_type, -e1, -e2, up)
    view_mat = np.vstack([view_right, view_up, view_fwd])

    img = Image.new("RGB", (width, height), (248, 250, 252))
    draw = ImageDraw.Draw(img)
    title_font = _load_font(15)
    label_font = _load_font(12)
    axis_font = _load_font(11)

    if not non_empty:
        _draw_label_pill(draw, (0.5 * width, 0.5 * height), "Empty scene", title_font)
        _draw_corner_compass(draw, height, e1, e2, up, view_right, view_up, view_fwd, axis_font)
        header = title or f"Scene {view_type.upper()} View"
        draw.rectangle([0, 0, width, 34], fill=(241, 245, 249))
        draw.text((14, 8), header, fill=(15, 23, 42), font=title_font)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="PNG")
        return {
            "path": str(out_path),
            "view_type": view_type,
            "part_count": len(parts),
            "slice_height_m": None,
            "size_px": [int(width), int(height)],
            "ghosted_part_ids": [],
        }

    part_vertices = [p.vertices for p in non_empty]
    room_corners = _room_floor_corners(room_frame) if room_frame is not None else None
    if room_corners is not None:
        part_vertices.append(room_corners)
    all_verts = np.vstack(part_vertices)
    scene_min = all_verts.min(axis=0)
    scene_max = all_verts.max(axis=0)
    scene_center = 0.5 * (scene_min + scene_max)

    cam_all = (all_verts - scene_center[None, :]) @ view_mat.T
    xmin, ymin = float(cam_all[:, 0].min()), float(cam_all[:, 1].min())
    xmax, ymax = float(cam_all[:, 0].max()), float(cam_all[:, 1].max())
    span_x = max(xmax - xmin, 1e-3)
    span_y = max(ymax - ymin, 1e-3)

    top_bar = 38.0
    pad_x = min(170.0, 0.23 * width) if room_frame is not None else 68.0
    pad_y = 58.0
    usable_w = max(width - 2.0 * pad_x, 100.0)
    usable_h = max(height - top_bar - 2.0 * pad_y, 100.0)
    scale = min(usable_w / span_x, usable_h / span_y)
    cx_cam = 0.5 * (xmin + xmax)
    cy_cam = 0.5 * (ymin + ymax)
    cx_img = 0.5 * width
    cy_img = top_bar + 0.5 * (height - top_bar)

    def project_pts(pts: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        c = (pts - scene_center[None, :]) @ view_mat.T
        px = cx_img + (c[:, 0] - cx_cam) * scale
        py = cy_img - (c[:, 1] - cy_cam) * scale
        return np.column_stack([px, py]), c[:, 2]

    # Keep the source iso mesh so simplification cannot remove a small protruding cap.
    total_raw_tris = sum(int(p.faces.shape[0]) for p in non_empty)
    max_scene_tris = 4000

    key_light = _unit(-0.35 * view_right - 0.65 * view_fwd + 0.68 * view_up)
    fill_light = _unit(0.45 * view_right - 0.55 * view_fwd - 0.25 * view_up)

    pixels = np.asarray(img).copy()
    z_buffer = np.full((height, width), np.inf)
    if ghosted:
        ghost_pixels = np.empty_like(pixels)
        ghost_depth = np.full_like(z_buffer, np.inf)
    ghost_edges: list[NDArray[np.float64]] = []
    highlight_sil_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    label_candidates: list[tuple[float, float, str, bool]] = []

    for part in non_empty:
        if part.faces.shape[0] == 0:
            continue
        mesh = meshes[part.part_id]
        is_hl = part.part_id in highlight_set
        is_ghost = part.part_id in ghosted
        base_rgb = np.asarray(colors[part.part_id], dtype=np.float64)
        verts = part.vertices
        faces = part.faces
        did_simplify = False

        if view_type != "iso" and total_raw_tris > max_scene_tris and faces.shape[0] > 400:
            part_budget = max(
                600,
                int(max_scene_tris * (faces.shape[0] / max(total_raw_tris, 1))),
            )
            verts, faces = _simplify_mesh_grid(verts, faces, part_budget)
            did_simplify = True
        v0 = verts[faces[:, 0]]
        v1 = verts[faces[:, 1]]
        v2 = verts[faces[:, 2]]
        cross = np.cross(v1 - v0, v2 - v0)
        n_norm = np.linalg.norm(cross, axis=1, keepdims=True)
        valid_tri = n_norm[:, 0] > 1e-12
        if not np.any(valid_tri):
            continue
        faces = faces[valid_tri]
        normals = cross[valid_tri] / n_norm[valid_tri]

        facing_dot = normals @ view_fwd
        proj_v, depth_v = project_pts(verts)
        if is_ghost:
            creases = mesh.face_adjacency_edges[mesh.face_adjacency_angles > math.radians(18.0)]
            silhouette = _extract_silhouette_edges(faces, facing_dot <= 0.0)
            edges = np.unique(np.sort(np.vstack([creases, silhouette]), axis=1), axis=0)
            ghost_edges.extend(np.column_stack([proj_v, depth_v])[edges])
        elif is_hl:
            for ia, ib in _extract_silhouette_edges(faces, facing_dot <= 0.0):
                highlight_sil_segs.append((tuple(proj_v[ia]), tuple(proj_v[ib])))

        if not did_simplify and mesh.is_volume:
            keep = facing_dot <= 0.0
            faces = faces[keep]
            normals = normals[keep]

        ndotl_key = np.clip(np.abs(normals @ key_light), 0.0, 1.0)
        ndotl_fill = np.clip(np.abs(normals @ fill_light), 0.0, 1.0)
        shades = 0.42 + 0.48 * ndotl_key + 0.10 * ndotl_fill
        fills = np.clip(shades[:, None] * base_rgb, 0, 255).astype(np.uint8)
        canvas, depth = (ghost_pixels, ghost_depth) if is_ghost else (pixels, z_buffer)
        _rasterize_triangles(canvas, depth, proj_v[faces], depth_v[faces], fills)

        cen_px, _ = project_pts(part.vertices.mean(axis=0, keepdims=True))
        label_candidates.append((float(cen_px[0, 0]), float(cen_px[0, 1]), part.part_id, is_hl))

    if ghosted:
        in_front = ghost_depth < z_buffer
        pixels[in_front] = np.rint(0.80 * pixels[in_front] + 0.20 * ghost_pixels[in_front])
        _overlay_ghost_wireframe(pixels, z_buffer, ghost_depth, ghost_edges, 1.0 / scale)

    img = Image.fromarray(pixels)
    draw = ImageDraw.Draw(img)
    for p0, p1 in highlight_sil_segs:
        draw.line([p0, p1], fill=(30, 41, 59), width=2)

    if label_candidates:
        hl_map = {pid: hl for _, _, pid, hl in label_candidates}
        placed = _deoverlap_labels(
            [(lx, ly, pid) for lx, ly, pid, _ in label_candidates],
            width=width,
            height=height,
        )
        for lx, ly, pid in placed:
            is_hl = hl_map.get(pid, False)
            _draw_label_pill(
                draw,
                (lx, ly),
                pid,
                label_font,
                text_color=(15, 23, 42),
                bg_color=(226, 232, 240) if is_hl else (255, 255, 255),
                border_color=(30, 41, 59) if is_hl else (148, 163, 184),
            )

    _draw_corner_compass(draw, height, e1, e2, up, view_right, view_up, view_fwd, axis_font)
    _draw_scale_bar(draw, width, height, scale, axis_font)
    if room_frame is not None and room_corners is not None:
        projected_corners, _ = project_pts(room_corners)
        _draw_room_margins(draw, projected_corners, room_frame, width)

    header = (
        f"{title} | {view_type.upper()} view"
        if title
        else f"Scene {view_type.upper()} View (neutral colors by anonymous part_id)"
    )
    draw.rectangle([0, 0, width, 34], fill=(241, 245, 249))
    draw.text((14, 8), header, fill=(15, 23, 42), font=title_font)
    if ghosted:
        ghost_caption = f"Translucent enclosure wireframe: {', '.join(sorted(ghosted))}"
        draw.text((14, 40), ghost_caption, font=label_font, fill=(39, 55, 74))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return {
        "path": str(out_path),
        "view_type": view_type,
        "part_count": len(parts),
        "slice_height_m": None,
        "size_px": [int(width), int(height)],
        "ghosted_part_ids": sorted(ghosted),
    }


def render_scene_view(
    parts: Sequence[RawPart],
    up_axis: NDArray[np.float64] | Sequence[float],
    view_type: Literal["iso", "top", "front", "side", "slice"],
    out_path: Path | str,
    *,
    slice_height_m: float | None = None,
    highlight_ids: Sequence[str] = (),
    title: str = "",
    width: int = 960,
    height: int = 720,
    room_frame: RoomFrame | None = None,
) -> dict[str, Any]:
    """Universal neutral 3D software renderer (pure numpy + Pillow, zero semantic leakage).

    Works on any 3D scene/model (rooms, sphere+cube, rocket+launchpad, assemblies) with
    arbitrary ``up_axis``. Assigns neutral colors deterministically by sorted anonymous
    ``part_id``, draws anonymous ``part_id`` callouts, metric scale bar, and a clear
    ``(+e1, +e2, +up)`` orientation compass. A supplied room frame orients a top view
    and anchors its four labeled margins. Iso views ghost larger enclosures with confirmed
    solid overlap so the occluded geometry remains visible.
    """
    if view_type not in _VALID_VIEW_TYPES:
        raise ValueError(
            f"Unsupported view_type={view_type!r}. Expected one of {_VALID_VIEW_TYPES}."
        )
    if width < 64 or height < 64:
        raise ValueError(f"Render dimensions must be >= 64x64, got {width}x{height}.")

    e1, e2, up = _universal_basis(up_axis)
    colors = assign_neutral_colors(parts)
    hl_set = set(highlight_ids)
    target_path = Path(out_path)

    if view_type == "slice":
        return _render_scene_slice(
            parts,
            e1,
            e2,
            up,
            colors,
            hl_set,
            target_path,
            slice_height_m=slice_height_m,
            title=title,
            width=int(width),
            height=int(height),
        )
    return _render_scene_ortho(
        parts,
        view_type,
        e1,
        e2,
        up,
        colors,
        hl_set,
        target_path,
        title=title,
        width=int(width),
        height=int(height),
        room_frame=room_frame if view_type == "top" else None,
    )
