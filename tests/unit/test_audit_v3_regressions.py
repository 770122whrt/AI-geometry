"""Deterministic regressions for the strict examiner audit acceptance matrix."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import manifold3d as m3
import numpy as np
import pytest
import trimesh
from shapely.geometry import Polygon, box

from aigeo.agent.loop import _execute_single_tool, transform_context
from aigeo.agent.types import AssistantMessage, ToolResultMessage
from aigeo.agent.unified import UnifiedGeoSession, build_unified_tools
from aigeo.eval import generate_summary_markdown
from aigeo.facts import SceneFacts, detect_slab_through_openings, extract_scene_facts
from aigeo.facts.relations import split_part_into_components
from aigeo.facts.slabs import split_orthogonal_slabs
from aigeo.io import RawPart, RawScene, load_glb, load_ifc, load_usd
from aigeo.kernel import (
    aabb_distance_lower_bound,
    export_part_glb,
    mesh_surface_distance,
    solid_intersection_volume_m3,
)
from aigeo.spatial_map import BranchStore, detect_wall_openings
from aigeo.spatial_map import render as geo_render
from aigeo.spatial_map.frame import RoomFrame, rotate_part_around_axis
from aigeo.spatial_map.motion import ParametricEnclosureModel, rotational_sweep_collision
from aigeo.tasks.t03a import find_model_a_parts
from aigeo.tasks.t09 import identify_room_pure_geometry


def test_v3_01_model_a_boundary_clearance_and_tangency(
    official_scene: RawScene, official_facts: SceneFacts, tmp_path: Path
) -> None:
    sphere_id, cube_id = find_model_a_parts(official_scene, official_facts)
    sphere, cube = official_scene.get(sphere_id), official_scene.get(cube_id)
    sphere_center = (sphere.vertices.min(axis=0) + sphere.vertices.max(axis=0)) / 2
    cube_center = cube.vertices.mean(axis=0)
    branches = BranchStore(official_scene)
    session = UnifiedGeoSession(official_scene, official_facts, branches, tmp_path)
    tools = {tool.name: tool for tool in build_unified_tools()}
    for offset, expected, clearance in (
        (0.0, "strictly_inside", 0.25),
        (0.25, "internal_tangent", 0.0),
        (0.75, "intersecting", -0.5),
        (2.25, "external_tangent", -2.0),
        (2.75, "outside", -2.5),
    ):
        branch_id = f"offset_{offset}"
        branches.fork("main", branch_id)
        shifted = cube_center + np.array([offset, 0.0, 0.0]) - sphere_center
        branches.set_part(branch_id, RawPart(sphere_id, sphere.vertices + shifted, sphere.faces))
        result = _execute_single_tool(
            tools,
            call_id=branch_id,
            tool_name="measure_relation",
            arguments={"branch_id": branch_id, "part_a": sphere_id, "part_b": cube_id},
            session=session,
            finish_with_siblings=False,
        )
        assert not result.is_error, result.content
        details = result.details
        region = details["region_relation_a_to_b"]
        assert region["relation"] == expected
        assert region["signed_boundary_clearance_m"] == pytest.approx(clearance, abs=1e-4)
        analytic = region["sphere_reference"]
        assert analytic["signed_boundary_clearance_m"] == pytest.approx(clearance, abs=1e-6)
        assert analytic["radius_m"] == pytest.approx(1.0, abs=1e-6)
        if offset <= 0.25:
            assert details["surface_distance_m"] == pytest.approx(clearance, abs=1e-4)
            assert details["volume_a_outside_b_m3"] == 0.0
        if offset == 2.25:
            assert details["topology"] == "edge_or_point_contact"
            assert details["contact_area_m2"] == 0.0
            assert details["intersection_volume_m3"] == 0.0


def test_v3_02_open_shell_with_overlapping_world_aabb() -> None:
    slab = trimesh.creation.box(extents=[4.0, 0.2, 2.0])
    shell = trimesh.creation.box(extents=[0.2, 0.15, 0.4])
    shell.update_faces(shell.face_normals[:, 2] < 0.5)
    shell.apply_translation([0.0, 0.425, 0.0])
    rotation = trimesh.transformations.rotation_matrix(np.pi / 4, [0, 0, 1])
    slab.apply_transform(rotation)
    shell.apply_transform(rotation)
    assert not shell.is_watertight
    assert np.all(shell.bounds[0] > slab.bounds[0])
    assert np.all(shell.bounds[1] < slab.bounds[1])
    args = (shell.vertices, shell.faces, slab.vertices, slab.faces)
    assert mesh_surface_distance(*args) == pytest.approx(0.25)
    assert solid_intersection_volume_m3(*args) == (0.0, "surface_disjoint_non_manifold")


def test_v3_non_manifold_contact_detects_an_edge_piercing_a_face() -> None:
    horizontal = np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 2.0, 0.0]])
    crossing = np.array([[0.5, 0.5, -0.3], [0.6, 0.5, 0.31], [0.5, 0.6, -0.3]])
    face = np.array([[0, 1, 2]], dtype=np.int64)
    args = (horizontal, face, crossing, face)
    assert mesh_surface_distance(*args, exact=True) == 0.0
    assert solid_intersection_volume_m3(*args) == (0.0, "surface_contact_non_manifold")


def test_v3_shell_repair_welds_vertices_and_reorients_on_a_copy() -> None:
    cube = trimesh.creation.box()
    exploded_vertices = cube.vertices[cube.faces].reshape(-1, 3)
    exploded_faces = np.arange(len(exploded_vertices)).reshape(-1, 3)
    exploded_faces[0] = exploded_faces[0, ::-1]
    assert not trimesh.Trimesh(
        vertices=exploded_vertices, faces=exploded_faces, process=False
    ).is_watertight
    exploded_vertices.setflags(write=False)
    exploded_faces.setflags(write=False)
    translated = cube.copy().apply_translation([0.5, 0.0, 0.0])

    volume, method = solid_intersection_volume_m3(
        exploded_vertices, exploded_faces, translated.vertices, translated.faces
    )
    assert method == "manifold3d"
    assert volume == pytest.approx(0.5)


def _write_audit_usd(path: Path) -> None:
    pytest.importorskip("pxr")
    from pxr import Gf, Usd, UsdGeom

    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    mesh = trimesh.creation.box(extents=(0.8, 0.4, 3.4))
    mesh.apply_translation([2.0, 0.2, 1.7])
    UsdGeom.Xform.Define(stage, "/Hidden").CreateVisibilityAttr(UsdGeom.Tokens.invisible)
    UsdGeom.Xform.Define(stage, "/Proxy").CreatePurposeAttr(UsdGeom.Tokens.proxy)
    for prim_path in ("/Visible", "/Hidden/Mesh", "/Proxy/Mesh", "/Guide"):
        usd_mesh = UsdGeom.Mesh.Define(stage, prim_path)
        usd_mesh.CreatePointsAttr([Gf.Vec3f(*point) for point in mesh.vertices])
        usd_mesh.CreateFaceVertexCountsAttr([3] * len(mesh.faces))
        usd_mesh.CreateFaceVertexIndicesAttr(mesh.faces.flatten().tolist())
        if prim_path == "/Guide":
            usd_mesh.CreatePurposeAttr(UsdGeom.Tokens.guide)
    stage.GetRootLayer().Save()


def _write_audit_ifc(path: Path) -> None:
    pytest.importorskip("ifcopenshell")
    import ifcopenshell.api.context as context
    import ifcopenshell.api.geometry as geometry
    import ifcopenshell.api.project as project
    import ifcopenshell.api.root as root
    import ifcopenshell.api.unit as unit

    model = project.create_file(version="IFC4")
    root.create_entity(model, ifc_class="IfcProject")
    unit.assign_unit(model, units=[unit.add_si_unit(model, unit_type="LENGTHUNIT")])
    model_context = context.add_context(model, context_type="Model")
    body_context = context.add_context(
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model_context,
    )
    corner = model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    bounds = model.create_entity(
        "IfcBoundingBox",
        Corner=corner,
        XDim=9.0,
        YDim=9.0,
        ZDim=9.0,
    )
    box = model.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=body_context,
        RepresentationIdentifier="Box",
        RepresentationType="BoundingBox",
        Items=(bounds,),
    )
    box_only = root.create_entity(model, ifc_class="IfcBuildingElementProxy")
    geometry.assign_representation(model, product=box_only, representation=box)
    clearance_context = context.add_context(
        model,
        context_type="Model",
        context_identifier="Clearance",
        target_view="MODEL_VIEW",
        parent=model_context,
    )
    clearance = geometry.add_wall_representation(
        model,
        context=clearance_context,
        length=8.0,
        thickness=8.0,
        height=8.0,
    )
    geometry.assign_representation(model, product=box_only, representation=clearance)
    wall = root.create_entity(model, ifc_class="IfcWall")
    geometry.assign_representation(model, product=wall, representation=box)
    body = geometry.add_wall_representation(
        model,
        context=body_context,
        length=0.8,
        thickness=0.4,
        height=3.4,
    )
    geometry.assign_representation(model, product=wall, representation=body)
    placement = np.eye(4)
    placement[0, 3] = 1.6
    geometry.edit_object_placement(model, product=wall, matrix=placement)
    model.write(str(path))


@pytest.mark.parametrize("fmt", ["usd", "ifc"])
def test_v3_03_format_helpers_and_glb_up_axis(tmp_path: Path, fmt: str) -> None:
    source = tmp_path / ("mixed.usda" if fmt == "usd" else "mixed.ifc")
    if fmt == "usd":
        _write_audit_usd(source)
        scene = load_usd(source)
    else:
        _write_audit_ifc(source)
        scene = load_ifc(source)

    assert len(scene.parts) == 1
    assert scene.source_up_axis == (0.0, 0.0, 1.0)
    part = scene.parts[0]
    assert np.ptp(part.vertices, axis=0) == pytest.approx([0.8, 0.4, 3.4])
    assert part.vertices[:, 0].min() == pytest.approx(1.6)

    out = export_part_glb(part, tmp_path / "upright.glb", up_axis=np.array(scene.source_up_axis))
    reloaded = load_glb(out).parts[0]
    assert np.ptp(reloaded.vertices, axis=0) == pytest.approx([0.8, 3.4, 0.4])
    assert reloaded.vertices[:, 1].min() == pytest.approx(0.0)

    session = UnifiedGeoSession(
        scene=scene,
        facts=extract_scene_facts(scene),
        branches=BranchStore(scene),
        out_dir=tmp_path,
    )
    tool = next(t for t in build_unified_tools() if t.name == "export_verify_glb")
    args = tool.params.model_validate({"branch_id": "main", "filename": "verified.glb"})
    result = tool.execute(args, session).details
    assert result["passed_verification"]
    assert result["reloaded"]["height_span_m"] == pytest.approx(3.4)
    mapping = result["frame_mapping"]
    assert mapping["glb_up_axis"] == [0.0, 1.0, 0.0]
    rotation = np.asarray(mapping["source_to_glb_rotation"])
    assert rotation @ np.asarray(scene.source_up_axis) == pytest.approx([0.0, 1.0, 0.0])
    assert np.linalg.det(rotation) == pytest.approx(1.0)


def test_v3_04_sloped_wall_niche_and_through_openings() -> None:
    thickness = 0.2
    up = np.array([0.0, 1.0, 0.0])
    gable = Polygon([(0, 0), (6, 0), (6, 3), (3, 4), (0, 3)])
    door = box(0.5, 0.0, 1.5, 2.1)
    window = box(3.0, 1.0, 4.4, 2.4)

    def wall_part(profile: Polygon, depth: float) -> trimesh.Trimesh:
        return trimesh.creation.extrude_polygon(profile, depth, engine="manifold")

    wall = wall_part(gable, thickness)
    recessed = wall_part(gable.difference(window), thickness / 2)
    rear = wall_part(gable, thickness / 2).apply_translation([0, 0, thickness / 2])
    niche = trimesh.boolean.union([recessed, rear], engine="manifold")
    open_wall = wall_part(gable.difference(door.union(window)), thickness)

    for mesh in (wall, niche):
        assert not detect_slab_through_openings(RawPart("w", mesh.vertices, mesh.faces), up)
    openings = detect_slab_through_openings(RawPart("w", open_wall.vertices, open_wall.faces), up)
    assert len(openings) == 2
    assert sorted(op.touches_slab_bottom for op in openings) == [False, True]
    assert sorted(op.area_m2 for op in openings) == pytest.approx([1.96, 2.1])


def test_v3_rotational_sweep_finds_substep_overlap() -> None:
    pivot = np.zeros(3)
    axis = np.array([0.0, 0.0, 1.0])
    grazing_angle = 44.743
    grazing_direction = math.radians(grazing_angle)
    beam = trimesh.creation.box(extents=(2.0, 0.00035, 0.5))
    beam.apply_translation((1.0, 0.0, 0.0))
    target = trimesh.creation.box(extents=(0.0012, 0.0012, 1.0))
    target.apply_translation(
        (1.3 * math.cos(grazing_direction), 1.3 * math.sin(grazing_direction), 0.0)
    )
    moving = RawPart("moving", beam.vertices, beam.faces)
    obstacle = RawPart("obstacle", target.vertices, target.faces)
    for angle in (30.0, 60.0):
        pose = rotate_part_around_axis(moving, pivot, axis, angle)
        assert aabb_distance_lower_bound(pose.vertices, obstacle.vertices) == 0.0

    sweep = rotational_sweep_collision(moving, obstacle, pivot, axis, 30.0, 60.0, step_deg=30.0)
    assert sweep["has_contact"] and sweep["has_overlap"]
    start, end = sweep["overlap_intervals_deg"][0]
    assert start < grazing_angle < end
    assert end - start < 0.1
    assert sweep["first_contact_angle_deg"] == pytest.approx(grazing_angle, abs=0.1)


def test_v3_05_window_opening_and_glass_have_equal_area(
    official_scene: RawScene, official_facts: SceneFacts
) -> None:
    frame, openings, _, roles = identify_room_pure_geometry(official_scene, official_facts)
    branches = BranchStore(official_scene)
    branches.fork("main", "circular_window")
    model = ParametricEnclosureModel.from_scene(official_scene, frame, roles, openings)

    metrics = model.apply(
        branches, "circular_window", target_net_width_m=6.0, window_shape="circle"
    )
    wall = branches.get_part("circular_window", model.spec.back_wall_id)
    glass = branches.get_part("circular_window", model.spec.window_glass_ids[0])
    trim = branches.get_part("circular_window", model.spec.window_frame_ids[0])
    wall_uvh = frame.world_to_local(wall.vertices)
    glass_uvh = frame.world_to_local(glass.vertices)
    wall_bounds = np.ptp(wall_uvh, axis=0)
    hole_area = (np.prod(wall_bounds) - wall.to_trimesh().volume) / wall_bounds[1]
    glass_area = glass.to_trimesh().volume / np.ptp(glass_uvh[:, 1])

    assert model.circular_segments >= 128
    assert metrics["all_checks_pass"]
    assert metrics["ideal_circle_radius_m"] == pytest.approx(math.sqrt(1.96 / math.pi), abs=1e-6)
    assert hole_area == pytest.approx(1.96, abs=1e-6)
    assert glass_area == pytest.approx(1.96, abs=1e-6)
    assert frame.world_to_local(trim.vertices)[:, 1].max() == pytest.approx(
        glass_uvh[:, 1].min(), abs=1e-6
    )


def test_v3_05_scaled_window_is_verified_against_the_polygon_span(
    official_scene: RawScene, official_facts: SceneFacts
) -> None:
    frame, _, _, roles = identify_room_pure_geometry(official_scene, official_facts)
    scale = 4.0
    scaled = RawScene(
        parts=tuple(RawPart(p.part_id, p.vertices * scale, p.faces) for p in official_scene.parts),
        source_format=official_scene.source_format,
        source_up_axis=official_scene.source_up_axis,
    )
    frame = replace(
        frame,
        origin=frame.origin * scale,
        net_width_m=frame.net_width_m * scale,
        net_depth_m=frame.net_depth_m * scale,
        wall_height_m=frame.wall_height_m * scale,
    )
    assert frame.left_wall_id is not None and frame.back_wall_id is not None
    openings = (
        *detect_wall_openings(scaled.get(frame.left_wall_id), "left", frame),
        *detect_wall_openings(scaled.get(frame.back_wall_id), "back", frame),
    )
    model = ParametricEnclosureModel.from_scene(scaled, frame, roles, openings)
    branches = BranchStore(scaled)
    branches.fork("main", "circle")
    metrics = model.apply(branches, "circle", target_net_width_m=24.0, window_shape="circle")

    assert metrics["window_width_m"] - metrics["ideal_circle_diameter_m"] > 1e-3
    assert metrics["all_checks_pass"]
    assert metrics["window_glass_projected_area_m2"] == pytest.approx(
        metrics["target_window_area_m2"], abs=1e-6
    )


def test_v3_06_room_membership_keeps_semantic_identity_unknown(
    official_scene: RawScene, official_facts: SceneFacts, tmp_path: Path
) -> None:
    session = UnifiedGeoSession(
        official_scene, official_facts, BranchStore(official_scene), tmp_path
    )
    tools = {tool.name: tool for tool in build_unified_tools()}
    result = _execute_single_tool(
        tools,
        "room_graph",
        "build_scene_graph",
        {"auto_infer_room": True},
        session,
        finish_with_siblings=False,
    )
    assert not result.is_error, result.content
    details = result.details
    (chair_id,) = details["roles"]["chair"]
    membership = details["furniture_enclosure"]
    assert set(membership) == {chair_id}
    assert details["room_group_id"] == "g1"
    path = tmp_path / details["spatial_map_path"]
    spatial_map = json.loads(path.read_text(encoding="utf-8"))
    (room_node,) = [node for node in spatial_map["scene_graph"]["nodes"] if node["kind"] == "room"]
    expected = {
        "enclosure_group_id": "g1",
        "room_semantic_name": "unknown",
        "missing_information": ["room_name_or_number", "functional_category_metadata"],
    }
    for record in (details, membership[chair_id], room_node["metrics"]):
        assert {key: record[key] for key in expected} == expected


def test_v3_06_summary_keeps_live_and_baseline_cohorts(tmp_path: Path) -> None:
    empty = generate_summary_markdown(tmp_path).read_text(encoding="utf-8")
    assert "本地暂无统一实盘结果清单" in empty
    assert "14/14" not in empty

    records = {
        "unified_live/t02a": {"task_id": "t02a", "mode": "unified_live", "passed": True},
        "unified_live/t02c": {"task_id": "t02c", "mode": "unified_live", "passed": False},
        "multiformat_live_usd/t04": {
            "task_id": "t04",
            "mode": "unified_live",
            "source_format": "usd",
            "passed": True,
        },
        "unified_replay/t02c": {
            "task_id": "t02c",
            "mode": "unified_replay",
            "source_format": "glb",
            "passed": True,
        },
        "t04_standard_b2": {
            "task": "t04",
            "mode": "b2",
            "run_id": "t04_standard_b2",
            "passed_acceptance": True,
        },
        "t04_standard_live": {
            "task": "t04",
            "mode": "agent",
            "run_id": "t04_standard_live",
            "passed_acceptance": False,
        },
    }
    for rel_path, record in records.items():
        out = tmp_path / rel_path
        out.mkdir(parents=True)
        (out / "result.json").write_text(json.dumps(record), encoding="utf-8")
    trace = tmp_path / "unified_live" / "t02a" / "trace.jsonl"
    trace.write_text("", encoding="utf-8")

    summary = generate_summary_markdown(tmp_path).read_text(encoding="utf-8")
    assert "共 **2/3** 通过" in summary
    assert "| GLB | `standard` | 1/2 | 1 |" in summary
    assert "| USD | `standard` | 1/1 | 1 |" in summary
    assert "unified_live/t02a/trace.jsonl" in summary
    assert "unified_replay/t02c" not in summary
    assert "| 标准场景 | 1/1 | 0/1 |" in summary
    assert "VLM-only 整题通过率暂无可计分" in summary


def test_v3_inspect_part_batch_matches_singleton(
    official_scene: RawScene, official_facts: SceneFacts, tmp_path: Path
) -> None:
    session = UnifiedGeoSession(
        official_scene, official_facts, BranchStore(official_scene), tmp_path
    )
    tool = next(tool for tool in build_unified_tools() if tool.name == "inspect_part")
    part_ids = [part.part_id for part in official_scene.parts[:2]]
    first = tool.execute(tool.params.model_validate({"part_id": part_ids[0]}), session)
    batch = tool.execute(tool.params.model_validate({"part_ids": part_ids}), session)
    assert [part["part_id"] for part in batch.details["parts"]] == part_ids
    assert batch.details["parts"][0] == first.details


def test_v3_trimmed_history_preserves_call_reference_and_metrics() -> None:
    content = "Triangle diagnostics.\n" * 600 + "[#sweep_old]"
    details = {"surface_distance_m": 0.083529, "overlap_volume_m3": 0.000215}
    older = ToolResultMessage("sweep_old", "sweep_collision", content, details)
    view = transform_context(
        [older, AssistantMessage(text="review complete"), AssistantMessage(text="compose report")],
        max_tool_chars=256,
    )[0]
    assert isinstance(view, ToolResultMessage)
    assert view.content.splitlines()[0] == "[#sweep_old]"
    assert "surface_distance_m" in view.content
    assert "0.083529" in view.content
    assert "overlap_volume_m3" in view.content
    assert "0.000215" in view.content
    assert len(view.content) < len(content)
    assert older.content == content
    assert older.details == {"surface_distance_m": 0.083529, "overlap_volume_m3": 0.000215}
    assert view.details == older.details


def test_v3_planar_slab_partition_of_fused_orthogonal_shell() -> None:
    """A welded shell recovers watertight geometric slabs even off world axes."""
    floor = m3.Manifold.cube((4.0, 5.0, 0.2))
    left = m3.Manifold.cube((0.2, 5.0, 3.0)).translate((0.0, 0.0, 0.2))
    right = left.translate((3.8, 0.0, 0.0))
    back = m3.Manifold.cube((3.6, 0.2, 3.0)).translate((0.2, 4.8, 0.2))
    fused = (floor + left + right + back).to_mesh()
    pose = trimesh.transformations.rotation_matrix(0.34, [1.0, 1.0, -1.0])
    pose[:3, 3] = [27.0, -11.0, 4.0]
    part = RawPart(
        "shell",
        trimesh.transform_points(fused.vert_properties[:, :3], pose),
        fused.tri_verts.astype(np.int64),
    )

    assert len(split_part_into_components(part)) == 1
    slabs = split_orthogonal_slabs(part)
    assert [slab.part_id for slab in slabs] == [f"shell#r{i}" for i in range(4)]
    meshes = [slab.to_trimesh() for slab in slabs]
    assert all(mesh.is_volume for mesh in meshes)
    assert sum(mesh.volume for mesh in meshes) == pytest.approx(part.to_trimesh().volume)

    box = trimesh.creation.box(extents=(2.0, 3.0, 0.2))
    single = RawPart("box", np.asarray(box.vertices), np.asarray(box.faces))
    assert split_orthogonal_slabs(single) == (single,)


def test_v3_iso_pixel_depth_changes_within_triangle() -> None:
    pixels = np.zeros((12, 12, 3), dtype=np.uint8)
    depth = np.full(pixels.shape[:2], np.inf)
    triangle = np.array([[0, 0], [12, 0], [0, 12]], dtype=np.float64)
    triangles = np.stack([triangle, triangle])
    depths = np.array([[0, 3, 0], [2, 1, 2]], dtype=np.float64)
    colors = np.array([[100, 0, 0], [0, 0, 100]], dtype=np.uint8)
    geo_render._rasterize_triangles(pixels, depth, triangles, depths, colors)
    assert tuple(pixels[1, 1]) == (100, 0, 0)
    assert tuple(pixels[1, 8]) == (0, 0, 100)


def test_v3_iso_ghost_uses_real_overlap_not_aabb(tmp_path: Path) -> None:
    cube = trimesh.creation.box(extents=(2.5, 2.5, 2.5))
    shell = RawPart("outer", cube.vertices, cube.faces)
    sphere = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
    for offset in (0.0, 0.75):
        inner = RawPart("inner", sphere.vertices + [offset, 0, 0], sphere.faces)
        rendered = geo_render.render_scene_view(
            [shell, inner], [0, 1, 0], "iso", tmp_path / f"offset_{offset}.png"
        )
        assert rendered["ghosted_part_ids"] == ["outer"]

    diagonal = trimesh.creation.box(extents=(4.0, 0.2, 0.8))
    diagonal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 4.0, [0, 0, 1]))
    nearby = trimesh.creation.box(extents=(0.2, 0.2, 0.2)).apply_translation((0.0, 0.9, 0.0))
    parts = [
        RawPart("beam", diagonal.vertices, diagonal.faces),
        RawPart("nearby", nearby.vertices, nearby.faces),
    ]
    assert np.all(nearby.bounds[0] > diagonal.bounds[0])
    assert np.all(nearby.bounds[1] < diagonal.bounds[1])
    rendered = geo_render.render_scene_view(parts, [0, 0, 1], "iso", tmp_path / "separate.png")
    assert rendered["ghosted_part_ids"] == []


def test_v3_top_room_margins_follow_room_frame(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    frame = RoomFrame(
        origin=np.zeros(3),
        u_axis=np.array([0.0, 1.0, 0.0]),
        v_axis=np.array([-1.0, 0.0, 0.0]),
        up_axis=np.array([0.0, 0.0, 1.0]),
        net_width_m=4.0,
        net_depth_m=3.0,
        wall_height_m=2.8,
        left_wall_id="left",
        right_wall_id="right",
        back_wall_id="back",
        front_wall_id=None,
    )
    floor = trimesh.creation.box(extents=(3.0, 4.0, 0.2)).apply_translation((-1.5, 2.0, -0.1))
    labels = {}
    draw_label = geo_render._draw_label_pill

    def record_label(draw, position, text, font, **style):
        labels[text] = position
        draw_label(draw, position, text, font, **style)

    monkeypatch.setattr(geo_render, "_draw_label_pill", record_label)
    geo_render.render_scene_view(
        [RawPart("floor", floor.vertices, floor.faces)],
        frame.up_axis,
        "top",
        tmp_path / "rotated_room.png",
        room_frame=frame,
    )
    assert labels["LEFT WALL (u=0)"][0] < labels["RIGHT WALL (u=W)"][0]
    assert labels["BACK WALL (v=D)"][1] < labels["OPEN FRONT (v=0)"][1]
