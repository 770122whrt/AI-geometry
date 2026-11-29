"""Hand-written SVG generator for room top-view evidence diagrams (no matplotlib)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from html import escape

from shapely.geometry import LineString, MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry

from aigeo.io import RawPart
from aigeo.kernel import footprint_center_uv, project_mesh_footprint
from aigeo.spatial_map import RoomFrame, WallOpening


@dataclass(frozen=True)
class DisplacementArrow:
    """Optional repair vector rendered in room (u, v) coordinates (meters)."""

    start_uv: tuple[float, float]
    end_uv: tuple[float, float]
    label: str = ""


def _geom_to_svg_paths(
    geom: BaseGeometry,
    to_px: callable,
) -> list[str]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        polys = [geom]
    elif isinstance(geom, MultiPolygon):
        polys = list(geom.geoms)
    else:
        polys = [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]

    paths: list[str] = []
    for poly in polys:
        pts = [to_px(x, y) for x, y in poly.exterior.coords]
        d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in pts) + " Z"
        paths.append(d)
    return paths


def render_topview_svg(
    *,
    frame: RoomFrame,
    walls: Sequence[RawPart],
    door_openings: Sequence[WallOpening],
    furniture: Sequence[RawPart],
    door_clearance_m: float = 1.0,
    title: str = "Room Top-View Evidence",
    arrows: Sequence[DisplacementArrow] = (),
    extra_furniture: Sequence[tuple[RawPart, str, str]] = (),
) -> str:
    """Render a clean 2D top-view SVG in room (u, v) coordinates (meters).

    Shows floor boundary, walls, local u/v axes, door threshold segment, clearance forbidden zone,
    furniture footprint(s), and optional repair arrows.
    """
    scale = 110.0  # pixels per meter
    margin_m = 0.65
    w_m = frame.net_width_m + 2.0 * margin_m
    h_m = frame.net_depth_m + 2.0 * margin_m
    svg_w = w_m * scale
    svg_h = h_m * scale + 55.0  # top title bar

    def to_px(u: float, v: float) -> tuple[float, float]:
        # +u goes right; +v goes upward on page (looking from open front side at bottom into room)
        px = (u + margin_m) * scale
        py = 45.0 + (frame.net_depth_m + margin_m - v) * scale
        return px, py

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w:.0f}" height="{svg_h:.0f}" '
        f'viewBox="0 0 {svg_w:.0f} {svg_h:.0f}" font-family="Segoe UI, Arial, sans-serif">',
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" '
        'markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="#1d4ed8"/></marker></defs>',
        f'<rect width="{svg_w:.0f}" height="{svg_h:.0f}" fill="#ffffff"/>',
        f'<text x="16" y="28" font-size="16" font-weight="600" fill="#111827">'
        f"{escape(title)}</text>",
    ]

    # Floor rectangle [0, net_width] x [0, net_depth]
    f_tl = to_px(0.0, frame.net_depth_m)
    f_br = to_px(frame.net_width_m, 0.0)
    lines.append(
        f'<rect x="{f_tl[0]:.1f}" y="{f_tl[1]:.1f}" '
        f'width="{f_br[0] - f_tl[0]:.1f}" height="{f_br[1] - f_tl[1]:.1f}" '
        'fill="#f8fafc" stroke="#334155" stroke-width="2"/>'
    )

    # Walls projected onto (u, v)
    for wall in walls:
        wfp = project_mesh_footprint(
            wall.vertices, wall.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        for d in _geom_to_svg_paths(wfp, to_px):
            lines.append(f'<path d="{d}" fill="#94a3b8" stroke="#475569" stroke-width="1"/>')

    # Door clearance forbidden zone clipped to floor
    floor_box = box(0.0, 0.0, frame.net_width_m, frame.net_depth_m)
    for opening in door_openings:
        seg = LineString([opening.threshold_p0_uv, opening.threshold_p1_uv])
        zone = seg.buffer(door_clearance_m, quad_segs=24).intersection(floor_box)
        for d in _geom_to_svg_paths(zone, to_px):
            lines.append(
                f'<path d="{d}" fill="#ef4444" fill-opacity="0.16" '
                'stroke="#dc2626" stroke-width="1.5" stroke-dasharray="6,4"/>'
            )
        p0 = to_px(*opening.threshold_p0_uv)
        p1 = to_px(*opening.threshold_p1_uv)
        lines.append(
            f'<line x1="{p0[0]:.1f}" y1="{p0[1]:.1f}" x2="{p1[0]:.1f}" y2="{p1[1]:.1f}" '
            'stroke="#dc2626" stroke-width="5" stroke-linecap="round"/>'
        )
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        lines.append(
            f'<text x="{mx - 8:.1f}" y="{my:.1f}" text-anchor="end" '
            'font-size="11" fill="#b91c1c" font-weight="600">Door</text>'
        )

    # Primary furniture footprints
    for item in furniture:
        fp = project_mesh_footprint(
            item.vertices, item.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        for d in _geom_to_svg_paths(fp, to_px):
            lines.append(
                f'<path d="{d}" fill="#3b82f6" fill-opacity="0.45" '
                'stroke="#1d4ed8" stroke-width="2"/>'
            )
        uc, vc = footprint_center_uv(fp)
        cx, cy = to_px(uc, vc)
        lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.5" fill="#1e3a8a"/>')
        lines.append(
            f'<text x="{cx + 8:.1f}" y="{cy - 6:.1f}" font-size="11" fill="#1e3a8a">'
            f"{escape(item.part_id)} ({uc:.2f}, {vc:.2f})</text>"
        )

    # Optional secondary footprints (e.g. repaired position)
    for item, color, label in extra_furniture:
        fp = project_mesh_footprint(
            item.vertices, item.faces, frame.origin, frame.u_axis, frame.v_axis
        )
        for d in _geom_to_svg_paths(fp, to_px):
            lines.append(
                f'<path d="{d}" fill="{color}" fill-opacity="0.35" '
                f'stroke="{color}" stroke-width="2"/>'
            )
        uc, vc = footprint_center_uv(fp)
        cx, cy = to_px(uc, vc)
        lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.5" fill="{color}"/>')
        lines.append(
            f'<text x="{cx + 8:.1f}" y="{cy + 14:.1f}" font-size="11" fill="{color}">'
            f"{escape(label)} ({uc:.2f}, {vc:.2f})</text>"
        )

    # Optional displacement arrows
    for arr in arrows:
        sx, sy = to_px(*arr.start_uv)
        ex, ey = to_px(*arr.end_uv)
        lines.append(
            f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
            'stroke="#1d4ed8" stroke-width="2.2" marker-end="url(#arrow)"/>'
        )
        if arr.label:
            mx, my = 0.5 * (sx + ex), 0.5 * (sy + ey) - 6.0
            lines.append(
                f'<text x="{mx:.1f}" y="{my:.1f}" text-anchor="middle" '
                f'font-size="11" fill="#1d4ed8" font-weight="600">{escape(arr.label)}</text>'
            )

    # Local frame axes (+u, +v) at front-left origin (0, 0)
    o_px = to_px(0.0, 0.0)
    u_px = to_px(0.7, 0.0)
    v_px = to_px(0.0, 0.7)
    lines.append(
        f'<line x1="{o_px[0]:.1f}" y1="{o_px[1]:.1f}" x2="{u_px[0]:.1f}" y2="{u_px[1]:.1f}" '
        'stroke="#0f766e" stroke-width="2.5"/>'
    )
    lines.append(
        f'<line x1="{o_px[0]:.1f}" y1="{o_px[1]:.1f}" x2="{v_px[0]:.1f}" y2="{v_px[1]:.1f}" '
        'stroke="#0f766e" stroke-width="2.5"/>'
    )
    lines.append(
        f'<text x="{u_px[0] + 5:.1f}" y="{u_px[1] + 4:.1f}" font-size="12" '
        'font-weight="700" fill="#0f766e">+u (right)</text>'
    )
    lines.append(
        f'<text x="{v_px[0] - 6:.1f}" y="{v_px[1] - 6:.1f}" text-anchor="end" font-size="12" '
        'font-weight="700" fill="#0f766e">+v (inward)</text>'
    )

    # Footer legend
    lines.append(
        f'<text x="16" y="{svg_h - 14:.1f}" font-size="11" fill="#475569">'
        f"Room: {frame.net_width_m:.3f} m x {frame.net_depth_m:.3f} m | "
        f"Door clearance zone: {door_clearance_m:.2f} m (dashed red) | Open edge v=0</text>"
    )
    lines.append("</svg>\n")
    return "\n".join(lines)
