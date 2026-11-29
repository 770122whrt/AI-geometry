# Identify: Anonymous room geometry and enclosure membership

Use this playbook when identifying anonymous room meshes purely from geometry (no names, materials, or hierarchy).

## 1. Room Shell & Reference Frame
1. Call `list_parts` to inspect the spatial groups and dimensions. Use `inspect_part(part_ids=[...])` to check geometry and nearest neighbors in a batch.
2. **Floor**: Largest horizontal thin slab (`is_thin_slab=True`) at the bottom of the room group, supporting walls and freestanding objects on its top face (`h=0`).
3. **Walls**: Find vertical slabs along the floor footprint. After `annotate_part` records verified roles for the floor, walls and related parts, call `build_scene_graph` to build the local frame. For an open front, `+v` points from the front inward toward the back wall.

## 2. Wall Through-Openings vs. Solid Walls
Run `inspect_slab_features(part_id=..., mode='openings')` on each vertical wall:
- **Floor-level through-opening** (`touches_slab_bottom=True`, `sill ≈ 0`): door cutout.
- **Elevated through-opening** (`touches_slab_bottom=False`, `sill > 0`): window cutout.
- **No through-opening**: solid wall.

## 3. Distinguishing Wall-Mounted Components
Use `query_slab_contact(target_id=..., slab_id=...)` to test wall attachment. Use `measure_relation` for support and contact evidence.
- **Door assembly**: Wall-mounted pieces overlap a floor-level through-opening. For the handle, verify its attachment to the door leaf.
- **Window assembly**: The hollow surround and the thin inner pane overlap an elevated through-opening.
- **Picture assembly**: Evidence includes attachment to the wall surface and `overlaps_through_opening=False`.
- **Chair (furniture)**: Check support on the floor and footprint inside the enclosure. Cite the geometric `enclosure_group_id` from `build_scene_graph.furniture_enclosure`.

## 4. Merged Multi-Component Meshes
When a part reports `component_count > 1` (e.g. window frame and picture frame merged into one mesh):
1. Call `split_components(part_id=...)` for subregions. For a fused orthogonal structural assembly, try `mode='connected_or_planar_slabs'`.
2. Run `query_slab_contact` on each subregion and candidate wall.
3. Use `annotate_part` with the host and opening evidence for each supported role.

## 5. Mandatory `unknown` Policy
If an anonymous part lacks decisive evidence, use `annotate_part` with `label='unknown'` and `missing_info` describing the missing geometry, such as absent wall attachment or floor support.

When asked which room contains a chair, give the supported geometric group and floor evidence. State `room_semantic_name: unknown` (未知) and cite `missing_information: ["room_name_or_number", "functional_category_metadata"]`. The scene's anonymous room node and group ID identify the geometric enclosure.

The original room driver exposes `describe_part`, `split_part_regions`, `find_openings`, and `query_wall_attachment`. Use its `behind_through_opening` field as opening evidence, record roles with `set_label`, and use `build_room_map` to export the verified map.
