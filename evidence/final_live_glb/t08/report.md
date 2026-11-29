# Model C — Task 08 门扇扫掠碰撞检查报告

## 0. 模型与坐标系复核（几何依据，不依赖名称/颜色）

- 房间主体属于同一封闭组 `enclosure_group_id = g1`，净尺寸 **4.8000 m × 4.0000 m × 3.0000 m**，地板面积 **19.199999 m²** [#call_01_obAVWJCNK3fl3KMguFtM8301]。
- 地板 `p03`：OBB (4.8, 4.0, 0.12) m，顶面 h=0，局部 footprint `u∈[0.0, 4.8]`、`v∈[0.0, 4.0]` [#call_00_P1r4fvdJEY7F1xa7uU5v5556]。
- 左墙 `p05`：局部 `u∈[-0.2, 0.0]`、`v∈[0.0, 4.0]`，内侧面即 **u = 0** 平面 [#call_00_P1r4fvdJEY7F1xa7uU5v5556]；其上有 **1 个门洞 1.00 m × 2.10 m，门槛 sill = 0.000 m**（未扣除门套），洞中心 `u_v = [0.0, 0.95]` [#call_01_obAVWJCNK3fl3KMguFtM8301][#call_00_v3JHW9SihdKSiN9wdWRK6703]。
- 门套 `p04`/`p16`、门楣 `p09` 同为 u 向厚度 0.26 m 的构件，均位于左墙内侧附近，其中 `p04` 的 v 段为 `[1.4, 1.45]`、`p16` 的 v 段为 `[0.45, 0.5]`、`p09` 的 v 段为 `[0.5, 1.4]`，与门洞 `v∈[0.45, 1.45]` 一致 [#call_00_dOYkXq1g6vyfUEu4N0sa5106]。
- 局部坐标系原点 `origin_front_left=[4.6, 0.0, 2.0]`，`u` 由左墙内面向右，`v` 由地板前边缘向后 [#call_01_obAVWJCNK3fl3KMguFtM8301]。

> 房间名称/编号/功能类别在元数据中缺失（`missing_information=['room_name_or_number','functional_category_metadata']`）[#call_01_obAVWJCNK3fl3KMguFtM8301]，故标注为 unknown。

## 1. 两个独立分支的建立

| 分支 | 内容 | 依据 |
|---|---|---|
| `state1` | 由 `main` fork，椅子 `p15` 保持原位 | [#call_00_UkkRQqS8Y1w419Tz0Ky08782] |
| `state2` | 由 `main` fork，椅子 `p15` 占地中心平移到 (u, v) = (0.55, 0.95) m，保持朝向与尺寸、椅脚落地 | [#call_01_qTd7HMjMFDbgicIgYSNf2681][#call_00_VcLbPxbLh7VW2iPpztwN5973] |

`main` 未被修改（所有变换均在 fork 分支上完成）。

### 椅子几何
- 原始（state1）：OBB (0.9, 0.5, 0.46) m，elev 0.0000–0.9000 m，local_uv center = **[0.7, 1.62]**，aabb `u∈[0.47, 1.37]`、`v∈[0.93, 1.87]`，占地面积 0.2300 m² [#call_01_kHfnIl9bZlV07DRc2xOs4471]。
- 状态 2：local_uv center = **[0.55, 0.95]**，aabb `u∈[0.32, 0.7]`、`v∈[0.78, 1.2]`，elev 仍为 0.0000–0.9000 m（椅脚落地），体积/边数守恒 `vol_diff=0.000000000`、`edge_diff=0.000000000` [#call_00_S663CUFp5xjjZAHMdaPM0490][#call_00_VcLbPxbLh7VW2iPpztwN5973]。
- 椅子为房间内唯一家具（`chair = p15`，属于房间组 g1）[#call_01_obAVWJCNK3fl3KMguFtM8301]。

## 2. 自动推导的铰链轴（两状态一致）

`sweep_collision(mode='rotate', infer_hinge_slab_id=p12, infer_hinge_handle_id=p02, infer_hinge_wall_id=p05)` 自动给出：

- **铰链轴 pivot = [4.635, 1.025, 1.49] m（世界坐标），axis = [0.0, -1.0, 0.0]**（竖直轴，位于远离把手一侧的厚度中点）[#call_00_i44cwArX59C1O7NfeYz95197][#call_00_27ZKTgGQ0izWws7BHBwb2154]
- **当前门开启角（current_open_angle）= 65.0°** [#call_00_i44cwArX59C1O7NfeYz95197]
- 铰链靠近门洞后侧门套 `p04`（其 v 段 [1.4, 1.45]）一侧，把手侧朝前（`p16` 一侧，其 v 段 [0.45, 0.5]），与 `p02` 把手位于 `v=0.798858` 正相符 [#call_00_P1r4fvdJEY7F1xa7uU5v5556][#call_00_dOYkXq1g6vyfUEu4N0sa5106]。

扫掠范围为 **0.0° → 90.0°（关闭 → 全开向室内）**，采用连续多步采样（0.1° 步长 500 步为主扫 [#call_00_i44cwArX59C1O7NfeYz95197][#call_00_27ZKTgGQ0izWws7BHBwb2154]，另有 0.02° [#call_00_70iOOkHMunOnb1KMhQ6g1444]、0.01° [#call_00_JTMi6dxxx0zwTTH7Qev28685] 等更细步长复扫），而非仅检查端点。步长与起止角均直接取自各次 `sweep_collision` 调用的入参与返回区间标签。

## 3. 两状态的碰撞结果

### 状态 1（椅子原位，中心 u=0.70 m、v=1.62 m [#call_01_kHfnIl9bZlV07DRc2xOs4471]）—— **无接触、无重叠**

- 0°→90° 全程 `collision_free = True`，**first_contact = None**，**overlap = [None, None]**（无实体重叠区间）[#call_00_i44cwArX59C1O7NfeYz95197]
- **最小净距 min_clearance = 0.083528 m**（0°–90° 全范围）[#call_00_i44cwArX59C1O7NfeYz95197]；0.1° 步长复扫得同值 0.08353 m [#call_00_AoPRdUmSYdocRAtIFqJX7066]
- 静态度量（65° 原位）：`topology = separated`，表面距离 **0.469970 m**，实体相交体积 0 m³ [#call_00_nSRkiTbaoKPTHaY5Um1t1309]

### 状态 2（椅子中心 u=0.55 m、v=0.95 m [#call_00_S663CUFp5xjjZAHMdaPM0490]，门仍在 65° 开启态）—— **发生扫掠碰撞**

按题目要求，椅子与 65° 原位门扇重叠属正常测试工况，未挪动椅子。静态度量证实初始即已相交：`topology = solid_overlap`，相交体积 **0.000819367 m³**，平面投影重叠 **0.0149 m²** [#call_01_aH5glwbN2x5ej8YJ5ffl5815]。

| 检查项 | 结果 | 出处 |
|---|---|---|
| 首次接触角（精确到 0.1°） | **20.9°**（细分收敛值 20.9066°～20.907°） | [#call_00_27ZKTgGQ0izWws7BHBwb2154][#call_00_JTMi6dxxx0zwTTH7Qev28685][#call_00_vY3TORIMLW0dUe9SvZN12031] |
| 实体重叠区间（完整） | **[20.99°, 77.12°]**（细分收敛值 20.9922° – 77.1175°） | [#call_00_27ZKTgGQ0izWws7BHBwb2154][#call_00_JTMi6dxxx0zwTTH7Qev28685][#call_00_haJwg0ijeFnu8i0TktIT3617][#call_00_DyZYyR2QYQmnJbqt95YJ1870][#call_00_NTrkElDQ4wHrvmuSfaUI7956][#call_00_yxI3BtaikOwvw9i9aBEl0040] |
| 最小净距（全程） | **0.0 m**（重叠段内为穿透） | [#call_00_27ZKTgGQ0izWws7BHBwb2154] |
| 重叠结束后残留净距（77.5°–90°） | **0.004249 m** | [#call_00_womYbCsgDmxPSAYaAlpr1964] |

**区间边界收敛验证**：
- 下界：以 20.9° 起点、0.1° 步长扫掠 → 首次接触 20.907°、无重叠 [#call_00_vY3TORIMLW0dUe9SvZN12031]；以 0.05° 步长扫 20.0°–90° → 重叠从 20.9922° 起 [#call_00_70iOOkHMunOnb1KMhQ6g1444]；以 0.01° 步长扫 0°–90° → 重叠从 20.9925° 起 [#call_00_JTMi6dxxx0zwTTH7Qev28685]。故下界 = 20.99°。
- 上界：77.115°–77.1175° 之间仍报重叠 [#call_00_NTrkElDQ4wHrvmuSfaUI7956]；77.1175° 起点起扫（0.01° 步长）报告 `overlap=None`，仅余接触 [#call_00_yxI3BtaikOwvw9i9aBEl0040]；77.5°–90° 完全无碰撞、净距 0.004249 m [#call_00_womYbCsgDmxPSAYaAlpr1964]。故上界 = 77.12°。

## 4. 状态 2 顶视中性图与隔离视觉定性核查

渲染：`views/state2_top.png`（中性配色顶视图，仅含地板/三墙/门扇/把手/椅子，并高亮椅子与门扇）[#call_00_WtmK6dMSnyboVLtGH0Y92296]

`visual_check` 三条定性断言全部 **agree** [#call_00_V1kxsqqC5qdEUCerjwHg6977]：
1. 椅子贴近左墙门洞、相对居中位置明显朝前（v=0 侧）偏移 —— agree；
2. 顶视图中开启的门扇/把手与椅子占地轮廓确实相交/相触 —— agree；
3. 椅子仍完全位于房间地板边界内，且长轴与左墙平行（朝向尺寸未变）—— agree。

对照主状态视图 `views/main_top.png`（椅子原位）另作三条定性核查，全部 **agree**，其中「门扇与椅子在视图中无接触/无重叠」与状态 1 的 `collision_free=True` 互相印证 [#call_01_aMvaJ97xBL8AqHTzBs7B0255][#call_00_TDZ2X64UeJxhKICYBOjO4771][#call_00_i44cwArX59C1O7NfeYz95197]。

## 5. 子进程导出复核

`state2`（地板+三墙+门扇+把手+椅子，共 7 个零件）导出 `state2_chair_u055_v095.glb`，独立重载验证 **passed=True**：watertight=True，boundary edges=0，non-manifold edges=0，duplicate faces=0，体积 9.508794 m³（差 0.000000），GLB +Y-up 且 elevation_invariance_ok=True [#call_00_SaSELTzxX2uwCtqaoSUh4811]。

## 6. 结论

| 状态 | 首次碰椅子角度 | 实体重叠完整区间 | 最小净距 |
|---|---|---|---|
| 状态 1（椅子原位，u=0.70 [#call_01_kHfnIl9bZlV07DRc2xOs4471]、v=1.62 [#call_01_kHfnIl9bZlV07DRc2xOs4471]） | 无 [#call_00_i44cwArX59C1O7NfeYz95197] | 无 [#call_00_i44cwArX59C1O7NfeYz95197] | 0.083528 m [#call_00_i44cwArX59C1O7NfeYz95197] |
| 状态 2（椅子中心 u=0.55 [#call_00_S663CUFp5xjjZAHMdaPM0490]、v=0.95 [#call_00_S663CUFp5xjjZAHMdaPM0490]） | 20.9° [#call_00_27ZKTgGQ0izWws7BHBwb2154] | [20.99°, 77.12°] [#call_00_JTMi6dxxx0zwTTH7Qev28685][#call_00_DyZYyR2QYQmnJbqt95YJ1870] | 0.0 m（重叠段），区间外 0.004249 m [#call_00_27ZKTgGQ0izWws7BHBwb2154][#call_00_womYbCsgDmxPSAYaAlpr1964] |

**物理解释**：门扇首次接触椅子（20.9° [#call_00_27ZKTgGQ0izWws7BHBwb2154]）后继续朝室内摆动，自 20.99° 起穿透椅子实体 [#call_00_JTMi6dxxx0zwTTH7Qev28685][#call_00_70iOOkHMunOnb1KMhQ6g1444]，直到超过 77.12° 才脱离椅子前缘恢复无碰撞 [#call_00_yxI3BtaikOwvw9i9aBEl0040]，其后的 77.5°–90.0° 段净距 0.004249 m [#call_00_womYbCsgDmxPSAYaAlpr1964]。状态 2 的椅子（u=0.55、v=0.95 [#call_00_S663CUFp5xjjZAHMdaPM0490]）比状态 1 的椅子（u=0.70、v=1.62 [#call_01_kHfnIl9bZlV07DRc2xOs4471]）更靠近左墙且更靠前，正好进入门扇绕铰链（pivot 世界坐标 [4.635, 1.025, 1.49] [#call_00_i44cwArX59C1O7NfeYz95197]）朝前摆动所扫过的路径；状态 1 的椅子位于铰链后侧、处于扫掠区之外，故全程无接触，最小净距 0.083528 m [#call_00_i44cwArX59C1O7NfeYz95197]。

## 假设说明
- 长度单位统一为米、角度为度；门洞阈值不扣除门套（`sill=0.000 m`、宽 1.00 m 为毛洞尺寸）[#call_01_obAVWJCNK3fl3KMguFtM8301]。
- 局部坐标系：`u` 自左墙内侧 (u=0) 指向右墙，`v` 自地板前边缘 (v=0) 指向后墙；up 为竖直向上（世界向量按工具输出为 (0,-1,0)，符号约定由工具给出）[#call_01_obAVWJCNK3fl3KMguFtM8301]。
- 扫掠均以门扇+把手为运动体、椅子为静态障碍，铰链轴由几何特征自动推导而非手工指定。
