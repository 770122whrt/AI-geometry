"""GLB loader with strict metadata desensitization and world-space vertex baking."""

from __future__ import annotations

import json
import random
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from numpy.typing import NDArray

OFFICIAL_GLB_MEMBER = "AI-Geometry-Models/GLTF/AI_Geometry_Input.glb"
GLTF_UP_AXIS = (0.0, 1.0, 0.0)


@dataclass(frozen=True)
class RawPart:
    """Single anonymous triangle mesh in world coordinates (meters)."""

    part_id: str
    vertices: NDArray[np.float64]
    faces: NDArray[np.int64]

    def to_trimesh(self) -> trimesh.Trimesh:
        """Build a clean, metadata-free Trimesh copy from raw arrays."""
        return trimesh.Trimesh(
            vertices=self.vertices.copy(),
            faces=self.faces.copy(),
            process=False,
        )


@dataclass(frozen=True)
class RawScene:
    """Desensitized collection of anonymous world-space parts."""

    parts: tuple[RawPart, ...]
    source_format: str = "glb"
    # File-level frame hint for export, never object semantics or recognition evidence.
    source_up_axis: tuple[float, float, float] | None = None

    def get(self, part_id: str) -> RawPart:
        """Return part by anonymous id or raise KeyError."""
        for part in self.parts:
            if part.part_id == part_id:
                return part
        raise KeyError(f"Unknown part_id: {part_id}")

    @property
    def total_faces(self) -> int:
        """Total triangle count across all parts."""
        return sum(int(p.faces.shape[0]) for p in self.parts)

    def to_serializable(self) -> dict:
        """Serialize scene to pure JSON-compatible dict (no metadata)."""
        return {
            "source_format": self.source_format,
            "part_count": len(self.parts),
            "total_faces": self.total_faces,
            "parts": [
                {
                    "part_id": p.part_id,
                    "vertex_count": int(p.vertices.shape[0]),
                    "face_count": int(p.faces.shape[0]),
                    "signature": part_signature(p),
                    "vertices": np.round(p.vertices, 6).tolist(),
                    "faces": p.faces.tolist(),
                }
                for p in self.parts
            ],
        }

    def to_json(self) -> str:
        """Serialize scene to JSON string."""
        return json.dumps(self.to_serializable(), ensure_ascii=False)


def part_signature(part: RawPart) -> str:
    """Deterministic geometric signature (centroid + AABB extents + face count) in meters."""
    vmin = part.vertices.min(axis=0)
    vmax = part.vertices.max(axis=0)
    ext = vmax - vmin
    mesh = part.to_trimesh()
    cen = mesh.centroid
    n_faces = int(part.faces.shape[0])
    # Normalize -0.0 to 0.0 so rounding is deterministic
    vals = [0.0 if abs(float(v)) < 5e-5 else float(v) for v in (*cen, *ext)]
    return (
        f"c({vals[0]:.4f},{vals[1]:.4f},{vals[2]:.4f})_"
        f"e({vals[3]:.4f},{vals[4]:.4f},{vals[5]:.4f})_f{n_faces}"
    )


def extract_official_glb(
    zip_path: Path | str,
    out_dir: Path | str,
) -> Path:
    """Extract official GLB from read-only zip archive into out_dir."""
    zip_p = Path(zip_path)
    out_p = Path(out_dir) / "AI_Geometry_Input.glb"
    if not out_p.exists():
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_p, "r") as zf:
            out_p.write_bytes(zf.read(OFFICIAL_GLB_MEMBER))
    return out_p


def load_glb(path: Path | str, *, seed: int = 42, weld_vertices: bool = True) -> RawScene:
    """Load a GLB file, bake world transforms, drop all metadata, and assign random IDs.

    Units: meters (as stored in glTF 2.0). Coordinates: world frame, no axis assumptions.
    """
    glb_path = Path(path)
    if not glb_path.exists():
        raise FileNotFoundError(f"GLB file not found: {glb_path}")

    loaded = trimesh.load(glb_path, force="scene")
    if isinstance(loaded, trimesh.Trimesh):
        raw_meshes = [loaded]
    elif isinstance(loaded, trimesh.Scene):
        raw_meshes = []
        # Deterministic extraction order before seeded shuffle so seed fully controls IDs
        for node_name in sorted(loaded.graph.nodes_geometry):
            transform, geom_name = loaded.graph.get(node_name)
            geom = loaded.geometry[geom_name]
            if not isinstance(geom, trimesh.Trimesh):
                continue
            mesh = trimesh.Trimesh(
                vertices=np.asarray(geom.vertices, dtype=np.float64),
                faces=np.asarray(geom.faces, dtype=np.int64),
                process=False,
            )
            mesh.apply_transform(np.asarray(transform, dtype=np.float64))
            raw_meshes.append(mesh)
    else:
        raise TypeError(f"Unsupported trimesh load result: {type(loaded)}")

    if weld_vertices:
        for mesh in raw_meshes:
            # Weld coincident vertices split by glTF flat normals/UVs without dropping faces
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

    return RawScene(parts=tuple(parts), source_format="glb")
