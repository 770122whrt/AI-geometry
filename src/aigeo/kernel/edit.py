"""Deterministic watertight mesh editing operators (Task 07: box raise, horizontal cut & cap)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh
from numpy.typing import NDArray
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from aigeo.io import GLTF_UP_AXIS, RawPart
from aigeo.kernel.tol import LEN_TOL


def raise_box_top(
    part: RawPart,
    delta_h_m: float,
    up_axis: NDArray[np.float64],
) -> RawPart:
    """Raise the top face of a box/prism along up_axis by delta_h_m (m), keeping bottom fixed."""
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    verts = np.array(part.vertices, dtype=np.float64, copy=True)
    proj = verts @ up
    h_max = float(proj.max())
    top_mask = proj >= (h_max - LEN_TOL)
    if not np.any(top_mask):
        raise ValueError("No top vertices detected along up_axis.")

    verts[top_mask] = verts[top_mask] + delta_h_m * up[None, :]
    verts.setflags(write=False)
    return RawPart(part_id=part.part_id, vertices=verts, faces=part.faces)


def cut_and_cap_horizontal(
    part: RawPart,
    cut_height_from_bottom_m: float,
    up_axis: NDArray[np.float64],
) -> RawPart:
    """Slice off mesh below h_min + cut_height_from_bottom_m along up_axis and cap watertightly.

    Uses manifold3d.Manifold.trim_by_plane in centroid-shifted coordinates, then restores exact
    float64 coordinates for all preserved original vertices strictly above the cut plane.
    """
    up = np.asarray(up_axis, dtype=np.float64)
    up = up / np.linalg.norm(up)

    orig_verts = np.asarray(part.vertices, dtype=np.float64)
    proj = orig_verts @ up
    h_min = float(proj.min())
    h_max = float(proj.max())
    cut_h = h_min + cut_height_from_bottom_m
    if cut_h <= h_min + 1e-6 or cut_h >= h_max - 1e-6:
        raise ValueError(
            f"cut_height_from_bottom_m={cut_height_from_bottom_m} outside mesh span "
            f"(0, {h_max - h_min:.4f}) m."
        )

    shift = orig_verts.mean(axis=0)
    v32 = np.ascontiguousarray(orig_verts - shift[None, :], dtype=np.float32)
    f32 = np.ascontiguousarray(part.faces, dtype=np.uint32)
    mf = m3.Manifold(m3.Mesh(vert_properties=v32, tri_verts=f32))
    if mf.status() != m3.Error.NoError:
        raise ValueError(f"Input mesh is not a valid manifold: {mf.status()}")
    if mf.volume() < 0.0:
        mf = m3.Manifold(m3.Mesh(vert_properties=v32, tri_verts=f32[:, [0, 2, 1]]))

    # Plane dot(p_shifted, up) >= cut_h - dot(shift, up)
    offset = float(cut_h - float(shift @ up))
    trimmed = mf.trim_by_plane((float(up[0]), float(up[1]), float(up[2])), offset)
    if trimmed.status() != m3.Error.NoError:
        raise RuntimeError(f"manifold3d trim_by_plane failed: {trimmed.status()}")

    tm = trimmed.to_mesh()
    out_v = np.asarray(tm.vert_properties[:, :3], dtype=np.float64) + shift[None, :]
    out_f = np.asarray(tm.tri_verts, dtype=np.int64)

    # Restore exact original float64 coordinates for preserved vertices above the cut plane
    # so float32 round-trip introduces literally 0.0 m displacement on retained curved surface.
    orig_above = orig_verts[proj > cut_h + 1e-5]
    if len(orig_above) > 0:
        out_proj = out_v @ up
        cand_idx = np.nonzero(out_proj > cut_h + 1e-5)[0]
        if len(cand_idx) > 0:
            tree = cKDTree(orig_above)
            dists, nn = tree.query(out_v[cand_idx], k=1)
            snap = dists < 1e-4
            out_v[cand_idx[snap]] = orig_above[nn[snap]]

    out_v.setflags(write=False)
    out_f.setflags(write=False)
    return RawPart(part_id=part.part_id, vertices=out_v, faces=out_f)


def export_parts_glb(
    parts: Sequence[RawPart],
    out_path: Path | str,
    *,
    up_axis: NDArray[np.float64] | None = None,
) -> NDArray[np.float64]:
    """Write meshes in glTF's +Y-up frame and return the source-to-glTF rotation."""
    if not parts:
        raise ValueError("No parts selected for GLB export.")
    transform = np.eye(4)
    if up_axis is not None:
        up = np.asarray(up_axis, dtype=np.float64)
        norm = np.linalg.norm(up)
        if up.shape != (3,) or not np.isfinite(norm) or norm == 0:
            raise ValueError("GLB export needs a finite, nonzero three-vector for up_axis.")
        rotation, _ = Rotation.align_vectors(GLTF_UP_AXIS, up / norm)
        transform[:3, :3] = rotation.as_matrix()

    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if len(parts) == 1:
        parts[0].to_trimesh().apply_transform(transform).export(target, file_type="glb")
    else:
        scene = trimesh.Scene()
        for part in parts:
            mesh = part.to_trimesh().apply_transform(transform)
            scene.add_geometry(mesh, node_name=part.part_id, geom_name=part.part_id)
        scene.export(target, file_type="glb")
    return transform[:3, :3]


def export_part_glb(
    part: RawPart,
    out_path: Path | str,
    *,
    up_axis: NDArray[np.float64] | None = None,
) -> Path:
    """Write a mesh to GLB, treating its coordinates as +Y-up if up_axis is omitted."""
    target = Path(out_path)
    export_parts_glb([part], target, up_axis=up_axis)
    return target
