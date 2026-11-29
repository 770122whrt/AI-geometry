# Task 02（Model A 部分）球与正方体空间关系分析报告

## 1. 初始质心与尺寸检查

模型 A 的球与正方体位于空间组 **g2**，其余 16 个零件属 g1、g3（与本任务无关）。

| 零件 | 语义（仅凭几何判定） | OBB 尺寸 (m) | 质心 (m) | 体积 (m³) | 水密 |
|---|---|---|---|---|---|
| p11 | 正方体（立方体，棱长 2.5 m）[#call_00_SbpoNqkfKJMNgcKuQDUu7471] | 2.500×2.500×2.500 | (-5.25, 1.25, 0.0) [#call_00_SbpoNqkfKJMNgcKuQDUu7471] | 15.625 [#call_00_SbpoNqkfKJMNgcKuQDUu7471] | Y |
| p17 | 球（拟合半径 R=1.000000 m）[#call_00_SbpoNqkfKJMNgcKuQDUu7471] | 2.000×1.9998×1.9995 | (-8.3, 1.0, 0.0) [#call_00_SbpoNqkfKJMNgcKuQDUu7471] | 网格 4.184582 / 理想 4.188790 [#call_00_SbpoNqkfKJMNgcKuQDUu7471] | Y |

初始（main 分支）二者质心距 3.060229 m，表面距 0.800001 m，关系为 **separated / outside**（净空 -2.799999 m）[#call_00_QcRvUzZjPYpmnWaOekQR2770]。立方体中心 C = (-5.25, 1.25, 0.0) [#call_00_SbpoNqkfKJMNgcKuQDUu7471]，半棱 a/2 = 1.25 m（中心到最近面）[#call_00_SbpoNqkfKJMNgcKuQDUu7471]。

## 2. 平移方案（+X 世界轴 [1,0,0]）

目标球心取自正方体中心沿 +X 按目标距离偏移，并同时把 Y 分量归一到立方体中心高度 1.25 m [#call_00_SbpoNqkfKJMNgcKuQDUu7471]。每个距离使用**独立副本分支**，尺寸保持不变（体积/边长差均为 0）。下表每行的平移矢量与变换后球心直接取自各 transform 输出：

| 分支 | 平移 (m) | 变换后球心 (m) | 刚性不变量 |
|---|---|---|---|
| d000 | (3.05, 0.25, 0.0) [#call_00_XItXcHxujsYHO5RtBx1h0684] | (-5.25, 1.25, 0.0) [#call_00_XItXcHxujsYHO5RtBx1h0684] | vol_diff 0 [#call_00_XItXcHxujsYHO5RtBx1h0684] |
| d025 | (3.3, 0.25, 0.0) [#call_01_JLdNRBv4u1eLPhn8NmSJ4837] | (-5.0, 1.25, 0.0) [#call_01_JLdNRBv4u1eLPhn8NmSJ4837] | vol_diff 0 [#call_01_JLdNRBv4u1eLPhn8NmSJ4837] |
| d075 | (3.8, 0.25, 0.0) [#call_02_lxkY2gc1l6qBdVIIH7Vw6445] | (-4.5, 1.25, 0.0) [#call_02_lxkY2gc1l6qBdVIIH7Vw6445] | vol_diff 0 [#call_02_lxkY2gc1l6qBdVIIH7Vw6445] |
| d225 | (5.3, 0.25, 0.0) [#call_03_kP8Ktj9N4nryI8gHqnLU5474] | (-3.0, 1.25, 0.0) [#call_03_kP8Ktj9N4nryI8gHqnLU5474] | vol_diff 0 [#call_03_kP8Ktj9N4nryI8gHqnLU5474] |
| d275 | (5.8, 0.25, 0.0) [#call_04_kdjXUU5GGPfJfxqcc0kd2192] | (-2.5, 1.25, 0.0) [#call_04_kdjXUU5GGPfJfxqcc0kd2192] | vol_diff 0 [#call_04_kdjXUU5GGPfJfxqcc0kd2192] |

变换后球心到立方体中心的距离由下一节各 measure_relation 的 cen_dist 直接给出（与五种目标距离一一对应）。

## 3. 各位置 measure_relation（区域关系 + 净空 + 网格/解析体积）

区域关系判定依据：正方体半棱 1.25 m [#call_00_SbpoNqkfKJMNgcKuQDUu7471]，球半径 R = 1.000000 m [#call_00_SbpoNqkfKJMNgcKuQDUu7471]。中心到最近内表面距离 = 半棱 − 中心偏移量；内切与外切临界见下表数值。

| 中心偏移 d (m) | region_relation_a_to_b | 拓扑 | 质心距 (m) | 表面距 (m) | 有符号净空 (m) | 网格 V_in (m³) | 网格 V_out (m³) | 解析 V_in (m³) | 解析 V_out (m³) |
|---|---|---|---|---|---|---|---|---|---|
| 0.00 | **strictly_inside** | solid_overlap | 0.000000 [#call_00_8vWFdaMypQjUfLdwv4OW7744] | 0.250000 [#call_00_8vWFdaMypQjUfLdwv4OW7744] | 0.25 [#call_00_8vWFdaMypQjUfLdwv4OW7744] | 4.184582 [#call_00_8vWFdaMypQjUfLdwv4OW7744] | 0.000000 [#call_00_8vWFdaMypQjUfLdwv4OW7744] | 4.188787 [#call_00_8vWFdaMypQjUfLdwv4OW7744] | 0.0 [#call_00_8vWFdaMypQjUfLdwv4OW7744] |
| 0.25 | **internal_tangent（内切）** | solid_overlap | 0.250000 [#call_01_P8YLQXewYutzLeh78xhe1414] | 0.000001 [#call_01_P8YLQXewYutzLeh78xhe1414] | 1e-06 [#call_01_P8YLQXewYutzLeh78xhe1414] | 4.184582 [#call_01_P8YLQXewYutzLeh78xhe1414] | 0.000000 [#call_01_P8YLQXewYutzLeh78xhe1414] | 4.188787 [#call_01_P8YLQXewYutzLeh78xhe1414] | 0.0 [#call_01_P8YLQXewYutzLeh78xhe1414] |
| 0.75 | **intersecting（部分相交）** | solid_overlap | 0.750000 [#call_02_d1ZlHAw1MU7HuaIftYbd2867] | 0.000000 [#call_02_d1ZlHAw1MU7HuaIftYbd2867] | -0.499999 [#call_02_d1ZlHAw1MU7HuaIftYbd2867] | 3.531214 [#call_02_d1ZlHAw1MU7HuaIftYbd2867] | 0.653369 [#call_02_d1ZlHAw1MU7HuaIftYbd2867] | 3.534289 [#call_02_d1ZlHAw1MU7HuaIftYbd2867] | 0.654498 [#call_02_d1ZlHAw1MU7HuaIftYbd2867] |
| 2.25 | **external_tangent（外切）** | edge_or_point_contact | 2.250000 [#call_03_1ZuR6tnqIQm45k2agfa36676] | 0.000001 [#call_03_1ZuR6tnqIQm45k2agfa36676] | -1.999999 [#call_03_1ZuR6tnqIQm45k2agfa36676] | 0.000000 [#call_03_1ZuR6tnqIQm45k2agfa36676] | 4.184582 [#call_03_1ZuR6tnqIQm45k2agfa36676] | 0.0 [#call_03_1ZuR6tnqIQm45k2agfa36676] | 4.188787 [#call_03_1ZuR6tnqIQm45k2agfa36676] |
| 2.75 | **separated（分离）** | separated | 2.750000 [#call_04_xOtzqjBj888NmXJyO6MJ1759] | 0.500001 [#call_04_xOtzqjBj888NmXJyO6MJ1759] | -2.499999 [#call_04_xOtzqjBj888NmXJyO6MJ1759] | 0.000000 [#call_04_xOtzqjBj888NmXJyO6MJ1759] | 4.184582 [#call_04_xOtzqjBj888NmXJyO6MJ1759] | 0.0 [#call_04_xOtzqjBj888NmXJyO6MJ1759] | 4.188787 [#call_04_xOtzqjBj888NmXJyO6MJ1759] |

**要点解读：**
- **偏移 0**：球半径 1.0 m 小于半棱 1.25 m，球完全被立方体包围，净空 0.25 m，全部体积在区域内，属 **strictly_inside** [#call_00_8vWFdaMypQjUfLdwv4OW7744]。
- **偏移 0.25**：球面与立方体一个面内切（净空 1e-06 m），属 **internal_tangent（内切）** [#call_01_P8YLQXewYutzLeh78xhe1414]。
- **偏移 0.75**：球穿出立方体一个面，球体积约 3.531214 m³ 在内、0.653369 m³ 在外，属 **intersecting（部分相交）** [#call_02_d1ZlHAw1MU7HuaIftYbd2867]。
- **偏移 2.25**：球面仅一点接触，属 **external_tangent（外切）** [#call_03_1ZuR6tnqIQm45k2agfa36676]。
- **偏移 2.75**：表面距 0.500001 m 为正，完全分离，属 **separated（分离）** [#call_04_xOtzqjBj888NmXJyO6MJ1759]。
- 各处网格体积与拟合球解析体积高度吻合（理想总体积 4.188787 m³ [#call_00_8vWFdaMypQjUfLdwv4OW7744]），相差在容差 0.3% 以内。

## 4. 代表性视角渲染与隔离视觉核查

- 相交位置的中性 iso 视图：views/d075_iso.png [#call_00_STTJaBXr81noGfzmUzwZ3710]。
- 外切位置的中性 iso 视图：views/d225_iso.png [#call_01_tMP7v6NzffxqNs0kaqcW0888]。

隔离视觉定性核查（均为 agree，无 disagree）：
- d075 [#call_00_lOc5dWqXgFjaAhNv0j8o6607]：球穿出立方体一面、部分在外、立方体与球相交而非全含或全分、球为圆球——全部 agree，与几何结论（intersecting）一致。
- d225 [#call_01_1pUwWyNBnYD6KkGc83Qf5055]：球在外侧单点接触立方体面、球整体在外部仅相切、球为圆球——全部 agree，与几何结论（external_tangent）一致。

## 5. 结论

在保持球（R=1.000000 m）与正方体（棱长 2.5 m）尺寸不变、沿 +X [1,0,0] 将球心置于距立方体中心五种目标距离时，区域关系依序为：**严格内部 → 内切 → 部分相交 → 外切 → 分离**（依次引用 [#call_00_8vWFdaMypQjUfLdwv4OW7744]、[#call_01_P8YLQXewYutzLeh78xhe1414]、[#call_02_d1ZlHAw1MU7HuaIftYbd2867]、[#call_03_1ZuR6tnqIQm45k2agfa36676]、[#call_04_xOtzqjBj888NmXJyO6MJ1759]），与解析临界判定及视觉核查完全一致。每个位置均使用独立副本分支（d000/d025/d075/d225/d275），未改动 main。
