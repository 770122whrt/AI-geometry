"""Wall through-opening detection and door threshold distance calculation (FAQ #7)."""

from __future__ import annotations

from dataclasses import dataclass

from aigeo.facts.relations import slab_openings_in_plane
from aigeo.io import RawPart
from aigeo.kernel import (
    LEN_TOL,
    polygon_to_segment_distance_2d,
    project_mesh_footprint,
)
from aigeo.spatial_map.frame import RoomFrame


@dataclass(frozen=True)
class WallOpening:
    """Detected through-opening carved into a wall mesh (SI units: meters)."""

    wall_part_id: str
    wall_side: str  # "left", "right", "back", "front"
    width_m: float
    height_m: float
    sill_height_m: float
    head_height_m: float
    touches_floor: bool
    # Span along wall horizontal coordinate (v for left/right walls, u for back/front walls)
    span_min_m: float
    span_max_m: float
    # Threshold segment on wall's inner surface in room (u, v) coordinates
    threshold_p0_uv: tuple[float, float]
    threshold_p1_uv: tuple[float, float]
    area_m2: float

    def to_dict(self) -> dict:
        """Convert opening to JSON-serializable dict."""
        return {
            "wall_part_id": self.wall_part_id,
            "wall_side": self.wall_side,
            "width_m": round(self.width_m, 6),
            "height_m": round(self.height_m, 6),
            "sill_height_m": round(self.sill_height_m, 6),
            "head_height_m": round(self.head_height_m, 6),
            "touches_floor": self.touches_floor,
            "span_min_m": round(self.span_min_m, 6),
            "span_max_m": round(self.span_max_m, 6),
            "threshold_p0_uv": [round(x, 6) for x in self.threshold_p0_uv],
            "threshold_p1_uv": [round(x, 6) for x in self.threshold_p1_uv],
            "area_m2": round(self.area_m2, 6),
        }


def detect_wall_openings(
    wall: RawPart,
    wall_side: str,
    frame: RoomFrame,
    *,
    min_opening_area_m2: float = 0.1,
) -> tuple[WallOpening, ...]:
    """Measure through-openings in room coordinates before deducting frames."""
    if wall_side in ("left", "right"):
        t_axis = frame.v_axis
        const_u = 0.0 if wall_side == "left" else frame.net_width_m
    elif wall_side in ("back", "front"):
        t_axis = frame.u_axis
        const_v = frame.net_depth_m if wall_side == "back" else 0.0
    else:
        raise ValueError(f"Unsupported wall_side: {wall_side!r}")

    slab_openings = slab_openings_in_plane(
        wall, frame.origin, t_axis, frame.up_axis, min_opening_area_m2=min_opening_area_m2
    )
    openings: list[WallOpening] = []
    for opening in slab_openings:
        o_tmin, o_tmax = opening.t_min_m, opening.t_max_m
        if wall_side in ("left", "right"):
            p0_uv = (const_u, o_tmin)
            p1_uv = (const_u, o_tmax)
        else:
            p0_uv = (o_tmin, const_v)
            p1_uv = (o_tmax, const_v)

        openings.append(
            WallOpening(
                wall_part_id=wall.part_id,
                wall_side=wall_side,
                width_m=opening.width_m,
                height_m=opening.height_m,
                sill_height_m=opening.h_min_m,
                head_height_m=opening.h_max_m,
                touches_floor=opening.touches_slab_bottom and abs(opening.h_min_m) <= 5 * LEN_TOL,
                span_min_m=o_tmin,
                span_max_m=o_tmax,
                threshold_p0_uv=p0_uv,
                threshold_p1_uv=p1_uv,
                area_m2=opening.area_m2,
            )
        )

    openings.sort(key=lambda o: (o.span_min_m, o.sill_height_m))
    return tuple(openings)


def door_distance_m(
    furniture: RawPart,
    door_opening: WallOpening,
    frame: RoomFrame,
) -> float:
    """Shortest 2D planar distance (m) from footprint to door threshold segment (FAQ #7)."""
    fp = project_mesh_footprint(
        furniture.vertices, furniture.faces, frame.origin, frame.u_axis, frame.v_axis
    )
    return polygon_to_segment_distance_2d(
        fp, door_opening.threshold_p0_uv, door_opening.threshold_p1_uv
    )
