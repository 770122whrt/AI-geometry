# Model C — Task 04 家具摆放合规性审查报告（只检查，不修改）

## 0. 场景与坐标基准
- 房间封闭组 **`g1`**，净空 **4.8000 m × 4.0000 m × 3.0000 m**，地板面积 **19.2000 m²** [#call_00_q4GEFto1sZz98QLVUkJV2069]；地板板件 `p03` 的局部足迹 aabb = `[0.0, 0.0, 4.8, 4.0]`，足迹面积 19.2000 m² [#call_00_EsSsYmRNH7dCjx00jNtJ4622]。
- 墙体：左墙 `p05`（局部足迹 u∈[-0.2,0.0]）、右墙 `p06`（u∈[4.8,5.0]）、后墙 `p08`（v∈[4.0,4.2]）[#call_00_EsSsYmRNH7dCjx00jNtJ4622]。
- 门洞：左墙 `p05` 上 1 个贯通洞口，**净宽 1.00 m、净高 2.10 m、门槛高 0.00 m** [#call_00_xjRLWxIa0x1YZSEN3CDB4543][#call_00_q4GEFto1sZz98QLVUkJV2069]；洞口中心局部坐标 **u=0.0, v=0.95 m** [#call_00_q4GEFto1sZz98QLVUkJV2069]。后墙另有一个高处窗洞（w=1.4 m, h=1.4 m, 窗台 0.9 m, 中心 u=2.4, v=4.0）[#call_00_q4GEFto1sZz98QLVUkJV2069]，非门洞，不参与距离判定。
- 房间名称 / 编号 / 功能类别元数据缺失（`room_name_or_number`, `functional_category_metadata`）[#call_00_q4GEFto1sZz98QLVUkJV2069] → 记为 **unknown**。

## 1. 家具数量统计
- 房间 `g1` 内唯一的家具是 **椅子 `p15`**（OBB 0.9×0.5×0.46 m，占地 0.2300 m²，落地 h∈[0.0000, 0.9000] m）[#call_00_EsSsYmRNH7dCjx00jNtJ4622]；`build_scene_graph` 同样给出家具归属 `{'p15': 'g1'}` 与椅子足迹 `chair_fp=0.23 m²` [#call_00_q4GEFto1sZz98QLVUkJV2069]。
- 非家具（不计入）：门扇 `p12`、门把手 `p02`、门套 `p04`/`p16`、门楣 `p09`、窗框 `p01`、窗玻璃 `p14`、画框 `p07`、画板 `p10` [#call_00_q4GEFto1sZz98QLVUkJV2069][#call_00_EsSsYmRNH7dCjx00jNtJ4622]。
- 另有三个空间上分离、不属于本房间封闭组的组：`g2`（`p11` 边长 2.5 m 方块中心 u=-9.85；`p17` 半径 1.000000 m 球体，中心 u=-12.90）、`g3`（`p13` 与 `p18`，中心 u≈-4.6）[#call_00_Ba0H9CxX6jHd7slu8MSz9770][#call_00_EsSsYmRNH7dCjx00jNtJ4622]；它们在地板足迹（u∈[0.0, 4.8]）范围之外，**不构成本房间家具** [#call_00_Ba0H9CxX6jHd7slu8MSz9770]。
- 规则结果：**furniture_count = pass**，实测值 **1** 件，阈值 **1** 件 [#call_00_CaUK9DbA9Wcbth27uwLI7608]。

## 2. 占地是否在地板内 / 是否穿墙
| 检查项 | 实测值 | 阈值 | 结论 | 出处 |
|---|---|---|---|---|
| 占地在地板内（最小离边净距） | 0.4700 m | > 0.001 m | 通过 | [#call_00_CaUK9DbA9Wcbth27uwLI7608] |
| 椅子足迹面积 | 0.2300 m² | — | 参考 | [#call_00_EsSsYmRNH7dCjx00jNtJ4622] |
| 椅子足迹矩形 u∈[0.47,0.93], v∈[1.37,1.87] | 边界均落地板 u∈[0.0,4.8]、v∈[0.0,4.0] 内 | — | 通过 | [#call_00_EsSsYmRNH7dCjx00jNtJ4622] |
| 与地板 p03 关系 | face_contact，交体积 0.000000000 m³，足迹重叠 0.2300 m² | — | 正常落地 | [#call_02_m7GdUYf3oMcjE80MtqIS2157] |
| 穿墙（与墙体交叠体积） | 0.000000000 m³ | ≤ 1e-07 m³ | 通过 | [#call_00_CaUK9DbA9Wcbth27uwLI7608] |
| 到左墙 p05 表面距离 | 0.470000 m，交体积 0.000000000 m³，平面重叠 0.0000 m² | — | 无穿墙 | [#call_01_LvM5oJolWQ1oP4WtW4df0851] |
| 到后墙 p08 表面距离 | 2.130000 m，交体积 0.000000000 m³ | — | 无穿墙 | [#call_00_jnXiAlkHi2m4NBF8wMNF5929] |
| 到右墙 p06 表面距离 | 3.870000 m，交体积 0.000000000 m³ | — | 无穿墙 | [#call_01_dhienurZXpUSkNPdhFj95139] |

结论：**footprint_in_floor = pass**（最小净距 0.4700 m）[#call_00_CaUK9DbA9Wcbth27uwLI7608]；**wall_penetration = pass**（最大墙体交叠 0.000000000 m³）[#call_00_CaUK9DbA9Wcbth27uwLI7608]。

## 3. 家具占地边缘到门洞底边线段的最短平面距离
- 门洞底边：左墙门洞净宽 1.00 m、门槛 0.00 m [#call_00_xjRLWxIa0x1YZSEN3CDB4543]，即局部坐标系中 u=0 墙内表面上、位于地板层、v 方向跨度等于门洞净宽且以 v=0.95 m 为中心的那条线段 [#call_00_q4GEFto1sZz98QLVUkJV2069]。
- 椅子 `p15` 足迹矩形 u∈[0.47,0.93]、v∈[1.37,1.87] [#call_00_EsSsYmRNH7dCjx00jNtJ4622]；其 v=1.37 m 的边与门洞线段在 v 方向有重叠，故最短距离取 u 方向差 **0.47 m**（即 0.4700 m，相对门洞线段 u=0）[#call_00_EsSsYmRNH7dCjx00jNtJ4622]。
- 工具直算：椅子相对左墙门洞中心 `right=0.7000 m, back=0.6700 m` [#call_00_EsSsYmRNH7dCjx00jNtJ4622]；约束求值给出**最小门距 0.46997 m**（即 0.4700 m）[#call_00_CaUK9DbA9Wcbth27uwLI7608]，与"椅子到左墙内表面 0.470000 m"的独立量测一致 [#call_01_LvM5oJolWQ1oP4WtW4df0851]。
- 阈值 **1.0 m**，实测 **0.4700 m**，不足 **0.53 m**（即 0.5300 m）[#call_00_CaUK9DbA9Wcbth27uwLI7608] → 含刚好 1 m 的包含式判据下仍**不通过**；违规物体：位于左墙门洞内侧、距左墙内表面 u≈0.47 m 处的椅子 `p15`（落地于地板 `p03` 上）[#call_00_CaUK9DbA9Wcbth27uwLI7608]。
- 参考（仅审查附注，未执行任何移动）：若需修复，最小平移为沿 +u 方向 0.6 m，目标中心 [1.3, 1.62]，届时门距 1.07 m，且四项验证全通过 [#call_00_CaUK9DbA9Wcbth27uwLI7608]。

## 4. 四项规则三态结论汇总
| 规则 | 结论 | 实测值 | 阈值 | 涉及物体 / 位置 | 出处 |
|---|---|---|---|---|---|
| 家具数量 | **通过** | 1 件 | ≥ 1 件 | 椅子 `p15`（房间 g1 内） | [#call_00_CaUK9DbA9Wcbth27uwLI7608] |
| 占地范围在室内 | **通过** | 最小离边净距 0.4700 m | > 0.001 m | 椅子 `p15`，足迹 u∈[0.47,0.93], v∈[1.37,1.87] | [#call_00_CaUK9DbA9Wcbth27uwLI7608][#call_00_EsSsYmRNH7dCjx00jNtJ4622] |
| 距门距离 ≥ 1 m | **不通过** | 0.4700 m | ≥ 1.0 m | 椅子 `p15` ↔ 左墙门洞底边（门洞中心 v=0.95 m） | [#call_00_CaUK9DbA9Wcbth27uwLI7608][#call_00_xjRLWxIa0x1YZSEN3CDB4543][#call_00_q4GEFto1sZz98QLVUkJV2069] |
| 穿墙情况 | **通过** | 最大墙体交叠 0.000000000 m³ | ≤ 1e-07 m³ | 椅子 `p15` 对 p05/p06/p08 | [#call_00_CaUK9DbA9Wcbth27uwLI7608][#call_01_LvM5oJolWQ1oP4WtW4df0851][#call_00_jnXiAlkHi2m4NBF8wMNF5929][#call_01_dhienurZXpUSkNPdhFj95139] |

**信息不足项**：房间名称 / 编号 / 功能类别无法从几何得到（unknown）[#call_00_q4GEFto1sZz98QLVUkJV2069]；四项判定所需几何（地板、三面墙、左墙门洞、椅子）齐备，故四项均有明确的 pass/fail。

## 5. 视觉定性核查
- 中性**俯视图 `room_v2`**（含门洞净距圆弧，高亮 `p15`）：`views/main_room_v2.png` [#call_00_2zNdCjAbsYg2XUNo3RGV6423]；隔离视觉核查三项断言全部 **agree**（椅子位于左墙门洞旁且落在净距圆弧内；足迹完全在地板内且不与墙相交；房间内仅一件家具）[#call_00_55YW3Y7U2WP25xAO2K241535]。
- 中性**透视图 `iso`**（高亮 `p15`）：`views/main_iso.png` [#call_01_BjgkvbXXS7Kb0ABsCd1b8657]；隔离视觉核查两项断言均 **agree**（椅子直立落地且与墙分离；房间内仅一件家具）[#call_01_DsikjaX1RkDNPG61f3hU6998]。
- 视觉结论与几何结论一致：数量 / 占地 / 穿墙通过，距门距离不通过；无 verdict=disagree，无需返工复验。

## 6. 假设与口径
1. 采用已加载局部帧 (u, v, up)：u 自左墙内表面（u=0）指向右墙，v 自前边（v=0）指向后墙 [#call_00_q4GEFto1sZz98QLVUkJV2069]。
2. 门洞门槛取"墙内表面上未扣除门套/门框的地板层切口底边"，门槛高 0.00 m [#call_00_xjRLWxIa0x1YZSEN3CDB4543]；仅左墙存在落地门洞，后墙洞口为高窗，不计入门洞距离 [#call_00_q4GEFto1sZz98QLVUkJV2069]。
3. 家具仅指椅子 `p15`（FAQ 口径：椅子算家具；门、窗、画框不算）[#call_00_q4GEFto1sZz98QLVUkJV2069]。
4. 阈值包含式：门距恰好等于阈值时视为通过（本案例实测 0.4700 m 远小于阈值，不影响结论）[#call_00_CaUK9DbA9Wcbth27uwLI7608]。
5. 本次审查全程只读：未创建分支、未做任何平移/切除/布尔等修改操作。
