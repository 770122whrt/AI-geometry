"""Independent GLB mesh validator (also runnable as a standalone subprocess for Task 07)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from numpy.typing import NDArray
from scipy.spatial import cKDTree


@dataclass(frozen=True)
class MeshValidationReport:
    """Topological and geometric validation metrics read directly from a reloaded GLB."""

    glb_path: str
    vertex_count: int
    face_count: int
    watertight: bool
    boundary_edges: int
    non_manifold_edges: int
    duplicate_faces: int
    volume_m3: float
    surface_area_m2: float
    h_min_m: float
    h_max_m: float
    height_span_m: float
    extents_obb_m: tuple[float, float, float]
    cap_area_m2: float | None
    max_upper_vertex_disp_m: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "glb_path": self.glb_path,
            "vertex_count": self.vertex_count,
            "face_count": self.face_count,
            "watertight": self.watertight,
            "boundary_edges": self.boundary_edges,
            "non_manifold_edges": self.non_manifold_edges,
            "duplicate_faces": self.duplicate_faces,
            "volume_m3": round(self.volume_m3, 6),
            "surface_area_m2": round(self.surface_area_m2, 6),
            "h_min_m": round(self.h_min_m, 6),
            "h_max_m": round(self.h_max_m, 6),
            "height_span_m": round(self.height_span_m, 6),
            "extents_obb_m": [round(x, 6) for x in self.extents_obb_m],
            "cap_area_m2": None if self.cap_area_m2 is None else round(self.cap_area_m2, 6),
            "max_upper_vertex_disp_m": (
                None
                if self.max_upper_vertex_disp_m is None
                else float(self.max_upper_vertex_disp_m)
            ),
        }


def validate_reloaded_glb(
    glb_path: Path | str,
    *,
    up_axis: NDArray[np.float64],
    cut_plane_h_m: float | None = None,
    orig_upper_vertices: NDArray[np.float64] | None = None,
) -> MeshValidationReport:
    """Reload a GLB from disk and verify watertightness, holes, duplicate faces, and geometry."""
    path = Path(glb_path)
    raw = trimesh.load(path, force="scene")
    node_meshes: list[trimesh.Trimesh] = []
    if isinstance(raw, trimesh.Trimesh):
        node_meshes.append(raw)
    elif isinstance(raw, trimesh.Scene):
        for node_name in sorted(raw.graph.nodes_geometry):
            transform, geom_name = raw.graph.get(node_name)
            geom = raw.geometry[geom_name]
            if not isinstance(geom, trimesh.Trimesh):
                continue
            m = trimesh.Trimesh(
                vertices=np.asarray(geom.vertices, dtype=np.float64),
                faces=np.asarray(geom.faces, dtype=np.int64),
                process=False,
            )
            m.apply_transform(np.asarray(transform, dtype=np.float64))
            node_meshes.append(m)
    else:
        raise TypeError(f"Expected Trimesh or Scene from {path}, got {type(raw)}")
    if not node_meshes:
        raise ValueError(f"No triangle mesh geometries found in {path}")

    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    # Validate each geometry node independently so touching separate solids (e.g. two walls
    # meeting at a corner) never have their shared vertices welded into false non-manifold edges.
    boundary_edges = 0
    non_manifold_edges = 0
    dup_faces = 0
    total_vol = 0.0
    total_area = 0.0
    all_watertight = True
    all_verts_list: list[NDArray[np.float64]] = []
    cap_area_accum = 0.0
    total_faces = 0

    for nm in node_meshes:
        nm.merge_vertices()
        ec = np.bincount(nm.edges_unique_inverse)
        boundary_edges += int(np.sum(ec == 1))
        non_manifold_edges += int(np.sum(ec > 2))
        sf = np.sort(nm.faces, axis=1)
        uf = np.unique(sf, axis=0)
        dup_faces += int(len(sf) - len(uf))
        all_watertight = all_watertight and bool(nm.is_watertight)
        total_vol += abs(float(nm.volume))
        total_area += float(nm.area)
        nv = np.asarray(nm.vertices, dtype=np.float64)
        nf = np.asarray(nm.faces, dtype=np.int64)
        all_verts_list.append(nv)
        total_faces += int(len(nf))
        if cut_plane_h_m is not None:
            nproj = nv @ up
            face_h = nproj[nf]
            on_cap = np.all(np.abs(face_h - cut_plane_h_m) <= 1e-4, axis=1)
            cap_area_accum += float(np.sum(nm.area_faces[on_cap]))

    verts = np.vstack(all_verts_list)
    proj = verts @ up
    h_min = float(proj.min())
    h_max = float(proj.max())

    # OBB extents (fast subsample for dense curved meshes)
    if len(verts) > 150:
        stride = max(1, len(verts) // 100)
        to_origin, _ = trimesh.bounds.oriented_bounds(verts[::stride])
        rot = np.asarray(to_origin[:3, :3], dtype=np.float64)
        rot = rot / np.linalg.norm(rot, axis=1, keepdims=True)
        ext = (verts @ rot.T).max(axis=0) - (verts @ rot.T).min(axis=0)
    else:
        _, ext = trimesh.bounds.oriented_bounds(verts)
        ext = np.asarray(ext, dtype=np.float64)
    ext_sorted = tuple(float(x) for x in np.sort(ext)[::-1])

    cap_area: float | None = cap_area_accum if cut_plane_h_m is not None else None

    max_disp: float | None = None
    if orig_upper_vertices is not None and len(orig_upper_vertices) > 0:
        tree = cKDTree(verts)
        dists, _ = tree.query(orig_upper_vertices, k=1)
        max_disp = float(np.max(dists))

    return MeshValidationReport(
        glb_path=str(path),
        vertex_count=int(len(verts)),
        face_count=total_faces,
        watertight=all_watertight,
        boundary_edges=boundary_edges,
        non_manifold_edges=non_manifold_edges,
        duplicate_faces=dup_faces,
        volume_m3=total_vol,
        surface_area_m2=total_area,
        h_min_m=h_min,
        h_max_m=h_max,
        height_span_m=h_max - h_min,
        extents_obb_m=(ext_sorted[0], ext_sorted[1], ext_sorted[2]),
        cap_area_m2=cap_area,
        max_upper_vertex_disp_m=max_disp,
    )


def validate_glb_in_subprocess(
    glb_path: Path | str,
    *,
    up_axis: NDArray[np.float64],
    cut_plane_h_m: float | None = None,
    orig_upper_npy: Path | str | None = None,
) -> dict[str, Any]:
    """Run independent-process GLB reload validation via `python -m aigeo.kernel.validate`."""
    cmd = [
        sys.executable,
        "-m",
        "aigeo.kernel.validate",
        str(glb_path),
        f"--up={float(up_axis[0])},{float(up_axis[1])},{float(up_axis[2])}",
    ]
    if cut_plane_h_m is not None:
        cmd.append(f"--cut-plane-h={float(cut_plane_h_m)}")
    if orig_upper_npy is not None:
        cmd.append(f"--orig-upper-npy={orig_upper_npy}")

    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return json.loads(proc.stdout)


def validate_glb_batch_in_subprocess(
    items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate multiple GLBs in a single fresh Python subprocess (fast independent reload)."""
    payload = json.dumps(items, ensure_ascii=False)
    cmd = [
        sys.executable,
        "-m",
        "aigeo.kernel.validate",
        "--batch-json",
        payload,
    ]
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return list(json.loads(proc.stdout))


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Independent GLB mesh validator")
    parser.add_argument("glb_path", nargs="?")
    parser.add_argument("--up", help="up vector as x,y,z")
    parser.add_argument("--cut-plane-h", type=float, default=None)
    parser.add_argument("--orig-upper-npy", default=None)
    parser.add_argument("--batch-json", default=None, help="JSON list of validation specs")
    args = parser.parse_args()

    if args.batch_json:
        specs = json.loads(args.batch_json)
        results: list[dict[str, Any]] = []
        for spec in specs:
            up = np.array(spec["up_axis"], dtype=np.float64)
            orig_upper = (
                np.load(spec["orig_upper_npy"]) if spec.get("orig_upper_npy") else None
            )
            rep = validate_reloaded_glb(
                spec["glb_path"],
                up_axis=up,
                cut_plane_h_m=spec.get("cut_plane_h_m"),
                orig_upper_vertices=orig_upper,
            )
            results.append(rep.to_dict())
        print(json.dumps(results, ensure_ascii=False))
        return 0

    if not args.glb_path or not args.up:
        parser.error("Either --batch-json or both glb_path and --up are required.")

    up = np.array([float(x) for x in args.up.split(",")], dtype=np.float64)
    orig_upper = np.load(args.orig_upper_npy) if args.orig_upper_npy else None
    rep = validate_reloaded_glb(
        args.glb_path,
        up_axis=up,
        cut_plane_h_m=args.cut_plane_h,
        orig_upper_vertices=orig_upper,
    )
    print(json.dumps(rep.to_dict(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
