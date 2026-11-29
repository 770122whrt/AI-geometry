"""Multi-format zero-metadata geometry loaders for GLB, USD, and IFC.

Every format extracts ONLY world-space triangle meshes in SI meters:
- All object names, IFC classes/GUIDs/PropertySets, USD prim paths/object attributes,
  materials, colors, and scene hierarchies are stripped immediately at load time.
- Native coordinate axes are preserved so downstream tools infer up from geometry.
  A file-level up-axis convention may be retained for export.
"""

from __future__ import annotations

import random
import zipfile
from pathlib import Path
from typing import Literal

import numpy as np
import trimesh

from aigeo.io.glb import GLTF_UP_AXIS, OFFICIAL_GLB_MEMBER, RawPart, RawScene, load_glb

ModelFormat = Literal["glb", "usd", "ifc"]

OFFICIAL_FORMAT_MEMBERS: dict[ModelFormat, tuple[str, str]] = {
    "glb": (OFFICIAL_GLB_MEMBER, "AI_Geometry_Input.glb"),
    "usd": ("AI-Geometry-Models/USD/AI_Geometry_Input.usd", "AI_Geometry_Input.usd"),
    "ifc": ("AI-Geometry-Models/IFC/AI_Geometry_Input.ifc", "AI_Geometry_Input.ifc"),
}

# IFC helper/void classes excluded by FAQ #4 (not physical rendered solids).
_IFC_EXCLUDED_CLASSES: tuple[str, ...] = (
    "IfcOpeningElement",
    "IfcSpace",
    "IfcVirtualElement",
    "IfcAnnotation",
    "IfcGrid",
)
_IFC_HELPER_REPRESENTATIONS = frozenset(
    {"annotation", "axis", "box", "clearance", "footprint", "reference"}
)


def extract_official_model(
    zip_path: Path | str,
    out_dir: Path | str,
    fmt: ModelFormat = "glb",
) -> Path:
    """Extract the official GLB, USD, or IFC file from the read-only zip archive."""
    if fmt not in OFFICIAL_FORMAT_MEMBERS:
        raise ValueError(f"Unsupported format {fmt!r}. Expected one of: glb, usd, ifc.")
    member, filename = OFFICIAL_FORMAT_MEMBERS[fmt]
    zip_p = Path(zip_path)
    out_p = Path(out_dir) / filename
    if not out_p.exists():
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_p, "r") as zf:
            out_p.write_bytes(zf.read(member))
    return out_p


def _finalize_anonymous_parts(
    raw_meshes: list[trimesh.Trimesh],
    *,
    source_format: str,
    source_up_axis: tuple[float, float, float] | None,
    seed: int = 42,
    weld_vertices: bool = True,
) -> RawScene:
    """Weld coincident vertices per solid, shuffle deterministically, and anonymize IDs."""
    if weld_vertices:
        for mesh in raw_meshes:
            mesh.merge_vertices()

    rng = random.Random(seed)
    indices = list(range(len(raw_meshes)))
    rng.shuffle(indices)

    parts: list[RawPart] = []
    for new_idx, orig_idx in enumerate(indices, start=1):
        mesh = raw_meshes[orig_idx]
        verts = np.array(mesh.vertices, dtype=np.float64, copy=True)
        faces = np.array(mesh.faces, dtype=np.int64, copy=True)
        verts.setflags(write=False)
        faces.setflags(write=False)
        parts.append(RawPart(part_id=f"p{new_idx:02d}", vertices=verts, faces=faces))

    return RawScene(parts=tuple(parts), source_format=source_format, source_up_axis=source_up_axis)


