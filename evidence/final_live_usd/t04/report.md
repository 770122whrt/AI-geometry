# Task 04 家具摆放合规性审查报告（Model C）

## 0. 房间识别与坐标基准
通过 `build_scene_graph(auto_infer_room=True)` 从纯几何推断出房间外壳：**enclosure_group_id = `g1`**，净尺寸 4.8000 m × 4.0000 m × 3.0000 m，地面面积 19.2000 m²[#call_01_2pNGfM8GE2F9gDcGlyBc1297]。
- 房间语义名称/编号/功能：**未知（unknown）**；缺失信息：`room_name_or_number`、`functional_category_metadata`[#call_01_2pNGfM8GE2F9gDcGlyBc1297]。
- 地板：`p03`，elev [-0.1200, 0.0000] m，顶面 h=0 为房间足迹边界；平面 4.8×4.0 m，fp_area=19.2000 m²[#call_00_r6YNu8PtGZOePCSJm0e07857]。
- 墙体：左墙 `p05`、右墙 `p06`、后墙 `p08`[#call_01_2pNGfM8GE2F9gDcGlyBc1297]。
- 门洞（地板级贯通开口）：位于**左墙 `p05`**，宽 1.0000 m、高 2.1000 m、门槛 sill=0.0000 m[#call_01_V07OLNDBjrBci1SsX3xi5760]；局部坐标中心 u=0.0, v=0.95[#call_01_2pNGfM8GE2F9gDcGlyBc1297]。
- 窗洞（抬高贯通开口）：位于**后墙 `p08`**，1.4000 m×1.4000 m，sill=0.9000 m[#call_00_pZ6w7OcsVhU86hmdX1AW3602]。
- 非家具构件（已剔除）：门扇 `p12`（overlaps_opening=True、贴左墙、dist=0.0603 m）[#call_00_wcQqZL7dJnJCcMrjGtre9852]、门框竖梃 `p04`/`p16`、门框上楣 `p09`、门把手 `p02`、窗框 `p01`、窗玻璃 `p14`、画布 `p07`、画框 `p10`[#call_01_2pNGfM8GE2F9gDcGlyBc1297][#call_01_bAfJfpiQnFUBAiEEZMWn1125]。

## 1. 家具数量核查（家具数量规则）
- 房间 g1 内唯一的家具为**椅子 `p15`**（OBB 0.9×0.5×0.46 m，elev [0.0000, 0.9000] m，单连通分量，落地放置）[#call_00_r6YNu8PtGZOePCSJm0e07857][#call_00_L05hpYzkANDPLUiOc72G0513]。
- 其余零件 `p11`/`p13`/`p17`/`p18` 属于组 **g2/g3**，位于左墙外（局部 u 约 -13.9 ~ -2.8 m），**不属于本房间**，不计入[#call_00_kS2kmR5NuwM1c9vG12AA4068]。
- 几何判定：`furniture_count: status=pass, value=1, threshold=1`[#call_00_Nuk9BnyUXoQQkZougii29029]。
- **结论：通过（pass）** —— 房间至少有一件家具（椅子计为家具）。

| 项目 | 实测值 | 阈值 | 结论 | 出处 |
|---|---|---|---|---|
| 家具件数 | 1 | ≥1 | 通过 | [#call_00_Nuk9BnyUXoQQkZougii29029] |

## 2. 占地完整性与穿墙核查
- `footprint_in_floor: status=pass, value=0.0, threshold=0.001 m`，备注最小余量 **0.4700 m**（椅子足迹距地板边界）[#call_00_Nuk9BnyUXoQQkZougii29029]。
- 椅子局部足迹 aabb=[0.47, 1.37, 0.93, 1.87]（u_min, v_min, u_max, v_max），全部落在 0≤u≤4.8、0≤v≤4.0 内[#call_00_r6YNu8PtGZOePCSJm0e07857]。
- 椅子与地板 `p03`：面接触 `face_contact`，接触面积 0.012100 m²，相交体积 0.000000 m³，足迹重叠 0.2300 m²[#call_03_4PnYPZHZb5FweYZE5hyC5216]（落地支撑，未沉入地板）。
- 穿墙核查（`wall_penetration: status=pass, value=0.0, threshold=1e-07 m³`，最大重叠 0.000000000 m³）[#call_00_Nuk9BnyUXoQQkZougii29029]。逐墙复核：
  - 与左墙 `p05`：separated，表面距离 **0.4700 m**，相交体积 0.000000000 m³[#call_01_gc7yyamr1CUqbVSy2m0J7864]。
  - 与右墙 `p06`：separated，表面距离 **3.8700 m**，相交体积 0.000000000 m³[#call_01_qcTTShOfFN7NeIP8GUHp4100]。
  - 与后墙 `p08`：separated，表面距离 **2.1300 m**，相交体积 0.000000000 m³[#call_02_ooGHzXThU5aWWLlUseEy8878]。
- **结论：通过（pass）** —— 完整占地位于地板边界内且未穿入任何墙体。

| 项目 | 实测值 | 阈值 | 结论 | 出处 |
|---|---|---|---|---|
| 足迹最小地板边界余量 | 0.4700 m | ≥0.001 m | 通过 | [#call_00_Nuk9BnyUXoQQkZougii29029] |
| 与左墙 p05 距离 | 0.4700 m | —（不重叠） | 通过 | [#call_01_gc7yyamr1CUqbVSy2m0J7864] |
| 与右墙 p06 距离 | 3.8700 m | —（不重叠） | 通过 | [#call_01_qcTTShOfFN7NeIP8GUHp4100] |
| 与后墙 p08 距离 | 2.1300 m | —（不重叠） | 通过 | [#call_02_ooGHzXThU5aWWLlUseEy8878] |
| 墙体相交体积 | 0.000000000 m³ | ≤1e-07 m³ | 通过 | [#call_00_Nuk9BnyUXoQQkZougii29029] |

## 3. 到门洞底边最短平面距离核查
本房间只有**一个门洞**（左墙 `p05`，地板级贯通口，门槛 sill=0.0000 m，尺寸 1.0000 m×2.1000 m）[#call_01_V07OLNDBjrBci1SsX3xi5760]；后墙开口是 **sill=0.9000 m 的窗洞**，不属于门洞，不参与门距判定[#call_00_pZ6w7OcsVhU86hmdX1AW3602]。
- `door_clearance: status=fail`，备注“Min door distance is **0.4700 m** (< 1.000 m)”，阈值 `1.0 m`[#call_00_Nuk9BnyUXoQQkZougii29029]。
- 与门框竖梃 `p04` 表面距离 **0.4400 m**[#call_01_SVNSryeVotBXIHZpeXfb4557]、与 `p16` 表面距离 **0.974936 m**[#call_02_bStIJPyTEe8My2upauJ30243]，均说明椅子紧贴门洞内侧。
- 缺口：实测 0.4700 m 比要求的 1.0000 m 少 0.53 m（不满足、差距明显）[#call_00_Nuk9BnyUXoQQkZougii29029]。
- **结论：不通过（fail）** —— 椅子 `p15` 到左墙门洞底边的最短平面距离为 0.4700 m，小于 1.0000 m 下限[#call_00_Nuk9BnyUXoQQkZougii29029]。

| 项目 | 实测值 | 阈值 | 结论 | 涉及物体/位置 | 出处 |
|---|---|---|---|---|---|
| 到左墙门洞最短平面距离 | 0.4700 m | ≥1.000 m | 不通过 | 椅子 p15，前左角、门内侧 | [#call_00_Nuk9BnyUXoQQkZougii29029] |
| 到门框 p04 表面距离 | 0.4400 m | —（参考） | — | p15 ↔ p04 | [#call_01_SVNSryeVotBXIHZpeXfb4557] |
| 到门框 p16 表面距离 | 0.974936 m | —（参考） | — | p15 ↔ p16 | [#call_02_bStIJPyTEe8My2upauJ30243] |

## 4. 四项结论汇总

| # | 规则 | 结论 | 关键精确测量值 | 出处 |
|---|---|---|---|---|
| 1 | 家具数量 | **通过** | 1 件（椅子 p15），阈值 ≥1 | [#call_00_Nuk9BnyUXoQQkZougii29029] |
| 2 | 占地范围（完整位于地板内） | **通过** | 最小边界余量 0.4700 m，阈值 ≥0.001 m | [#call_00_Nuk9BnyUXoQQkZougii29029] |
| 3 | 距门距离（≥1 m 含刚好 1 m） | **不通过** | 0.4700 m，阈值 1.000 m | [#call_00_Nuk9BnyUXoQQkZougii29029] |
| 4 | 穿墙情况 | **通过** | 墙体相交体积 0.000000000 m³，阈值 ≤1e-07 m³ | [#call_00_Nuk9BnyUXoQQkZougii29029] |

**唯一违规项**：距门距离。全部“不通过”均指向**椅子 `p15`（房间 g1，前左角、左墙门洞内侧）**。本次审查为只读检查，**未移动、未删除任何物体，`main` 分支未被修改**，故无需分支/导出操作。

## 5. 视觉定性核查（隔离核查）
- 透视图 `views/main_room_v2.png`（含门槛净空弧）：[#call_00_WFtgiOTGBaxxLl0BzEsU0489]
  - [agree] 室内只有一件椅子类家具，立于地面、靠近左墙门洞[#call_00_V52FyJ5T0B4Qi5AYyL7f0473]；
  - [agree] 椅子未与任何墙体板相交/穿透[#call_00_V52FyJ5T0B4Qi5AYyL7f0473]；
  - [**disagree**] “椅子位于门洞净空圆弧之内”——视觉模型观察到蓝色椅子**跨越红色虚线净空弧**、右侧部分伸到弧外[#call_00_V52FyJ5T0B4Qi5AYyL7f0473]。该“不一致”实为对同一事实的确认：椅子比净空弧更靠近门，与几何实测 0.4700 m[#call_00_Nuk9BnyUXoQQkZougii29029] 完全吻合；几何结果具有最高权威性，因此维持**不通过**判定。
- 俯视图 `views/main_top.png`：[#call_01_gE07f9q6uEtWbQ3Pgqg85694]
  - [agree] 高亮椅子足迹完全位于矩形地板边界内[#call_01_p7UFOAGEYY4TRMqfzBHF8273]；
  - [agree] 椅子位于前左角近门洞处，而非房间中央[#call_01_p7UFOAGEYY4TRMqfzBHF8273]。
- 轴测图 `views/main_iso.png`（高亮 p15）：[#call_01_Unus3HD9zddiYotsCgF00366]
  - [agree] 室内仅一件椅子家具[#call_00_jLVHy2L2CtRSRSoHghQX7891]；
  - [agree] 椅子位于左墙门洞旁、贴近门口[#call_00_jLVHy2L2CtRSRSoHghQX7891]；
  - [agree] 可见墙体、窗洞、门框及右墙画框，无其他家具[#call_00_jLVHy2L2CtRSRSoHghQX7891]。

## 6. 假设与说明
1. 坐标：世界 up = (0,0,1)；局部 (u,v) 关系中 u 由左墙内表面 u=0 指向右墙，v 由前方开口 v=0 指向后墙[#call_01_2pNGfM8GE2F9gDcGlyBc1297]。
2. 门洞底边按**内墙面上地板级开口下沿**测量，未扣除门框/门扇（FAQ 规定）[#call_01_V07OLNDBjrBci1SsX3xi5760]。
3. 距离阈值 1.000 m 为**含等号**（刚好 1 m 通过）；本次实测 0.4700 m 远离边界，判定稳健[#call_00_Nuk9BnyUXoQQkZougii29029]。
4. 仅 `g1` 为本次目标房间；`g2/g3` 的空间分离物体未纳入[#call_00_kS2kmR5NuwM1c9vG12AA4068]。
