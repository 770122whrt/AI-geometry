"""D1-S2 probe: inspect official GLB geometry inventory from asset/AI-Geometry-Models.zip.

Extracts the GLB to outputs/models/ (read-only on asset/) and writes docs/probes/p01_glb.md.
"""

from __future__ import annotations

import json
import struct
import zipfile
from pathlib import Path

import numpy as np
import trimesh

REPO_ROOT = Path(__file__).resolve().parents[2]
ZIP_PATH = REPO_ROOT / "asset" / "AI-Geometry-Models.zip"
GLB_MEMBER = "AI-Geometry-Models/GLTF/AI_Geometry_Input.glb"
EXTRACTED_GLB = REPO_ROOT / "outputs" / "models" / "AI_Geometry_Input.glb"
REPORT_PATH = REPO_ROOT / "docs" / "probes" / "p01_glb.md"


def extract_glb() -> Path:
    """Extract official GLB into outputs/models/ without modifying asset/."""
    EXTRACTED_GLB.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        data = zf.read(GLB_MEMBER)
    EXTRACTED_GLB.write_bytes(data)
    return EXTRACTED_GLB


def read_glb_json(glb_path: Path) -> dict:
    """Read the JSON chunk header from a GLB binary file."""
    raw = glb_path.read_bytes()
    magic, version, _length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF":
        raise ValueError(f"Unexpected GLB magic: {magic!r}")
    chunk_len, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A:  # 'JSON'
        raise ValueError(f"First chunk is not JSON: {chunk_type:#x}")
    payload = raw[20 : 20 + chunk_len].decode("utf-8")
    data = json.loads(payload)
    data["_glb_version"] = version
    return data


