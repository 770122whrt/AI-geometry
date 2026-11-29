"""Deterministic pure-numerical geometry kernel (no semantics, no axis assumptions)."""

from aigeo.kernel.contact import footprint_containment, solid_intersection_volume_m3
from aigeo.kernel.distance import (
    aabb_distance_lower_bound,
    mesh_surface_distance,
    points_to_mesh_distance,
    polygon_to_segment_distance_2d,
)
from aigeo.kernel.edit import (
    cut_and_cap_horizontal,
    export_part_glb,
    export_parts_glb,
    raise_box_top,
)
from aigeo.kernel.footprint import (
    footprint_aabb_uv,
    footprint_center_uv,
    project_mesh_footprint,
    project_points_uv,
)
from aigeo.kernel.section import find_section_height_for_area, horizontal_section_area
from aigeo.kernel.tol import (
    ANG_RES_DEG,
    ANG_TOL_RAD,
    AREA_EPS,
    LEN_TOL,
    NORMAL_DOT_TOL,
    REL_TOL,
    VOL_EPS,
)
from aigeo.kernel.validate import (
    MeshValidationReport,
    validate_glb_batch_in_subprocess,
    validate_glb_in_subprocess,
    validate_reloaded_glb,
)
from aigeo.kernel.volume import (
    ideal_sphere_cut_metrics,
    ideal_sphere_metrics,
    ideal_sphere_section_height,
    mesh_volume_and_area,
)

__all__ = [
    "ANG_RES_DEG",
    "ANG_TOL_RAD",
    "AREA_EPS",
    "LEN_TOL",
    "MeshValidationReport",
    "NORMAL_DOT_TOL",
    "REL_TOL",
    "VOL_EPS",
    "aabb_distance_lower_bound",
    "cut_and_cap_horizontal",
    "export_part_glb",
    "export_parts_glb",
    "find_section_height_for_area",
    "footprint_aabb_uv",
    "footprint_center_uv",
    "footprint_containment",
    "horizontal_section_area",
    "ideal_sphere_cut_metrics",
    "ideal_sphere_metrics",
    "ideal_sphere_section_height",
    "mesh_surface_distance",
    "mesh_volume_and_area",
    "points_to_mesh_distance",
    "polygon_to_segment_distance_2d",
    "project_mesh_footprint",
    "project_points_uv",
    "raise_box_top",
    "solid_intersection_volume_m3",
    "validate_glb_batch_in_subprocess",
    "validate_glb_in_subprocess",
    "validate_reloaded_glb",
]
