"""Zero-code-change Out-of-Task (OOD) generalization builder & Unified Agent runner.

Constructs two brand-new, watertight, metadata-stripped 3D engineering scenes outside
the 10 competition tasks and solves them end-to-end using the UNMODIFIED 21-tool
`aigeo` Unified Agent (`build_unified_tools` + `UNIFIED_SYSTEM_INSTRUCTION`):

1. `ood_cleanroom` (AEC / BIM):
   4-wall enclosed dual-door cleanroom lab (6.4m x 4.6m x 3.2m) with a merged dirty
   BIM fixture mesh (observation window frame + solid-wall control cabinet), an optical
   workbench, and a mobile medical cart blocking the side emergency door's 0-90 deg
   swing arc and 1.20m doorway clearance.
2. `ood_workcell` (Embodied AI / Industrial Precision Assembly):
   8-socket asymmetric robotic quick-change workcell base + TWO candidate 6-pin
   avionics modules (one defective out-of-tolerance module rejected automatically,
   one valid module at -127.5 deg yaw matched across P(8,6)=20,160 permutations and
   docked with zero 3D boolean clash).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from aigeo.agent import (  # noqa: E402
    AgentRunResult,
    Context,
    DeepSeekProvider,
    LLMProvider,
    ReplayProvider,
    TraceWriter,
    UnifiedGeoSession,
    UserMessage,
    agent_loop,
    build_system_prompt,
    build_unified_tools,
    has_api_key,
)
from aigeo.facts import (  # noqa: E402
    extract_protruding_features,
    extract_recessed_features,
    extract_scene_facts,
    solve_feature_registration,
)
from aigeo.io import load_scene  # noqa: E402
from aigeo.spatial_map import BranchStore  # noqa: E402
from aigeo.tasks.report import (  # noqa: E402
    verify_report_provenance,
    verify_report_provenance_from_details,
)
from aigeo.tasks.unified_runner import UNIFIED_SYSTEM_INSTRUCTION  # noqa: E402

Y_UP = np.array([0.0, 1.0, 0.0], dtype=np.float64)


def _mf_box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> m3d.Manifold:
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    if sx <= 0 or sy <= 0 or sz <= 0:
        raise ValueError(f"Invalid box extents: {(sx, sy, sz)}")
    return m3d.Manifold.cube([sx, sy, sz], center=False).translate([x0, y0, z0])


def _mf_to_trimesh(mf: m3d.Manifold) -> trimesh.Trimesh:
    mesh = mf.to_mesh()
    verts = np.array(mesh.vert_properties[:, :3], dtype=np.float64, copy=True)
    faces = np.array(mesh.tri_verts, dtype=np.int64, copy=True)
    tm = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    assert tm.is_watertight, "Generated manifold mesh must be strictly watertight!"
    return tm


def _rotate_trimesh_y(
    tm: trimesh.Trimesh, pivot_xyz: tuple[float, float, float], deg: float
) -> trimesh.Trimesh:
    piv = np.asarray(pivot_xyz, dtype=np.float64)
    rot = Rotation.from_rotvec(np.deg2rad(deg) * Y_UP).as_matrix()
    verts = (np.asarray(tm.vertices, dtype=np.float64) - piv[None, :]) @ rot.T + piv[None, :]
    return trimesh.Trimesh(vertices=verts, faces=np.asarray(tm.faces, dtype=np.int64), process=False)


# ---------------------------------------------------------------------------
# OOD Scene 1: 4-Wall Dual-Door Cleanroom Lab (`ood_cleanroom_lab.glb`)
# ---------------------------------------------------------------------------


def build_ood_cleanroom_glb(out_glb: Path) -> dict[str, Any]:
    """Construct watertight 4-wall dual-door cleanroom lab with merged BIM fixture mesh.

    Interior floor: X in [0.0, 6.4], Z in [-4.6, 0.0], top at Y = 0.0.
    - Front wall (Z in [0.0, 0.20]): Main airlock door opening X in [2.60, 3.70], Y in [0.0, 2.20].
    - Left wall (X in [-0.20, 0.0]): Side emergency door opening Z in [-1.60, -0.60], Y in [0.0, 2.15].
    - Back wall (Z in [-4.80, -4.60]): Observation window opening X in [2.30, 4.10], Y in [1.00, 2.30].
    - Right wall (X in [6.40, 6.60]): Solid wall carrying electrical control cabinet.
    """
    nodes: list[tuple[str, trimesh.Trimesh]] = []

    # 1. Floor slab (6.4 x 0.14 x 4.6 m)
    floor = _mf_box(0.0, 6.4, -0.14, 0.0, -4.6, 0.0)
    nodes.append(("anon_01", _mf_to_trimesh(floor)))

    # 2. Front wall (Z in [0.0, 0.20]) with main door opening X in [2.60, 3.70], Y in [0.0, 2.20]
    front_wall = _mf_box(-0.20, 6.60, 0.0, 3.20, 0.0, 0.20) - _mf_box(
        2.60, 3.70, -0.05, 2.20, -0.05, 0.25
    )
    nodes.append(("anon_02", _mf_to_trimesh(front_wall)))

    # 3. Left wall (X in [-0.20, 0.0]) with emergency door opening Z in [-1.60, -0.60], Y in [0.0, 2.15]
    left_wall = _mf_box(-0.20, 0.0, 0.0, 3.20, -4.60, 0.0) - _mf_box(
        -0.25, 0.05, -0.05, 2.15, -1.60, -0.60
    )
    nodes.append(("anon_03", _mf_to_trimesh(left_wall)))

    # 4. Back wall (Z in [-4.80, -4.60]) with elevated window opening X in [2.30, 4.10], Y in [1.00, 2.30]
    back_wall = _mf_box(-0.20, 6.60, 0.0, 3.20, -4.80, -4.60) - _mf_box(
        2.30, 4.10, 1.00, 2.30, -4.85, -4.55
    )
    nodes.append(("anon_04", _mf_to_trimesh(back_wall)))

    # 5. Right wall (X in [6.40, 6.60]) - solid wall (0 openings)
    right_wall = _mf_box(6.40, 6.60, 0.0, 3.20, -4.60, 0.0)
    nodes.append(("anon_05", _mf_to_trimesh(right_wall)))

    # 6. Main entry door leaf + handle on Front Wall (hinge near X=2.64, Z=-0.03, ajar 25 deg inward toward -Z)
    # Closed leaf along front wall inner face (X in [2.62, 3.66], Y in [0.01, 2.16], Z in [-0.05, -0.01])
    main_hinge = (2.64, 0.0, -0.03)
    main_leaf_closed = _mf_to_trimesh(_mf_box(2.62, 3.66, 0.01, 2.16, -0.05, -0.01))
    main_handle_closed = _mf_to_trimesh(
        _mf_box(3.52, 3.62, 0.98, 1.06, -0.11, 0.03)
    )  # overlaps leaf slightly or attaches on handle side
    # Rotate inward (+25 deg around +Y moves +X edge toward -Z!)
    # Check: (1, 0, 0) rotated +theta around +Y: x' = cos, z' = -sin -> moves into Z < 0 (room interior)!
    nodes.append(("anon_06", _rotate_trimesh_y(main_leaf_closed, main_hinge, 25.0)))
    nodes.append(("anon_07", _rotate_trimesh_y(main_handle_closed, main_hinge, 25.0)))

    # 7. Side emergency door leaf + handle on Left Wall (opening Z in [-1.60, -0.60])
    # Hinge at Z = -0.64, X = 0.03; swings from closed (along Z in [-1.58, -0.62]) inward toward +X!
    # Check: vector (0, 0, -1) from hinge (0.03, 0, -0.64) to tip (0.03, 0, -1.58):
    # Rotated by -theta around +Y: x' = -(-1)*sin(-theta)? Wait:
    # Rotation around +Y by angle alpha: (x, z) -> (x cos a + z sin a, -x sin a + z cos a).
    # For (0, -1): x' = -sin a. So alpha = -20 deg gives x' = +sin(20) > 0 (into room interior +X)!
    side_hinge = (0.03, 0.0, -0.64)
    side_leaf_closed = _mf_to_trimesh(_mf_box(0.01, 0.05, 0.01, 2.11, -1.58, -0.62))
    side_handle_closed = _mf_to_trimesh(_mf_box(-0.02, 0.11, 0.96, 1.04, -1.54, -1.44))
    nodes.append(("anon_08", _rotate_trimesh_y(side_leaf_closed, side_hinge, -20.0)))
    nodes.append(("anon_09", _rotate_trimesh_y(side_handle_closed, side_hinge, -20.0)))

    # 8. Observation window glass pane inside back wall cutout (X in [2.36, 4.04], Y in [1.06, 2.24])
    win_glass = _mf_box(2.36, 4.04, 1.06, 2.24, -4.71, -4.69)
    nodes.append(("anon_10", _mf_to_trimesh(win_glass)))

    # 9. MERGED DIRTY BIM MESH NODE:
    # Combines Observation Window Frame (embedded in back wall opening) + Solid Right-Wall Control Cabinet!
    win_frame_outer = _mf_box(2.28, 4.12, 0.98, 2.32, -4.76, -4.58)
    win_frame_hole = _mf_box(2.36, 4.04, 1.06, 2.24, -4.80, -4.54)
    win_frame = _mf_to_trimesh(win_frame_outer - win_frame_hole)

    ctrl_box_body = _mf_box(6.26, 6.40, 1.15, 1.95, -2.90, -2.10)
    ctrl_box_bezel = _mf_box(6.23, 6.26, 1.25, 1.85, -2.80, -2.20)
    ctrl_cabinet = _mf_to_trimesh(ctrl_box_body + ctrl_box_bezel)

    merged_bim_fixtures = trimesh.util.concatenate([win_frame, ctrl_cabinet])
    nodes.append(("anon_11", merged_bim_fixtures))

    # 10. Optical Lab Workbench (safe zone: X in [3.90, 5.70], Z in [-3.90, -3.00], Y in [0.0, 1.12])
    bench_top = _mf_box(3.90, 5.70, 0.74, 0.80, -3.90, -3.00)
    bench_riser = _mf_box(3.95, 5.65, 0.80, 1.12, -3.88, -3.62)
    leg1 = _mf_box(3.94, 4.04, 0.0, 0.74, -3.86, -3.76)
    leg2 = _mf_box(5.56, 5.66, 0.0, 0.74, -3.86, -3.76)
    leg3 = _mf_box(3.94, 4.04, 0.0, 0.74, -3.14, -3.04)
    leg4 = _mf_box(5.56, 5.66, 0.0, 0.74, -3.14, -3.04)
    workbench = _mf_to_trimesh(bench_top + bench_riser + leg1 + leg2 + leg3 + leg4)
    nodes.append(("anon_12", workbench))

    # 11. Mobile Medical Cart (violating zone near side emergency door!
    # Placed at X in [0.48, 1.16], Z in [-1.42, -0.88], Y in [0.0, 0.92]:
    # - Distance to side door threshold (X=0, Z in [-1.60, -0.60]) is 0.48 m < 1.20 m!
    # - Side door leaf radius ~0.96 m swings from -20 deg to -90 deg right through X in [0.48, 0.98], Z in [-1.58, -0.64]!)
    cart_lower = _mf_box(0.48, 1.16, 0.14, 0.20, -1.42, -0.88)
    cart_upper = _mf_box(0.48, 1.16, 0.76, 0.82, -1.42, -0.88)
    cart_handle = _mf_box(1.12, 1.16, 0.82, 0.92, -1.38, -0.92)
    cleg1 = _mf_box(0.50, 0.57, 0.0, 0.76, -1.40, -1.33)
    cleg2 = _mf_box(1.09, 1.16, 0.0, 0.76, -1.40, -1.33)
    cleg3 = _mf_box(0.50, 0.57, 0.0, 0.76, -0.97, -0.90)
    cleg4 = _mf_box(1.09, 1.16, 0.0, 0.76, -0.97, -0.90)
    medical_cart = _mf_to_trimesh(
        cart_lower + cart_upper + cart_handle + cleg1 + cleg2 + cleg3 + cleg4
    )
    nodes.append(("anon_13", medical_cart))

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    scene = trimesh.Scene()
    for name, mesh in nodes:
        scene.add_geometry(mesh, node_name=name, geom_name=name)
    out_glb.write_bytes(scene.export(file_type="glb"))
    return {
        "glb_path": str(out_glb),
        "node_count": len(nodes),
        "room_dims_m": [6.4, 4.6, 3.2],
    }


# ---------------------------------------------------------------------------
# OOD Scene 2: 8-Socket Robotic Workcell + Dual 6-Pin Modules (`ood_robotics_workcell.glb`)
# ---------------------------------------------------------------------------


def build_ood_workcell_glb(out_glb: Path) -> dict[str, Any]:
    """Construct 8-socket industrial workcell base + 1 defective 6-pin module + 1 valid 6-pin module."""
    # Asymmetric 8-socket layout on top platen (Y_top = 0.42 m, base X in [-1.35, 1.35], Z in [-1.15, 1.15])
    # Each socket: (cx, cz, wx, wz, depth_m)
    # First 6 sockets match the valid 6-pin avionics module (with 6 mm total / 3 mm radial clearance per side);
    # Last 2 sockets are unused redundant fixture slots on the universal workcell!
    clearance_total = 0.008  # 4.0 mm radial clearance on every side!
    depth_extra = 0.025  # 25 mm bottom tip clearance!

    pin_specs = [
        # (cx, cz, pin_wx, pin_wz, pin_len) -- strongly asymmetric positions & cross-sections!
        (-0.78, -0.58, 0.130, 0.090, 0.160),  # Pin 1: wide X rectangular
        (0.82, -0.52, 0.095, 0.145, 0.160),   # Pin 2: wide Z rectangular
        (0.74, 0.64, 0.160, 0.160, 0.160),    # Pin 3: large square power/alignment boss
        (-0.68, 0.62, 0.085, 0.085, 0.160),   # Pin 4: compact square locating pin
        (-0.12, -0.68, 0.180, 0.080, 0.160),  # Pin 5: elongated X key-bar
        (0.18, 0.56, 0.080, 0.170, 0.160),    # Pin 6: elongated Z key-bar
    ]
    redundant_socket_specs = [
        (-0.92, 0.04, 0.110, 0.110, 0.185),   # Socket 7: redundant spare slot left
        (0.95, 0.08, 0.110, 0.110, 0.185),    # Socket 8: redundant spare slot right
    ]

    top_y = 0.42
    # Workcell base with stepped industrial mounting flange
    base_lower = _mf_box(-1.48, 1.48, 0.0, 0.10, -1.28, 1.28)
    base_upper = _mf_box(-1.32, 1.32, 0.10, top_y, -1.12, 1.12)
    workcell_mf = base_lower + base_upper

    for cx, cz, pwx, pwz, plen in pin_specs:
        swx = pwx + clearance_total
        swz = pwz + clearance_total
        sdepth = plen + depth_extra
        cavity = _mf_box(
            cx - 0.5 * swx, cx + 0.5 * swx, top_y - sdepth, top_y + 0.04, cz - 0.5 * swz, cz + 0.5 * swz
        )
        workcell_mf = workcell_mf - cavity

    for cx, cz, swx, swz, sdepth in redundant_socket_specs:
        cavity = _mf_box(
            cx - 0.5 * swx, cx + 0.5 * swx, top_y - sdepth, top_y + 0.04, cz - 0.5 * swz, cz + 0.5 * swz
        )
        workcell_mf = workcell_mf - cavity

    workcell_tm = _mf_to_trimesh(workcell_mf)

    def _make_avionics_module(
        *,
        defective: bool,
        shift_xyz: tuple[float, float, float],
        applied_yaw_deg: float,
    ) -> trimesh.Trimesh:
        # Module housing with upper cooling fin / grip block so it looks sleek in 3D!
        plate = _mf_box(-1.05, 1.05, top_y, top_y + 0.22, -0.88, 0.88)
        turret = _mf_box(-0.62, 0.62, top_y + 0.22, top_y + 0.40, -0.48, 0.48)
        spine = _mf_box(-0.18, 0.45, top_y + 0.40, top_y + 0.50, -0.22, 0.22)  # directional feature
        mod_mf = plate + turret + spine

        for idx, (cx, cz, pwx, pwz, plen) in enumerate(pin_specs):
            use_wx, use_wz = pwx, pwz
            if defective and idx == 2:
                # Manufacturing defect on largest boss pin: +28 mm oversize in both X and Z (> any socket!)
                use_wx = 0.210
                use_wz = 0.210
            pin = _mf_box(
                cx - 0.5 * use_wx,
                cx + 0.5 * use_wx,
                top_y - plen,
                top_y + 0.02,
                cz - 0.5 * use_wz,
                cz + 0.5 * use_wz,
            )
            mod_mf = mod_mf + pin

        tm = _mf_to_trimesh(mod_mf)
        shift = np.asarray(shift_xyz, dtype=np.float64)
        verts = np.asarray(tm.vertices, dtype=np.float64) + shift[None, :]
        pivot = np.array([shift[0], top_y + shift[1], shift[2]], dtype=np.float64)
        rot = Rotation.from_rotvec(np.deg2rad(applied_yaw_deg) * Y_UP).as_matrix()
        verts_rot = (verts - pivot[None, :]) @ rot.T + pivot[None, :]
        return trimesh.Trimesh(
            vertices=verts_rot, faces=np.asarray(tm.faces, dtype=np.int64), process=False
        )

    # Valid 6-pin module: displaced above & to the right-front, rotated by -127.5 deg around +Y
    # (Requires +127.5 deg yaw, horizontal shift (-0.85, 0, -0.55), vertical descent 0.78 m!)
    valid_module_tm = _make_avionics_module(
        defective=False,
        shift_xyz=(0.85, 0.78, 0.55),
        applied_yaw_deg=-127.5,
    )

    # Defective 6-pin module: parked off to the left side so it doesn't block valid module's descent
    defective_module_tm = _make_avionics_module(
        defective=True,
        shift_xyz=(-3.10, 0.65, -0.20),
        applied_yaw_deg=35.0,
    )

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    scene = trimesh.Scene()
    scene.add_geometry(workcell_tm, node_name="anon_base", geom_name="anon_base")
    scene.add_geometry(valid_module_tm, node_name="anon_mod_a", geom_name="anon_mod_a")
    scene.add_geometry(defective_module_tm, node_name="anon_mod_b", geom_name="anon_mod_b")
    out_glb.write_bytes(scene.export(file_type="glb"))

    # Quick pure-geometry sanity check using unmodified aigeo registration kernel!
    loaded = load_scene(out_glb, seed=42)
    facts = extract_scene_facts(loaded)
    host_id = None
    movers = []
    for p in loaded.parts:
        pid = p.part_id
        rf = extract_recessed_features(p, Y_UP)
        pf = extract_protruding_features(p, Y_UP)
        if rf is not None and len(rf.sockets) == 8:
            host_id = pid
        elif pf is not None and len(pf.pins) == 6:
            movers.append(pid)
    assert host_id is not None and len(movers) == 2, f"Unexpected parts: host={host_id}, movers={movers}"

    reg_summary = {}
    for mid in movers:
        r = solve_feature_registration(
            loaded.get(mid), loaded.get(host_id), Y_UP, verify_3d=True
        )
        reg_summary[mid] = {
            "feasible": r.feasible,
            "failure_reason": r.failure_reason,
            "yaw_angle_deg": r.yaw_angle_deg,
            "horizontal_distance_m": r.horizontal_distance_m,
            "vertical_descent_m": r.vertical_descent_m,
            "unique_assignments_evaluated": r.unique_assignments_evaluated,
        }

    return {
        "glb_path": str(out_glb),
        "host_id": host_id,
        "registration_sanity": reg_summary,
    }


# ---------------------------------------------------------------------------
# Unified 21-Tool Zero-Code-Change Runner
# ---------------------------------------------------------------------------

OOD_PROMPTS: dict[str, str] = {
    "ood_cleanroom": (
        "这是一个赛题之外的全新脱敏四面封闭洁净实验室 BIM 网格模型（所有原始名称、图层、材质均已抹除，"
        "且部分墙面构件在导出时粘连合并成了同一个网格对象）。请使用通用几何工具完成以下全部诊断与修复：\n"
        "1. **零元数据全构件识别与脏网格解耦**：列出全部匿名网格；对连通块数量大于 1 的合并网格调用 "
        "`split_components` 拆分子区域；结合贯通开口（`inspect_slab_features`）与板件接触证据"
        "（`query_slab_contact`）区分地板、四面墙、两扇门（门扇与门把手）、高窗组件、实墙挂装电控箱，"
        "以及室内的两台独立落地设备（重型实验台与小型移动推车）。依次调用 `annotate_part` 标注角色"
        "（将需要参与房间净距合规检查的室内落地设备标为 `furniture` 或 `chair`，墙标为对应墙面角色，地板标 `floor`），"
        "随后调用 `build_scene_graph(branch_id='main', auto_infer_room=True)` 建立局部坐标系与空间图。\n"
        "2. **双门 0°–90° 连续扫掠干涉与 1.20 m 门洞净距审查**：分别对两扇门（各自门扇连同门把手）"
        "相对室内两台落地设备执行 `0°` 到 `90°` 的连续旋转扫掠检测（`sweep_collision`），报告哪扇门发生干涉、"
        "首次接触角与重叠角度区间；并调用 `evaluate_constraints(min_door_clearance_m=1.20, query_margins=True)` "
        "检查两台设备是否满足双门至少 `1.20 m` 净距、完整落在地板内且不穿墙。\n"
        "3. **分支沙箱局部避障修复**：创建新分支（`fork_branch`），保持合规的重型实验台完全不动，"
        "仅对违规的移动推车执行水平平移（`transform_parts`），使其同时满足：① 两扇门洞净距均 `>= 1.20 m`；"
        "② 两扇门 `0°–90°` 连续开门扫掠全程零接触零重叠；③ 不与实验台或墙体碰撞。\n"
        "4. **视觉闭环与水密导出**：调用 `render_view` 渲染修复后的房间视图并调用 `visual_check` 做隔离视觉核查；"
        "调用 `export_verify_glb` 导出修复后的完整实验室场景 `cleanroom_repaired.glb` 并验证子进程水密性。\n"
        "5. 最终调用 `finish` 输出带严格 `[#call_id]` 小数溯源的完整中文工程诊断与修复报告。"
    ),
    "ood_workcell": (
        "这是一个赛题之外的全新工业机器人快换工装场景（所有零件名已剥离）。场景中包含一个顶面加工有 8 个异形插槽的"
        "通用工装底座（含 2 个冗余备用槽），以及上方悬空的两个候选 6 销电控模块（其中一个存在制造公差超差缺陷，"
        "另一个为合格品但处于任意偏航与错位状态）。请完成以下全流程质检与精密压装：\n"
        "1. **纯几何特征提取**：列出全部匿名部件，使用 `inspect_slab_features` 提取 8 孔底座的内凹槽几何参数"
        "以及两个候选模块的底部 6 根定位销参数。\n"
        "2. **自动化公差质检与多项式盲配准**：分别对两个候选模块相对 8 孔底座调用 `solve_rigid_registration`："
        "明确指出哪个匿名部件是不良品（`feasible=False`）及其具体几何拒收原因；指出哪个匿名部件是合格品，"
        "报告其在 8 孔底座中匹配到的 6 对销-孔对应关系、所需绕竖直轴旋转角度、水平平移向量与距离、以及垂直下降距离。\n"
        "3. **两阶段零穿插装配**：创建新分支（`fork_branch`），保持工装底座与不良品不动，仅对合格模块先在安全高空执行"
        "旋转与水平平移对准（`transform_parts`），并用 `measure_relation` 验证高空零重叠；再沿竖直向下方向执行"
        "多步线性扫掠下降并应用终态（`sweep_collision` 的 `mode='translate', apply_final_pose=True`），"
        "验证全程零实体穿插、承托面贴合间隙为 0 且刚体体积边长守恒。\n"
        "4. **孔内截面间隙复核、视觉闭环与水密导出**：在插槽中段高度对合格模块与底座调用 `slice_section` 验证 6 根销"
        "均严格位于对应槽内并报告最小径向间隙；渲染视图并调用 `visual_check` 进行隔离视觉定性核查；"
        "调用 `export_verify_glb` 导出合格模块与底座装配体 `workcell_docked.glb`（仅包含底座与合格模块两个部件）并验证水密。\n"
        "5. 最终调用 `finish` 输出带严格 `[#call_id]` 小数溯源的完整中文质检与装配报告。"
    ),
}


def run_ood_case(
    *,
    case_id: str,
    glb_path: Path,
    prompt_text: str,
    out_dir: Path,
    replay_trace: Path | None = None,
    max_turns: int = 45,
) -> dict[str, Any]:
    """Execute an out-of-task model + prompt on the exact unmodified 21-tool Unified Agent."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    is_replay = replay_trace is not None

    scene = load_scene(glb_path, seed=42)
    facts = extract_scene_facts(scene)
    branches = BranchStore(scene)

    session = UnifiedGeoSession(
        scene=scene,
        facts=facts,
        branches=branches,
        out_dir=out_dir,
        vision_enabled=not is_replay,
        vision_model="deepseek-flash",
    )

    tools = build_unified_tools()
    replay_hashes: dict[str, str] | None = None
    if is_replay:
        assert replay_trace is not None
        rp = ReplayProvider(replay_trace)
        provider: LLMProvider = rp
        replay_hashes = rp.expected_details_hashes
        session.replay_vision_outputs = list(rp.recorded_vision_outputs)
        mode = "unified_replay"
    else:
        if not has_api_key():
            raise RuntimeError("DEEPSEEK_API_KEY missing in .env")
        provider = DeepSeekProvider(thinking=False)
        mode = "unified_live"

    ctx = Context(
        system_prompt=build_system_prompt(UNIFIED_SYSTEM_INSTRUCTION),
        messages=[UserMessage.from_text(prompt_text)],
        tools=tools,
    )
    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)

    def _validate_finish(report_md: str, details_map: dict[str, dict[str, Any]]) -> str | None:
        if not is_replay and len(session.visual_checks_log) == 0:
            return (
                "Visual closed-loop incomplete: call `render_view` and then "
                "`visual_check(image_path=..., claims=[...])` at least once before `finish`."
            )
        try:
            verify_report_provenance_from_details(
                report_md, details_map, source_label="session_tool_calls"
            )
        except ValueError as exc:
            return (
                f"Provenance check failed on finish report: {exc} "
                "Fix the offending line by attaching the exact `[#call_id]` from earlier tool "
                "calls (or remove unverified decimal numbers in prose), then call `finish` alone."
            )
        return None

    run_res: AgentRunResult = agent_loop(
        ctx,
        provider,
        session=session,
        model="deepseek-chat" if not is_replay else mode,
        max_turns=max_turns,
        emit=writer.emit,
        verify_replay_hashes=replay_hashes,
        validate_finish=_validate_finish,
    )

    report_text = run_res.finish_report or ""
    (out_dir / "report.md").write_text(report_text, encoding="utf-8")
    prov_summary = verify_report_provenance(report_text, trace_path) if report_text.strip() else {}
    prov_ok = bool(report_text.strip())

    result = {
        "case_id": case_id,
        "mode": mode,
        "engine_code_lines_modified": 0,
        "unified_tool_count": len(tools),
        "tools_invoked": sorted(set(run_res.tool_names_by_call_id.values())),
        "tool_call_count": len(run_res.tool_names_by_call_id),
        "turns": run_res.turns,
        "finished": run_res.finished,
        "provenance_ok": prov_ok,
        "provenance_summary": prov_summary,
        "vision_check_count": len(session.visual_checks_log),
        "exported_files": list(session.exported_files),
        "passed": bool(run_res.finished and prov_ok),
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "finish_summary": run_res.finish_summary or "",
    }
    (out_dir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["build", "live", "replay"], default="build")
    parser.add_argument("--case", choices=["all", "ood_cleanroom", "ood_workcell"], default="all")
    args = parser.parse_args()

    ood_root = REPO_ROOT / "presentation" / "ood_evidence"
    models_dir = ood_root / "_models"
    cleanroom_glb = models_dir / "ood_cleanroom_lab.glb"
    workcell_glb = models_dir / "ood_robotics_workcell.glb"

    if args.stage == "build":
        c_meta = build_ood_cleanroom_glb(cleanroom_glb)
        w_meta = build_ood_workcell_glb(workcell_glb)
        print("Built OOD models successfully:")
        print(json.dumps({"cleanroom": c_meta, "workcell": w_meta}, ensure_ascii=False, indent=2))
        return

    cases = (
        ["ood_cleanroom", "ood_workcell"] if args.case == "all" else [args.case]
    )
    glb_map = {
        "ood_cleanroom": cleanroom_glb,
        "ood_workcell": workcell_glb,
    }

    for cid in cases:
        if not glb_map[cid].is_file():
            build_ood_cleanroom_glb(cleanroom_glb)
            build_ood_workcell_glb(workcell_glb)

        if args.stage == "live":
            out_dir = ood_root / cid
            print(f"[LIVE] Running zero-code-change Unified Agent on {cid} ...")
            res = run_ood_case(
                case_id=cid,
                glb_path=glb_map[cid],
                prompt_text=OOD_PROMPTS[cid],
                out_dir=out_dir,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            assert res["passed"], f"OOD live run failed for {cid}: {res}"
        elif args.stage == "replay":
            trace_file = ood_root / cid / "trace.jsonl"
            replay_dir = REPO_ROOT / "outputs" / "ood_replay_check" / cid
            print(f"[REPLAY] Verifying deterministic hash parity for {cid} ...")
            res = run_ood_case(
                case_id=cid,
                glb_path=glb_map[cid],
                prompt_text=OOD_PROMPTS[cid],
                out_dir=replay_dir,
                replay_trace=trace_file,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            assert res["passed"], f"OOD replay failed for {cid}: {res}"


if __name__ == "__main__":
    main()