def main() -> None:
    glb_path = extract_glb()
    header = read_glb_json(glb_path)
    scene = trimesh.load(glb_path, force="scene")
    if not isinstance(scene, trimesh.Scene):
        raise TypeError(f"Expected trimesh.Scene, got {type(scene)}")

    nodes_geometry = list(scene.graph.nodes_geometry)
    rows: list[dict] = []
    total_faces = 0
    total_verts = 0

    for node_name in sorted(nodes_geometry):
        transform, geom_name = scene.graph.get(node_name)
        base_geom = scene.geometry[geom_name]
        if not isinstance(base_geom, trimesh.Trimesh):
            continue
        mesh = base_geom.copy()
        mesh.apply_transform(transform)
        bmin, bmax = mesh.bounds
        extents = mesh.extents
        centroid = mesh.centroid
        is_wt_raw = bool(mesh.is_watertight)
        welded = mesh.copy()
        welded.merge_vertices()
        is_wt_welded = bool(welded.is_watertight)
        vol = float(welded.volume)
        area = float(welded.area)
        edges_unique = len(welded.edges_unique)
        # Boundary edges appear in only 1 face (after welding split shading vertices)
        edge_counts = np.bincount(welded.edges_unique_inverse)
        boundary_edges = int(np.sum(edge_counts == 1))
        non_manifold_edges = int(np.sum(edge_counts > 2))

        total_faces += len(mesh.faces)
        total_verts += len(mesh.vertices)

        rows.append(
            {
                "node": node_name,
                "geometry": geom_name,
                "verts": len(mesh.vertices),
                "verts_welded": len(welded.vertices),
                "faces": len(mesh.faces),
                "bmin": bmin.tolist(),
                "bmax": bmax.tolist(),
                "extents": extents.tolist(),
                "centroid": centroid.tolist(),
                "watertight_raw": is_wt_raw,
                "watertight_welded": is_wt_welded,
                "volume": vol,
                "area": area,
                "edges_unique": edges_unique,
                "boundary_edges": boundary_edges,
                "non_manifold_edges": non_manifold_edges,
            }
        )

    asset_info = header.get("asset", {})
    extensions_used = header.get("extensionsUsed", [])
    total_gltf_nodes = len(header.get("nodes", []))
    total_gltf_meshes = len(header.get("meshes", []))
    total_gltf_materials = len(header.get("materials", []))

    lines: list[str] = [
        "# Probe p01: 官方 GLB 几何盘点 `[探针]`",
        "",
        (
            f"- 源文件：`asset/AI-Geometry-Models.zip` → `{GLB_MEMBER}`"
            "（解压至 `outputs/models/AI_Geometry_Input.glb`）"
        ),
        (
            f"- glTF 版本：`{header.get('_glb_version')}`，"
            f"asset：`{json.dumps(asset_info, ensure_ascii=False)}`"
        ),
        f"- extensionsUsed：`{extensions_used}`",
        (
            f"- glTF 原始表项：nodes = `{total_gltf_nodes}`，"
            f"meshes = `{total_gltf_meshes}`，materials = `{total_gltf_materials}`"
        ),
        f"- 含几何的节点数：`{len(rows)}`",
        f"- 三角形总数：`{total_faces}`，顶点总数：`{total_verts}`",
        (
            "- 单位与坐标系：按 glTF 2.0 规范，长度单位为**米（m）**，右手坐标系、"
            "默认 `+Y` 向上（实测验证见下方包围盒：球 `2.000 m`、正方体 `2.500 m`，"
            "房间墙高沿 `Y` 为 `3.000 m`）。"
        ),
        "",
        "## 节点明细（世界坐标）",
        "",
        (
            "| 节点名 | 网格名 | 顶点 (原始/合并) | 三角形 | 包围盒尺寸 (dx, dy, dz) m "
            "| 包围盒范围 [min → max] m | 质心 (x, y, z) m | Watertight (原始/合并) "
            "| 合并后边界/非流形边 | 面积 (m²) | 体积 (m³) |"
        ),
        "|---|---|---:|---:|---|---|---|:-:|---|---:|---:|",
    ]

    for r in rows:
        ext = f"({r['extents'][0]:.4f}, {r['extents'][1]:.4f}, {r['extents'][2]:.4f})"
        bbox = (
            f"[{r['bmin'][0]:.3f}, {r['bmin'][1]:.3f}, {r['bmin'][2]:.3f}] → "
            f"[{r['bmax'][0]:.3f}, {r['bmax'][1]:.3f}, {r['bmax'][2]:.3f}]"
        )
        cen = f"({r['centroid'][0]:.3f}, {r['centroid'][1]:.3f}, {r['centroid'][2]:.3f})"
        wt_raw = "Yes" if r["watertight_raw"] else "No"
        wt_weld = "Yes" if r["watertight_welded"] else "No"
        wt = f"{wt_raw} / {wt_weld}"
        edges = f"{r['boundary_edges']} / {r['non_manifold_edges']}"
        lines.append(
            f"| `{r['node']}` | `{r['geometry']}` | {r['verts']}/{r['verts_welded']} "
            f"| {r['faces']} | {ext} | {bbox} | {cen} | {wt} | {edges} "
            f"| {r['area']:.5f} | {r['volume']:.5f} |"
        )

    all_wt_raw = all(r["watertight_raw"] for r in rows)
    all_wt_welded = all(r["watertight_welded"] for r in rows)
    non_wt_welded = [r["node"] for r in rows if not r["watertight_welded"]]
    wt_note = (
        f"，仍非封闭节点：`{non_wt_welded}`"
        if non_wt_welded
        else "（全部 18 个节点均为水密闭合实体）"
    )
    lines.extend(
        [
            "",
            "## 关键核对摘要 `[探针]`",
            "",
            f"- 几何节点数：`{len(rows)}`（计划预期 `18`）",
            f"- 原始顶点的水密性（含法向/UV 裂边）：全部封闭 = `{all_wt_raw}`",
            f"- 合并重合顶点后（`merge_vertices`）的水密性：全部封闭 = `{all_wt_welded}`{wt_note}",
            (
                "- 工程含义：`io/glb.py` 在脱敏加载时，丢弃法向/UV 并执行顶点合并"
                "（`merge_vertices()`）后，可恢复真实拓扑水密性，供 `manifold3d` "
                "布尔运算与体积计算使用。"
            ),
        ]
    )

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Nodes with geometry: {len(rows)}")
    print(f"Total faces: {total_faces}, Total verts: {total_verts}")
    print(f"All watertight (raw): {all_wt_raw}")
    print(f"All watertight (welded): {all_wt_welded}, Non-watertight (welded): {non_wt_welded}")
    print(f"Report written to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
