# Task 02 · 模型 C（原始房间模型）椅子接触拓扑核查报告

## 0. 前置确认与坐标/参照

- 房间围护组 `enclosure_group_id = g1`，净空 4.8000 m × 4.0000 m × 3.0000 m，地板面积 19.199999 m² [#call_00_SHLe9ytJeT5FmyOtnlgE6413]。
- 房间语义名称 / 编号 / 功能类别：`unknown`（缺失证据：`room_name_or_number`、`functional_category_metadata`）[#call_00_SHLe9ytJeT5FmyOtnlgE6413]。
- 参与核查的构件（均属 g1）：地板 p03、左墙 p05、后墙 p08、右墙 p06、门扇 p12、椅子 p15 [#call_00_SHLe9ytJeT5FmyOtnlgE6413]。
- 椅子几何：OBB 0.9 × 0.5 × 0.46 m，高程 [0.0000, 0.9000] m，体积 0.025157 m³，水密 Y，单一连通分量 [#call_01_XmT4z84917l8BuBMUwJW5721]；其局部 (u,v) 足印中心 [0.7, 1.62] m，足印面积 0.2300 m² [#call_01_XmT4z84917l8BuBMUwJW5721]。

## 1 & 2. 椅子 vs 各构件的精确拓扑测量

所有数值均来自 `measure_relation`，判定口径严格区分：`solid_overlap`（实体重叠）> `face_contact`（面积 > 0 的面接触）> `edge_or_point_contact`（仅边/角接触）> `separated`。

| 对 | 物体组合 | 拓扑类型 | 最短表面距离 (m) | 面接触总面积 (m²) | 实体重叠体积 (m³) | 平面夹角 (deg) | 足印重叠 (m²) | 出处 |
|---|---|---|---|---|---|---|---|---|
| 1 | 椅子 p15 ↔ 地板 p03 | **face_contact** | 0.000000 | 0.012100 | 0.000000000 | 90.0 | 0.2300 | [#call_00_hrQ8AoCUnMMeYqknsgFV9834] |
| 2 | 椅子 p15 ↔ 门扇 p12 | **separated** | 0.469970 | 0.000000 | 0.000000000 | 25.0 | 0.0000 | [#call_01_DudYrMnCiftfMlXOZBfi3323] |
| 3 | 椅子 p15 ↔ 左墙 p05 | **separated** | 0.470000 | 0.000000 | 0.000000000 | 90.0 | 0.0000 | [#call_02_mJtZv9qlJjEQ4QZeUsx91619] |
| 4 | 椅子 p15 ↔ 后墙 p08 | **separated** | 2.130000 | 0.000000 | 0.000000000 | 0.0 | 0.0000 | [#call_03_x0b2twJhd9C3HbklXpc65425] |
| 5 | 椅子 p15 ↔ 右墙 p06 | **separated** | 3.870000 | 0.000000 | 0.000000000 | 90.0 | 0.0000 | [#call_04_JAAT7uVF8DFsSKYdwq6N0739] |

### 逐对结论

1. **椅子 ↔ 地板 p03：面接触（face_contact），非实体重叠。**
   最短表面距离 0.000000 m，面接触面积 0.012100 m²，接触平面夹角 90.0 deg，实体重叠体积 0.000000000 m³ [#call_00_hrQ8AoCUnMMeYqknsgFV9834]。即椅子腿底面与地板上表面**恰好相切贴合**，属于合法「放置在地板上」，不存在任何嵌入地板的穿透。接触面积 0.012100 m² 远小于椅子足印面积 0.2300 m² [#call_01_XmT4z84917l8BuBMUwJW5721]，说明只有若干椅脚底面积参与接触，符合家具腿式支撑的几何特征。
2. **椅子 ↔ 门扇 p12：分离。**
   最短表面距离 0.469970 m，面接触面积 0.000000 m²，实体重叠体积 0.000000000 m³，足印重叠 0.0000 m² [#call_01_DudYrMnCiftfMlXOZBfi3323]。椅子既未与门扇发生面接触，也未与门扇发生实体重叠；门扇相对椅子的平面夹角为 25.0 deg，表明门扇处于开启状态且与之明显分开 [#call_01_DudYrMnCiftfMlXOZBfi3323]。
3. **椅子 ↔ 左墙 p05：分离。**
   最短表面距离 0.470000 m，面接触面积 0.000000 m²，实体重叠体积 0.000000000 m³，足印重叠 0.0000 m² [#call_02_mJtZv9qlJjEQ4QZeUsx91619]。与椅子足印中心 u = 0.7 m [#call_01_XmT4z84917l8BuBMUwJW5721] 及 OBB 沿墙宽 0.9 m [#call_01_XmT4z84917l8BuBMUwJW5721] 所推得的间隙量级在几何上自洽。
4. **椅子 ↔ 后墙 p08：分离。**
   最短表面距离 2.130000 m，面接触面积 0.000000 m²，实体重叠体积 0.000000000 m³，足印重叠 0.0000 m² [#call_03_x0b2twJhd9C3HbklXpc65425]。椅子靠房间前部，与后墙间隙为三面墙中最大。
5. **椅子 ↔ 右墙 p06：分离。**
   最短表面距离 3.870000 m，面接触面积 0.000000 m²，实体重叠体积 0.000000000 m³，足印重叠 0.0000 m² [#call_04_JAAT7uVF8DFsSKYdwq6N0739]。椅子的局部 u = 0.7 m [#call_01_XmT4z84917l8BuBMUwJW5721] 位于房间左侧区域，与右墙间隙最大。

### 汇总判定
- **存在「面接触」的对：仅 1 对** —— 椅子 ↔ 地板 [#call_00_hrQ8AoCUnMMeYqknsgFV9834]。
- **存在「实体重叠」的对：0 对** —— 全部五对的 `inter_vol` 均为 0.000000000 m³ [#call_00_hrQ8AoCUnMMeYqknsgFV9834][#call_01_DudYrMnCiftfMlXOZBfi3323][#call_02_mJtZv9qlJjEQ4QZeUsx91619][#call_03_x0b2twJhd9C3HbklXpc65425][#call_04_JAAT7uVF8DFsSKYdwq6N0739]。
- **仅边/角接触的对：0 对** —— 除地板外其余四对的 `topology` 直接为 `separated` 且表面距离严格为正，未落在 `edge_or_point_contact`；地板对则为面积 > 0 的 `face_contact`，故不存在「只有边角、无面」的模糊情形 [#call_00_hrQ8AoCUnMMeYqknsgFV9834][#call_01_DudYrMnCiftfMlXOZBfi3323][#call_02_mJtZv9qlJjEQ4QZeUsx91619][#call_03_x0b2twJhd9C3HbklXpc65425][#call_04_JAAT7uVF8DFsSKYdwq6N0739]。
- **无穿墙、无与门扇干涉**：左墙、后墙、右墙的最小表面距离分别为 0.470000 m、2.130000 m、3.870000 m，门扇为 0.469970 m [#call_02_mJtZv9qlJjEQ4QZeUsx91619][#call_03_x0b2twJhd9C3HbklXpc65425][#call_04_JAAT7uVF8DFsSKYdwq6N0739][#call_01_DudYrMnCiftfMlXOZBfi3323]，全部严格为正，且五对实体重叠体积均为 0.000000000 m³。
- 因此按题设口径：椅子**未与门扇发生面接触**、**未与任何一面墙体发生面接触**，亦**未与任何构件发生实体重叠**；唯一的真实面接触为「椅子腿底 ↔ 地板上表面」，属预期且合法的放置接触 [#call_00_hrQ8AoCUnMMeYqknsgFV9834]。

## 3. 中性视角渲染与隔离视觉定性核查

- 已渲染中性软件视图（仅框架相关构件 p03、p05、p08、p06、p12、p15，并高亮椅子 p15）：
  - 轴测图 `views/main_iso.png` [#call_00_g35Dvtuuz4Rr2QBtPmLz0152]
  - 俯视图 `views/main_top.png` [#call_01_hVuvrMHXq3Oj4NV2VTZl8275]
- 隔离视觉定性核查结果（全部 `agree`，无 `disagree`，无需复核纠正）：
  - `views/main_iso.png`：椅子坐落于地板之上 / 椅子独立站立且不触及任何竖直墙面 / 椅子与门扇之间存在可见间隙 —— 三项均 `agree` [#call_00_mdVJn16tvXc4oPN4p4dF7628]。
  - `views/main_top.png`：椅子足印完全位于房间地板内部且不接触任何墙 / 椅子远离门扇开口区域 —— 两项均 `agree` [#call_01_Ro0bI13M0Bwun0Zyal3d0730]。
- 视觉核查为定性旁证，与上述确定性几何测量结论完全一致（确定性几何为唯一权威）。

## 4. 假设与说明

- 坐标框架：局部坐标 `u` 由左墙内表面（u=0）指向右墙，`v` 由开放前边缘（v=0）指向后墙，`up` 指向室内；SceneGraph 建立的组 `g1` 用于几何房间成员判定 [#call_00_SHLe9ytJeT5FmyOtnlgE6413]。
- 全部长度以米（SI）计，体积以 m³ 计，角度以 deg 计。
- 「面接触」判定依据工具返回 `topology=face_contact` 且 `contact_area > 0`；「实体重叠」判定依据 `topology=solid_overlap` 且 `inter_vol > 0`。本次五对中无任何一对满足实体重叠。
- 椅子被计为家具（SceneGraph 输出：Furniture enclosure by part p15 → g1）[#call_00_SHLe9ytJeT5FmyOtnlgE6413]。
- 本任务为只读测量与核查，未对 `main` 分支做任何变换或编辑，故无需 `fork_branch`；任务未要求提交修改后模型，故未调用 `export_verify_glb`。
- 房间名 / 编号 / 功能类别标注为 `unknown`，仅以匿名 part_id 与几何证据表述，不使用名称或材质推断。