def load_usd(
    path: Path | str,
    *,
    seed: int = 42,
    weld_vertices: bool = True,
) -> RawScene:
    """Load a USD/USDA/USDC file into an anonymous world-space SI-meter RawScene.

    Strips all prim paths, names, materials, and metadata immediately. Preserves native
    stage upAxis (e.g. Z-up) without axis rotation.
    """
    usd_path = Path(path)
    if not usd_path.exists():
        raise FileNotFoundError(f"USD file not found: {usd_path}")

    try:
        from pxr import Usd, UsdGeom
    except ImportError as exc:
        raise ImportError(
            "USD loading requires `usd-core` (pxr). Install with `pip install usd-core==25.05`."
        ) from exc

    stage = Usd.Stage.Open(str(usd_path))
    if stage is None:
        raise RuntimeError(f"Failed to open USD stage: {usd_path}")

    meters_per_unit = float(UsdGeom.GetStageMetersPerUnit(stage) or 1.0)
    xform_cache = UsdGeom.XformCache()

    # Deterministic extraction order sorted by prim path before seeded shuffle (path discarded).
    mesh_prims = sorted(
        (p for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)),
        key=lambda p: str(p.GetPath()),
    )

    raw_meshes: list[trimesh.Trimesh] = []
    for prim in mesh_prims:
        imageable = UsdGeom.Imageable(prim)
        if imageable.ComputeVisibility() == UsdGeom.Tokens.invisible or (
            imageable.ComputePurpose() in (UsdGeom.Tokens.guide, UsdGeom.Tokens.proxy)
        ):
            continue
        gm = UsdGeom.Mesh(prim)
        pts_attr = gm.GetPointsAttr().Get()
        fvc_attr = gm.GetFaceVertexCountsAttr().Get()
        fvi_attr = gm.GetFaceVertexIndicesAttr().Get()
        if pts_attr is None or fvc_attr is None or fvi_attr is None:
            continue

        pts_local = np.asarray(pts_attr, dtype=np.float64)
        if pts_local.ndim != 2 or pts_local.shape[0] == 0:
            continue

        # USD Gf.Matrix4d uses row-vector convention: p_world = p_local @ M[:3,:3] + M[3,:3]
        mat = np.asarray(xform_cache.GetLocalToWorldTransform(prim), dtype=np.float64)
        lin = mat[:3, :3]
        trans = mat[3, :3]
        verts_world = (pts_local @ lin + trans[None, :]) * meters_per_unit

        # Fan-triangulate arbitrary polygonal faces
        fvc = np.asarray(fvc_attr, dtype=np.int64)
        fvi = np.asarray(fvi_attr, dtype=np.int64)
        tris: list[tuple[int, int, int]] = []
        cursor = 0
        for cnt in fvc:
            c = int(cnt)
            if c >= 3:
                v0 = int(fvi[cursor])
                for k in range(1, c - 1):
                    tris.append((v0, int(fvi[cursor + k]), int(fvi[cursor + k + 1])))
            cursor += c
        if not tris:
            continue

        faces_arr = np.asarray(tris, dtype=np.int64)

        # Normalize triangle winding for negative-determinant transforms or left-handed meshes
        orient = gm.GetOrientationAttr().Get()
        flip = (float(np.linalg.det(lin)) < 0.0) ^ (orient == UsdGeom.Tokens.leftHanded)
        if flip:
            faces_arr = faces_arr[:, [0, 2, 1]]

        mesh = trimesh.Trimesh(vertices=verts_world, faces=faces_arr, process=False)
        raw_meshes.append(mesh)

    source_up = None
    if stage.HasAuthoredMetadata("upAxis"):
        source_up = (
            (0.0, 0.0, 1.0) if UsdGeom.GetStageUpAxis(stage) == UsdGeom.Tokens.z else GLTF_UP_AXIS
        )
    return _finalize_anonymous_parts(
        raw_meshes,
        source_format="usd",
        source_up_axis=source_up,
        seed=seed,
        weld_vertices=weld_vertices,
    )


def load_ifc(
    path: Path | str,
    *,
    seed: int = 42,
    weld_vertices: bool = True,
) -> RawScene:
    """Load an IFC file into an anonymous world-space SI-meter RawScene.

    Excludes void/helper classes and non-physical shape representations per FAQ #4,
    strips all IFC class names, GUIDs, names, PropertySets, and spatial hierarchy immediately,
    and preserves native Z-up coordinates.
    """
    ifc_path = Path(path)
    if not ifc_path.exists():
        raise FileNotFoundError(f"IFC file not found: {ifc_path}")

    try:
        import ifcopenshell
        import ifcopenshell.geom
    except ImportError as exc:
        raise ImportError(
            "IFC loading requires `ifcopenshell`. Install with `pip install ifcopenshell`."
        ) from exc

    model = ifcopenshell.open(str(ifc_path))
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)

    # Deterministic order by STEP entity id before seeded shuffle (all IFC metadata discarded).
    products = sorted(
        (
            p
            for p in model.by_type("IfcProduct")
            if p.Representation is not None
            and not any(p.is_a(cls_name) for cls_name in _IFC_EXCLUDED_CLASSES)
        ),
        key=lambda p: int(p.id()),
    )

    raw_meshes: list[trimesh.Trimesh] = []
    for prod in products:
        representations = prod.Representation.Representations
        physical_reps = [
            rep
            for rep in representations
            if (rep.RepresentationIdentifier or "").casefold() not in _IFC_HELPER_REPRESENTATIONS
            and (rep.RepresentationType or "").casefold() != "boundingbox"
        ]
        if not physical_reps:
            continue
        # When auxiliary representations share a product with its body, explicitly select
        # the body from that product so IfcOpenShell still applies placement and voids.
        selected_rep = None
        if len(physical_reps) != len(representations):
            selected_rep = next(
                (
                    rep
                    for rep in physical_reps
                    if (rep.RepresentationIdentifier or "").casefold() == "body"
                ),
                physical_reps[0],
            )
        try:
            shape = ifcopenshell.geom.create_shape(settings, prod, selected_rep)
        except Exception:  # noqa: BLE001
            continue
        geom = shape.geometry
        verts = np.asarray(geom.verts, dtype=np.float64).reshape(-1, 3)
        faces = np.asarray(geom.faces, dtype=np.int64).reshape(-1, 3)
        if verts.shape[0] == 0 or faces.shape[0] == 0:
            continue
        mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        raw_meshes.append(mesh)

    return _finalize_anonymous_parts(
        raw_meshes,
        source_format="ifc",
        source_up_axis=(0.0, 0.0, 1.0),
        seed=seed,
        weld_vertices=weld_vertices,
    )


def load_scene(
    path: Path | str,
    *,
    seed: int = 42,
    weld_vertices: bool = True,
) -> RawScene:
    """Format-agnostic zero-metadata loader dispatching `.glb/.gltf`, `.usd/.usda/.usdc`, `.ifc`."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext in (".glb", ".gltf"):
        return load_glb(p, seed=seed, weld_vertices=weld_vertices)
    if ext in (".usd", ".usda", ".usdc"):
        return load_usd(p, seed=seed, weld_vertices=weld_vertices)
    if ext == ".ifc":
        return load_ifc(p, seed=seed, weld_vertices=weld_vertices)
    raise ValueError(
        f"Unsupported 3D model extension {ext!r} for {p}. "
        "Supported: .glb, .gltf, .usd, .usda, .usdc, .ifc"
    )
