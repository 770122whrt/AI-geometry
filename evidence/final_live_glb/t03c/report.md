# Model C 房间几何测量报告（Task 03 · 模型 C 部分）

## 0. 场景与坐标系基线
- 房间模型由空间组 `g1` 构成（enclosure_group_id = `g1`），共 18 个匿名单件，其中 `g1` 内为房间本体与门窗、家具；`g2`、`g3` 为与本次任务无关的其它模型组 [#call_00_f0d7mI6IPIUMcsy00bKE0164][#call_01_rAlQoTDNgeuKGkLr4sxn6989]。
- 局部坐标系已就绪：`up` 沿 +Y，`u` 为左墙内表面（u=0）指向右墙，`v` 为前侧开口地面边（v=0）指向后墙 [#call_01_rAlQoTDNgeuKGkLr4sxn6989]。
- **房间名称 / 编号 / 功能类别：unknown**（缺少元数据 `room_name_or_number`、`functional_category_metadata`）[#call_01_rAlQoTDNgeuKGkLr4sxn6989]。

---

## 1. 房间净尺寸、墙高与墙厚

### 1.1 净宽、净深、墙高
- 净宽（u 向，左墙内表面 → 右墙内表面）= **4.8000 m** [#call_01_rAlQoTDNgeuKGkLr4sxn6989][#call_02_Qbhsv5mn7qf1AA79tvFa0071]
- 净深（v 向，前开口边 → 后墙内表面）= **4.0000 m** [#call_01_rAlQoTDNgeuKGkLr4sxn6989]
- 墙高（地面 h=0 → 墙顶）= **3.0000 m**（左/右/后墙三面墙的立面跨度一致）[#call_00_sEetEDxh9B8Dqb6J23tc7687][#call_01_rAlQoTDNgeuKGkLr4sxn6989]
- 净宽独立复核：左墙 `p05` 与右墙 `p06` 关系为 separated，表面距离 = **4.800000 m**，两面墙平行（planar_angle = 0.0 deg）[#call_02_Qbhsv5mn7qf1AA79tvFa0071]。
- 净深相关复核：左墙 `p05` 与后墙 `p08` 为正交 face_contact（planar_angle = 90.0 deg，接触面积 0.599999 m²），表明后墙内表面与左墙内表面正交相接 [#call_01_2XpKCLT6Ne4IAih8lnkr7568]。

### 1.2 墙厚
| 墙体 | 板件 | OBB 尺寸（m） | 墙厚（m） |
|---|---|---|---|
| 左墙 | `p05` | (4.000, 3.000, 0.200) | **0.2000** [#call_00_sEetEDxh9B8Dqb6J23tc7687] |
| 后墙 | `p08` | (5.200, 3.000, 0.200) | **0.2000** [#call_00_sEetEDxh9B8Dqb6J23tc7687] |
| 右墙 | `p06` | (4.000, 3.000, 0.200) | **0.2000** [#call_00_sEetEDxh9B8Dqb6J23tc7687] |

三面墙厚度一致，均为 **0.2000 m**（即 200 mm）[#call_00_sEetEDxh9B8Dqb6J23tc7687]。左墙 `p05` 与后墙 `p08` 在墙角存在 0.599999 m² 的面接触，为墙体重叠搭接量，不影响净尺寸判定 [#call_01_2XpKCLT6Ne4IAih8lnkr7568]。

---

## 2. 门洞与窗洞开口尺寸（按墙体贯通开口，不扣门框/窗框）

### 2.1 门洞（宿主为左墙 `p05`，位于 u 等于零的内表面一侧）
- 贯通开口：**宽 1.000 m × 高 2.100 m**，门槛高度（sill）= **0.0000 m**，开口中心局部坐标 center_uv = **[0.0, 0.95]** [#call_01_lHCu7ydSfUlESCnpZzqa2343][#call_01_rAlQoTDNgeuKGkLr4sxn6989]。
- 左墙 `p05` 经开口检测仅识别出 **1 个**贯通开口，无其它开口 [#call_01_lHCu7ydSfUlESCnpZzqa2343]。
- 门框/门扇佐证（仅作核对，不参与开口宽高扣除）：门框立梃 `p04`、`p16` 立面跨度均为 **[0.0000, 2.1000] m**，门楣 `p09` 立面跨度为 **[2.0500, 2.1000] m**，门扇 `p12` 竖向跨度覆盖地面以上至门楣下方区域 [#call_02_20HyizHvrMOiPUc9s1uq5564]。开口高度 2.1000 m 与立梃高度一致，说明门洞为顶到门楣底的通高贯通洞口 [#call_01_lHCu7ydSfUlESCnpZzqa2343][#call_02_20HyizHvrMOiPUc9s1uq5564]。

### 2.2 窗洞（宿主为后墙 `p08`，位于房间后侧）
- 贯通开口：**宽 1.400 m × 高 1.400 m**，窗台高度（sill）= **0.9000 m**，开口中心局部坐标 center_uv = **[2.4, 4.0]** [#call_02_YF5naV1PnSxbBCnWYUzX3200][#call_01_rAlQoTDNgeuKGkLr4sxn6989]。
- 后墙 `p08` 经开口检测仅识别出 **1 个**贯通开口 [#call_02_YF5naV1PnSxbBCnWYUzX3200]。
- 右墙 `p06` 检测结果：无任何贯通开口/凹槽/凸销特征，即右墙为实墙 [#call_01_XQ2NdDzzTo8oaZEiJELt8769]。
- 窗框/玻璃佐证：窗框 `p01` 立面跨度为 **[0.9000, 2.3000] m**（外廓 1.400 m × 1.400 m），玻璃 `p14` 立面跨度为 **[0.9600, 2.2400] m**，两者均位于后墙内侧面处 [#call_02_20HyizHvrMOiPUc9s1uq5564]。窗洞 1.400 × 1.400 m 与窗框外廓一致，说明洞口为贯通全墙厚、不扣框的净开口 [#call_02_YF5naV1PnSxbBCnWYUzX3200][#call_02_20HyizHvrMOiPUc9s1uq5564]。

### 2.3 开口汇总
| 开口 | 宿主墙 | 宽（m） | 高（m） | 台高/门槛（m） | 出处 |
|---|---|---|---|---|---|
| 门洞 | 左墙 `p05` | 1.000 | 2.100 | 0.0000 | [#call_01_lHCu7ydSfUlESCnpZzqa2343] |
| 窗洞 | 后墙 `p08` | 1.400 | 1.400 | 0.9000 | [#call_02_YF5naV1PnSxbBCnWYUzX3200] |

---

## 3. 地板面积、椅子投影占地与剩余面积

### 3.1 地板顶面面积
- 地板 `p03`：OBB = (4.800, 4.000, 0.120) m，竖向范围 **[-0.1200, 0.0000] m**（顶面即 h=0 地面），局部 (u,v) 足迹 aabb = [0.0, 0.0, 4.8, 4.0]，**fp_area = 19.2000 m²** [#call_00_sEetEDxh9B8Dqb6J23tc7687][#call_01_rAlQoTDNgeuKGkLr4sxn6989]。
- 结论：**地板顶面面积 = 19.2000 m²**（等于净宽 × 净深，与净尺寸自洽）[#call_00_sEetEDxh9B8Dqb6J23tc7687]。

### 3.2 椅子垂直投影占地总面积
- 椅子 `p15`：OBB = (0.900, 0.500, 0.460) m，竖向范围 **[0.0000, 0.9000] m**，局部足迹 aabb = [0.47, 1.37, 0.93, 1.87]（u 向 0.900 m，v 向 0.500 m），**fp_area = 0.2300 m²** [#call_01_zemsB9GWq22GpEfCtTZW9324]。
- 与地板的水平投影重叠（fp_overlap）= **0.2300 m²**，且两者为 face_contact（椅子底面落在地面，接触面积 0.012100 m² 为四条椅腿总和），无实体相互穿插（inter_vol = 0）[#call_00_4yRgJWk50UnExkronZ8z7295]。
- 椅腿截面验证：h=0.005 m 处水平切片得 4 个外轮廓（四条椅腿），合计截面面积 **0.012100 m²** [#call_00_cWS9b85nEQpiqpSK2rYq3889]；h=0.500 m（座面/靠背区）处切片仅 2 个外轮廓 [#call_00_RIDi5ubhJelU5y7Z31xJ1599]。
- 由于椅腿、座面、靠背在竖向投影上互相包含/重叠，按"重叠部分只扣一次"的并集口径，椅子垂直投影占地总面积取其**外轮廓并集 = 0.900 m × 0.500 m = 0.2300 m²** [#call_01_zemsB9GWq22GpEfCtTZW9324]。
- 门扇 `p12` 与地板为 separated（表面距离 0.010000 m，与地面投影重叠 0.0352 m²），按题意**不扣除**门扇 [#call_02_YKye9vptnUMGyukh7ERk4462]。

### 3.3 扣除椅子占地后的地板剩余面积
- **剩余面积 = 19.2000 − 0.2300 = 18.969999 m²** [#call_00_sEetEDxh9B8Dqb6J23tc7687][#call_01_zemsB9GWq22GpEfCtTZW9324][#call_01_rAlQoTDNgeuKGkLr4sxn6989]
- 数值出处：地面积 19.2000 m² [#call_00_sEetEDxh9B8Dqb6J23tc7687]、椅子占地 0.2300 m² [#call_01_zemsB9GWq22GpEfCtTZW9324]，场景图解算直接给出 chair_fp = 0.23 m²、remaining_floor = **18.969999 m²** [#call_01_rAlQoTDNgeuKGkLr4sxn6989]。

---

## 4. 约束与一致性校核
| 校核项 | 结果 | 数值与阈值 | 出处 |
|---|---|---|---|
| 家具数量 | pass | 1 件 ≥ 1 | [#call_00_PKiRnAEwlWCFTXdUS6oc6846] |
| 足迹落在地板内 | pass | 最小内缩 0.47 m > 0.001 m | [#call_00_PKiRnAEwlWCFTXdUS6oc6846] |
| 门洞前净距 | fail（要求 1.0 m） | 最小门距 0.47 m < 1.0 m | [#call_00_PKiRnAEwlWCFTXdUS6oc6846] |
| 墙体穿插 | pass | 最大重叠 0.0 m³ ≤ 1e-07 | [#call_00_PKiRnAEwlWCFTXdUS6oc6846] |

补充：椅子到门扇 `p12` 表面距离 0.4700 m、到左墙 `p05` 0.4700 m、到门框 `p04` 0.4400 m [#call_01_zemsB9GWq22GpEfCtTZW9324]，即椅子距门洞边缘小于 1.0 m 是本任务中的既存布置事实（本题不要求移动家具）。

---

## 5. 渲染与隔离视觉定性核查
- 已渲染中性视角：顶视图 `views/main_top.png`（高亮椅子 `p15`）[#call_00_0OfdUI5ox7uyuEhJCngb9464] 与轴测图 `views/main_iso.png` [#call_01_drKxv5HbxLjO01IN7CrX9512]，渲染仅包含 `g1` 房间本体与门窗家具 14 个件。
- 顶视图视觉核查（全部 agree）[#call_00_N88Z9wWiPV8KmYP6Viqz9995]：
  - 地板为矩形板，左右向宽度大于前后向深度 —— **agree**；
  - 高亮椅子靠近左墙、相对房间足迹极小 —— **agree**；
  - 左墙有 1 个门洞、后墙有 1 个窗洞 —— **agree**。
- 轴测图视觉核查（全部 agree）[#call_01_vjeJj0LX6n4JKLP5kmcB1788]：
  - 左、后、右三面墙围合，前侧开放 —— **agree**；
  - 后墙在地面以上可见矩形窗洞 —— **agree**；
  - 左下侧近左墙处有椅子立于地面 —— **agree**。
- 视觉结论与确定性几何测量完全一致，无冲突。

## 6. 导出与子进程独立复验
- 导出 `model_c_room.glb`（`p03, p05, p06, p08, p15` 共 5 件）：passed = True，watertight = True，边界边 0，非流形边 0，重复面 0，体积 = **9.437164 m³**，体积偏差 **0.000000**，+Y 向上、高程不变性通过 [#call_00_RMq4SwLwHI9c1yLpOhj53250]。

## 7. 结果汇总（关键数值）
| 指标 | 数值 | 出处 |
|---|---|---|
| 房间净宽 | 4.8000 m | [#call_01_rAlQoTDNgeuKGkLr4sxn6989] |
| 房间净深 | 4.0000 m | [#call_01_rAlQoTDNgeuKGkLr4sxn6989] |
| 墙高 | 3.0000 m | [#call_00_sEetEDxh9B8Dqb6J23tc7687] |
| 墙厚（左/后/右） | 0.2000 m 各 | [#call_00_sEetEDxh9B8Dqb6J23tc7687] |
| 门洞开口（宽 × 高，贯通） | 1.000 m × 2.100 m，门槛 0.0000 m | [#call_01_lHCu7ydSfUlESCnpZzqa2343] |
| 窗洞开口（宽 × 高，贯通） | 1.400 m × 1.400 m，窗台 0.9000 m | [#call_02_YF5naV1PnSxbBCnWYUzX3200] |
| 地板顶面面积 | 19.2000 m² | [#call_00_sEetEDxh9B8Dqb6J23tc7687] |
| 椅子垂直投影占地总面积 | 0.2300 m² | [#call_01_zemsB9GWq22GpEfCtTZW9324] |
| 扣除椅子后剩余地板面积 | 18.969999 m² | [#call_01_rAlQoTDNgeuKGkLr4sxn6989] |

**未知项说明**：房间名称、编号、功能类别均标注为 unknown，缺失证据为元数据 `room_name_or_number` 与 `functional_category_metadata` [#call_01_rAlQoTDNgeuKGkLr4sxn6989]；`p11`、`p13`、`p17`、`p18` 属 `g2`/`g3` 其它模型组，与 Model C 房间无关，未纳入本次测量 [#call_00_f0d7mI6IPIUMcsy00bKE0164]。