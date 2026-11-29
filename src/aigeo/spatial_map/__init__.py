"""Spatial map layer: confirmed roles, room frame (u/v/up), openings, and measurements."""

from aigeo.spatial_map.branch import BranchMeta, BranchStore
from aigeo.spatial_map.feasible import (
    FeasibleMarginsReport,
    RepairCandidate,
    query_feasible_margins,
)
from aigeo.spatial_map.frame import (
    RoomFrame,
    build_room_frame,
    place_part_at_uv,
    rotate_part_around_axis,
    translate_part_uv,
)
from aigeo.spatial_map.model import RoleAssignment, SpatialMap, load_roles_file, resolve_roles
from aigeo.spatial_map.motion import (
    EnclosureBaselineSpec,
    EnclosureWindowShape,
    ParametricEnclosureModel,
    ParametricEnclosureState,
    infer_hinge_axis,
    linear_sweep_collision,
    rotational_sweep_collision,
    translate_part_world,
    translate_parts_along,
)
from aigeo.spatial_map.openings import WallOpening, detect_wall_openings, door_distance_m
from aigeo.spatial_map.params import export_room_params
from aigeo.spatial_map.render import (
    assign_neutral_colors,
    render_room_v1_views,
    render_scene_view,
    render_topview_evidence_png,
)
from aigeo.spatial_map.rules import (
    RuleCheckResult,
    RuleStatus,
    check_all_room_rules,
    check_door_clearance,
    check_footprint_in_floor,
    check_furniture_count,
    check_wall_penetration,
)
from aigeo.spatial_map.scene_graph import (
    EdgeRelation,
    NodeKind,
    SceneEdge,
    SceneGraph,
    SceneNode,
    StoryLevel,
    build_scene_graph,
    detect_story_levels,
    load_spatial_map,
)

__all__ = [
    "BranchMeta",
    "BranchStore",
    "EdgeRelation",
    "EnclosureBaselineSpec",
    "EnclosureWindowShape",
    "FeasibleMarginsReport",
    "NodeKind",
    "ParametricEnclosureModel",
    "ParametricEnclosureState",
    "RepairCandidate",
    "RoleAssignment",
    "RoomFrame",
    "RuleCheckResult",
    "RuleStatus",
    "SceneEdge",
    "SceneGraph",
    "SceneNode",
    "SpatialMap",
    "StoryLevel",
    "WallOpening",
    "assign_neutral_colors",
    "build_room_frame",
    "build_scene_graph",
    "check_all_room_rules",
    "check_door_clearance",
    "check_footprint_in_floor",
    "check_furniture_count",
    "check_wall_penetration",
    "detect_story_levels",
    "detect_wall_openings",
    "door_distance_m",
    "export_room_params",
    "infer_hinge_axis",
    "linear_sweep_collision",
    "load_roles_file",
    "load_spatial_map",
    "place_part_at_uv",
    "query_feasible_margins",
    "render_room_v1_views",
    "render_scene_view",
    "render_topview_evidence_png",
    "resolve_roles",
    "rotate_part_around_axis",
    "rotational_sweep_collision",
    "translate_part_uv",
    "translate_part_world",
    "translate_parts_along",
]
