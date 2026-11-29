# Task 05 报告：椅子多位置摆放比较、规则检查与修复验证（Model C）

## 0. 房间与坐标系基线（工具复核）

`build_scene_graph` 给出封闭群组 `enclosure_group_id = g1`，净空间 **4.8000 m × 4.0000 m × 3.0000 m**，地板面积 **19.199999 m²**，椅脚占地 **0.23 m²**，剩余可用地板面积 **18.969999 m²** [#call_01_vhpQWxXI4510bk2ivhAw6544]。
房间开口检测结果：**左墙门洞**宽 **1.000 m**、高 **2.100 m**、门槛标高 **0.000 m**、中心 `center_uv = [0.0, 0.95]`；**后墙窗洞**宽 **1.400 m**、高 **1.400 m**、窗台标高 **0.900 m**、中心 `center_uv = [2.4, 4.0]` [#call_01_vhpQWxXI4510bk2ivhAw6544]。

- 局部坐标系轴向判定（由工具报告独立验证，不使用节点名称）：沿 +u 平移后世界质心 x 由 5.3 变为 5.9，故 **+u = 世界 +x**（自左墙内侧指向右墙）[#call_00_8zRSMw7MI4UHH3z3rozN5737]；沿 +v 方向平移后局部 v 由 1.62 变为 2.52、世界 z 由 0.32315 变为 -0.57685，故 **+v = 世界 −z**（自地板前边界指向后墙）[#call_00_ndEg0HYxHybMt571WY1l2630]；`h` 向上。
- 椅子部件 = **p15**：OBB 为 (0.900, 0.500, 0.460) m，立面高度区间 **[0.0000, 0.9000] m**，占地 0.2300 m²，体积 0.025157 m³，水密、单连通 [#call_00_XN9rSiXHNHy1WF0VysFl7070]，与地板 p03 表面距离 0.0000 m（椅脚落地）[#call_00_XN9rSiXHNHy1WF0VysFl7070]。
- 房间名称/编号/功能元数据缺失，标注为 **unknown**（`missing_information = ['room_name_or_number','functional_category_metadata']`）[#call_01_vhpQWxXI4510bk2ivhAw6544]。

## 1. 椅子原始 (u, v) 位置（要求 3 前提）

原始椅子（main 分支，未改动）的局部占地中心为 **u = 0.7000 m, v = 1.6200 m**，占地 AABB 为 u 向 [0.47, 0.93]、v 向 [1.37, 1.87] [#call_00_XN9rSiXHNHy1WF0VysFl7070]。
即：**位置 1 的坐标与原位完全一致**（原地未移动），故该位置相对原始位置的位移为零 [#call_00_Hjpr8YIbYdnt3j8nsbme5639]。

## 2. 三个独立分支的摆放（要求 1）

均在 main 的独立分支上执行 `place_center_uv_m`，保持朝向/形状不变、椅脚落地；刚性不变性 vol_diff 与 edge_diff 逐分支均为零（逐分支引用见下表各行）：

| 分支 | 目标 (u, v) | 实测中心 (u, v) | 体积/边长变化 |
|---|---|---|---|
| pos1 | (0.70, 1.62) | (0.7000, 1.6200) [#call_00_Hjpr8YIbYdnt3j8nsbme5639] | 0.000000000 / 0.000000000 [#call_00_Hjpr8YIbYdnt3j8nsbme5639] |
| pos2 | (1.60, 1.62) | (1.6000, 1.6200) [#call_01_uQdav8HoDXxNl5rQyVqT1290] | 0.000000000 / 0.000000000 [#call_01_uQdav8HoDXxNl5rQyVqT1290] |
| pos3 | (1.20, 2.40) | (1.2000, 2.4000) [#call_02_9Nex0AM4UtSluZs9jp2U5529] | 0.000000000 / 0.000000000 [#call_02_9Nex0AM4UtSluZs9jp2U5529] |

落地高度复核（属性 `elev_m`）：pos2 为 [0.0000, 0.9000] m [#call_00_11g91xWjlQI4witLMLB59080]；pos3 为 [0.0000, 0.9000] m [#call_01_hTmnCSsXlRTCGLgQTZS92559]。

## 3. 四项规则逐一检查（要求 2，含 query_margins=True）

阈值：家具数 ≥ 1 件；占地须在地板内（净距阈值 0.001 m）；门洞净距 ≥ **1.000 m**（含等号通过）[#call_00_HGdNz7cSSYk5xPfJ2WPm3355]；穿墙体积 ≤ 1e-07 m³ [#call_01_NhwQJGcV1KiQvjtrIm8C1192]。

### 位置 1 —— pos1：**未通过（all_pass=False）** [#call_00_HGdNz7cSSYk5xPfJ2WPm3355]

| 规则 | 状态 | 实测值 | 阈值 |
|---|---|---|---|
| furniture_count | pass | 1 件 | 1 件 [#call_00_HGdNz7cSSYk5xPfJ2WPm3355] |
| footprint_in_floor | pass | 侵入 0.0 m；地板内最小净距 0.4700 m | 0.001 m [#call_00_HGdNz7cSSYk5xPfJ2WPm3355] |
| door_clearance | **fail** | **0.4700 m** | 1.0 m [#call_00_HGdNz7cSSYk5xPfJ2WPm3355] |
| wall_penetration | pass | 0.0 m³ | 1e-07 m³ [#call_00_HGdNz7cSSYk5xPfJ2WPm3355] |

可行裕量：`status=feasible`，`feasible_area = 12.8214 m²`，最优修复 `direction = right (+u)`，`du_m = 0.6`，`dv_m = 0.0`，`target = (1.3, 1.62)`，`move_distance_m = 0.6`，`door_distance_m = 1.07`，`verified_all_pass = True` [#call_00_HGdNz7cSSYk5xPfJ2WPm3355][#call_00_gH7GQ7rU30syRnj6JxVM7808]。

### 位置 2 —— pos2：**全部通过（all_pass=True）** [#call_01_NhwQJGcV1KiQvjtrIm8C1192]

| 规则 | 状态 | 实测值 | 阈值 |
|---|---|---|---|
| furniture_count | pass | 1 件 | 1 件 [#call_01_NhwQJGcV1KiQvjtrIm8C1192] |
| footprint_in_floor | pass | 侵入 0.0 m；地板内最小净距 1.3700 m | 0.001 m [#call_01_NhwQJGcV1KiQvjtrIm8C1192] |
| door_clearance | pass | **1.3700 m** | 1.0 m [#call_01_NhwQJGcV1KiQvjtrIm8C1192] |
| wall_penetration | pass | 0.0 m³ | 1e-07 m³ [#call_01_NhwQJGcV1KiQvjtrIm8C1192] |

裕量：`feasible_area = 12.8214 m²`，`best_repair = right (+u), du_m = 0.1, move_distance_m = 0.1, door_distance_m = 1.47`，`verified_all_pass = True` [#call_01_NhwQJGcV1KiQvjtrIm8C1192]。

### 位置 3 —— pos3：**全部通过（all_pass=True）** [#call_02_bHCPgYEzSidrNXS0dw6W9326]

| 规则 | 状态 | 实测值 | 阈值 |
|---|---|---|---|
| furniture_count | pass | 1 件 | 1 件 [#call_02_bHCPgYEzSidrNXS0dw6W9326] |
| footprint_in_floor | pass | 侵入 0.0 m；地板内最小净距 0.9700 m | 0.001 m [#call_02_bHCPgYEzSidrNXS0dw6W9326] |
| door_clearance | pass | **1.1962 m** | 1.0 m [#call_02_bHCPgYEzSidrNXS0dw6W9326] |
| wall_penetration | pass | 0.0 m³ | 1e-07 m³ [#call_02_bHCPgYEzSidrNXS0dw6W9326] |

裕量：`feasible_area = 12.8214 m²`，`best_repair = right (+u), du_m = 0.1, move_distance_m = 0.1, door_distance_m = 1.2786`，`verified_all_pass = True` [#call_02_bHCPgYEzSidrNXS0dw6W9326]。

## 4. 相对原始位置的移动距离比较与最优选择（要求 3）

原始位置 (u = 0.7000, v = 1.6200) [#call_00_XN9rSiXHNHy1WF0VysFl7070]。为得到**工具计算的精确欧氏位移**，从 pos1（= 原始位置）出发，用已应用终位姿态的线性扫掠分别验证到达 pos2、pos3 所需行程，并以终位实测 (u, v) 反证：

| 候选 | 已验证行程距离 | 终位实测 (u, v) | 规则结果 |
|---|---|---|---|
| 位置 2 | **0.9000 m** [#call_00_RIOGPV6qiUX0Gu0TCQ1s7407] | (1.6000, 1.6200) [#call_00_inMgZlwvl7bepMXgMP279257] | 全通过 [#call_01_NhwQJGcV1KiQvjtrIm8C1192] |
| 位置 3 | **0.9276 m** [#call_01_7mOew9VkF9Kx7YH1plFN4178] | (1.200913, 2.400723) [#call_01_rcqaNGfaCUGBz07RKy4u0817] | 全通过 [#call_02_bHCPgYEzSidrNXS0dw6W9326] |
| 位置 1 | 原位（位移为零）[#call_00_Hjpr8YIbYdnt3j8nsbme5639] | (0.7000, 1.6200) [#call_00_Hjpr8YIbYdnt3j8nsbme5639] | 未通过（门距 0.4700 m）[#call_00_HGdNz7cSSYk5xPfJ2WPm3355] |

两条扫掠均 `collision_free=True`、`max_inter_vol = 0.000000000 m³`，刚性不变性 vol_diff / edge_diff 均为零 [#call_00_RIOGPV6qiUX0Gu0TCQ1s7407][#call_01_7mOew9VkF9Kx7YH1plFN4178]。

**结论：在通过检查的位置中，位置 2 的移动距离 0.9000 m 小于位置 3 的 0.9276 m，故推荐位置 2（u = 1.60 m, v = 1.62 m）** [#call_00_RIOGPV6qiUX0Gu0TCQ1s7407][#call_01_7mOew9VkF9Kx7YH1plFN4178]。位置 2 的 v 坐标与原位一致（均为 1.6200 m，属纯 u 向平移），且门洞净距 1.3700 m 为三者中富余最大 [#call_01_NhwQJGcV1KiQvjtrIm8C1192]。

## 5. 未通过位置（位置 1）的修复方案与验证（要求 4）

位置 1 唯一失败项是门洞净距 0.4700 m（要求 ≥ 1.000 m）[#call_00_HGdNz7cSSYk5xPfJ2WPm3355]。修复副本分支 `repair_pos1` 由 pos1 fork 而来 [#call_00_6hfpu9z5hxDzaSb9gv0R4667]，在该分支上执行精确平移：

**方案 A（推荐，向右 +u）**：`translation_uv_m = [0.6, 0.0]` → **向右（+u）0.60 m，向后（+v）0.00 m**，新中心 **(1.3000, 1.6200)** [#call_00_8zRSMw7MI4UHH3z3rozN5737]。
复检 `all_pass=True` [#call_00_XPsDekf5IYaZQIaIjq7N7826]：

| 规则 | 状态 | 实测值 | 阈值 |
|---|---|---|---|
| furniture_count | pass | 1 件 | 1 件 [#call_00_XPsDekf5IYaZQIaIjq7N7826] |
| footprint_in_floor | pass | 侵入 0.0 m；地板内最小净距 1.0700 m | 0.001 m [#call_00_XPsDekf5IYaZQIaIjq7N7826] |
| door_clearance | pass | **1.0700 m** | 1.0 m [#call_00_XPsDekf5IYaZQIaIjq7N7826] |
| wall_penetration | pass | 0.0 m³ | 1e-07 m³ [#call_00_XPsDekf5IYaZQIaIjq7N7826] |

该分支剩余裕量显示可再向左 0.05 m 至 u = 1.25 仍通过，门距 1.02 m [#call_00_XPsDekf5IYaZQIaIjq7N7826]。

**方案 B（备选，纯向后 +v）**：先验证纯 u 保持不变、+v 0.70 m 不足以修复（中心 (0.7000, 2.3200)，门距仅 0.7780 m，仍 fail [#call_00_8JOhE9nGspUABpjhw1G98745]）；再按工具给出的可行修复值 **向后 +v 0.35 m** 至 **(0.7000, 2.6700)** [#call_00_hHqHuUCRYelObEhCrjp35488]，复检 `all_pass=True`，门洞净距 **1.0779 m** [#call_00_b25VWuAHpHFMwuZ9wtbD7006]。
即方案 B 为两段已分别验证的行程：先向后 0.70 m [#call_00_8JOhE9nGspUABpjhw1G98745]，再继续向后 0.35 m [#call_00_hHqHuUCRYelObEhCrjp35488]，终位 (0.7000, 2.6700) [#call_00_hHqHuUCRYelObEhCrjp35488]。

两项修复的穿墙体积均为 0.0 m³；占地最小净距分别为 1.0700 m 与 0.4700 m，均远大于 0.001 m 阈值，故占地规则通过 [#call_00_XPsDekf5IYaZQIaIjq7N7826][#call_00_b25VWuAHpHFMwuZ9wtbD7006]。

## 6. 渲染与视觉定性核查（要求 5）

- 修复后中性**顶视**渲染：`views/repair_pos1_top.png`（含地板 p03、左/右/后墙 p05/p06/p08、椅子 p15，椅子高亮）[#call_00_fHXchG6xv7H3sSU32YhZ5946]。
- 选中位置 2 顶视渲染：`views/pos2_top.png` [#call_01_ug2wWySVX2FRYTtAIQrF5458]。
- 备选修复顶视渲染：`views/repair_pos1_alt_v2_top.png` [#call_01_45p4XZslyiminBkUpJA00684]。

隔离视觉核查（全部 `agree`，无 disagree）：
- `repair_pos1_top.png`：①椅子占地矩形远离左墙、不接触任何墙；②位于房间地板内偏左中区域；③单一矩形占地且不与任何墙板重叠 —— 三条均 agree [#call_00_wnmfumCPaq9rqDHdbh9l1514]。
- `pos2_top.png`：①椅子在地板上远离所有墙；②与左墙之间有可见间隙；③不与后墙/右墙相交 —— 三条均 agree [#call_01_j5FLlhnX3caj8uyBYGBn2328]。
- `repair_pos1_alt_v2_top.png`：①椅子更靠内、远离前侧开口且不触墙；②完整位于地板板上 —— 两条均 agree [#call_00_3siRyuLrA2Q190KsWUXO0260]。

## 7. 导出与子进程独立验证

| 文件 | 分支 | 水密 | 边界边 | 非流形边 | 重复面 | 体积 |
|---|---|---|---|---|---|---|
| task05_pos2_selected.glb | pos2 | True | 0 | 0 | 0 | 9.437164 m³（体积偏差 0.000000）[#call_00_ZkTRZCLrv4YwIwpK0qXe2906] |
| task05_repair_pos1.glb | repair_pos1 | True | 0 | 0 | 0 | 9.437164 m³（体积偏差 0.000000）[#call_01_2vvokd9VBeqZNAW2Y73T7006] |

两者 `passed=True`、`elevation_invariance_ok=True`，重新加载后几何与导出前一致（+Y-up）[#call_00_ZkTRZCLrv4YwIwpK0qXe2906][#call_01_2vvokd9VBeqZNAW2Y73T7006]。

## 8. 假设与说明

1. 门洞净距按**门槛底边、不扣除门框/门扇**计算（开口 `sill = 0.000 m`、宽 1.000 m，中心 v = 0.95）[#call_01_vhpQWxXI4510bk2ivhAw6544]。
2. 阈值含等号：门距恰为 1.000 m 视为 pass（本次最小值 0.4700 m 为 fail，无等号案例）[#call_00_HGdNz7cSSYk5xPfJ2WPm3355]。
3. 椅子只做刚性平移，世界朝向未施加任何旋转、形状不变，椅脚落在 h = 0 [#call_00_Hjpr8YIbYdnt3j8nsbme5639]。
4. 因房间名/编号/功能元数据缺失，相关字段标注为 **unknown** [#call_01_vhpQWxXI4510bk2ivhAw6544]；所有语义（墙/门/窗/画/椅子）均由几何关系判定，未使用节点名称或材质颜色。
5. main 分支未被修改；全部改动发生于 fork 分支 pos1 / pos2 / pos3 / repair_pos1 / repair_pos1_alt_v / repair_pos1_alt_v2 / d2 / d3 / disp_pos2 / disp_pos3 / scratch_dist [#call_00_VvHKnQR5X8zhLVym66Xy6644][#call_01_vBIsnqeAMdqaW6gK3U1n1496][#call_02_TnAdrgLjLb76RYYg5dEm9194][#call_00_6hfpu9z5hxDzaSb9gv0R4667]。

## 9. 最终结论（逐项回答）

1. 三位置均已在独立分支完成摆放，中心坐标与目标一致（刚性体积/边长变化为零），椅脚落地 [#call_00_Hjpr8YIbYdnt3j8nsbme5639][#call_01_uQdav8HoDXxNl5rQyVqT1290][#call_02_9Nex0AM4UtSluZs9jp2U5529]。
2. 四项规则：位置 1 **未通过**（门距 0.4700 m）[#call_00_HGdNz7cSSYk5xPfJ2WPm3355]；位置 2 [#call_01_NhwQJGcV1KiQvjtrIm8C1192] 与位置 3 [#call_02_bHCPgYEzSidrNXS0dw6W9326] **全部通过**；未通过分支已用 query_margins 得到精确可行平移量（`right (+u) 0.6 m`，门距 1.07 m）[#call_00_HGdNz7cSSYk5xPfJ2WPm3355]。
3. 原始 (u, v) = (0.7000, 1.6200) [#call_00_XN9rSiXHNHy1WF0VysFl7070]；通过位置中位移最小者为**位置 2（0.9000 m，小于位置 3 的 0.9276 m）** [#call_00_RIOGPV6qiUX0Gu0TCQ1s7407][#call_01_7mOew9VkF9Kx7YH1plFN4178]。
4. 位置 1 的修复：**向右 (+u) 0.60 m、前后不动** → (1.3000, 1.6200)，复检四项全通过、门距 1.0700 m [#call_00_8zRSMw7MI4UHH3z3rozN5737][#call_00_XPsDekf5IYaZQIaIjq7N7826]；备选**纯向后 (+v)** 先 0.70 m 再 0.35 m → (0.7000, 2.6700)，门距 1.0779 m，四项全通过 [#call_00_8JOhE9nGspUABpjhw1G98745][#call_00_hHqHuUCRYelObEhCrjp35488][#call_00_b25VWuAHpHFMwuZ9wtbD7006]。
5. 已渲染修复后中性顶视图并完成隔离视觉核查（全部 agree），编辑后模型导出 GLB 子进程验证通过 [#call_00_fHXchG6xv7H3sSU32YhZ5946][#call_00_wnmfumCPaq9rqDHdbh9l1514][#call_00_ZkTRZCLrv4YwIwpK0qXe2906][#call_01_2vvokd9VBeqZNAW2Y73T7006]。