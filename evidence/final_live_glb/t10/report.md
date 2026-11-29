# Task 10 火箭—发射台对接（Model B，匿名编号）完整报告

> 全部数值均来自工具结构化输出，行内标注调用编号。原始模型 `main` 未被改动，所有编辑在独立分支 `dock` 上完成 [#call_02_N8K0jIzj2tIVR7gJfWpv5879]。

---

## 1. 纯几何识别（不依赖名称/材质/层级）

`list_parts` 显示场景含 18 个匿名零件，分属 g1/g2/g3 三个空间组 [#call_01_G1Cj4eP8vVQETaGJOB059782]。候选目标为 g3 的 p13、p18。

### 1.1 发射台 = **p18**
- 顶面内凹孔提取：`recessed_sockets=3`，top_h=0.6000 m，top_area=10.6319 m²，三孔均为 depth=0.430 m，尺寸 mrr 分别为 0.208×0.308 m、0.208×0.288 m、0.178×0.248 m —— 尺寸互不相同 ⇒ **非对称** [#call_00_udZR6wVwfroL1OHMn1t59328]。
- 无任何贯穿开口：`openings` 模式返回 no matching features [#call_01_Zo1hTap6ewAhmGX4yted8122]，故三孔为盲孔（内凹插孔）而非通孔。
- 板体几何：OBB=(3.6, 3.0, 0.6) m，高程 [0.0000, 0.6000] m，vol=6.407712 m³，watertight=True，up_faces=2 / down_faces=1 [#call_00_p16ATiKsEKaU8qpJjjH21941]。
- 反证排除：其下方相邻的 p17 为完美解析球（`sphere_match` 判定通过，R=1.000000 m，实测体积 4.184582 m³ 与理想值 4.18879 m³ 吻合）[#call_00_p16ATiKsEKaU8qpJjjH21941]；p11 为 2.5 m 立方块且 `recessed_sockets` 无匹配特征 [#call_01_6gm5hjoKnoKfhxsIraan6933]。二者均不具备「顶部多孔」特征，排除。

### 1.2 火箭 = **p13**
- 突出销钉提取：`protruding_pins=3`，bearing_h=1.5000 m（承托面高度），pivot=[0.65, 1.5, -0.25]；三销 mrr 分别 0.200×0.300 m、0.200×0.280 m、0.170×0.240 m，len=0.400 m，面积 0.0600/0.0560/0.0408 m² —— 尺寸互不相同 ⇒ **非对称** [#call_02_ejEV4gKRpUjfTLVdire47367]。
- 体几何：OBB=(4.4, 2.0222, 1.9929) m，高程 [1.1000, 5.5000] m，vol=5.794340 m³，watertight=True，down_faces=2（承托面朝下伸出销钉）[#call_00_p16ATiKsEKaU8qpJjjH21941]。

**语义标注**：p13 → `rocket`（高置信）[#call_00_lITxYm7cLuzuxD9706fa4178]；p18 → `launchpad`（高置信）[#call_01_3eQm3QjX2OhMml6Gfpwr5804]。

---

## 2. 多项式时间锚点剪枝配准（唯一对应）

`solve_rigid_registration(p13 → p18)`：

| 项目 | 数值 | 出处 |
|---|---|---|
| feasible | True | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 算法 | polynomial_anchor_pruning | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 剪枝统计 | valid=1, anchor_pairs=4, dist_pruned=1, prop_rejected=2, evaluated=1 | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 有效解个数 | 1（唯一） | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 旋转参考轴 | [-0.0, 1.0, -0.0]（up 轴） | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 基点/枢轴 | [0.65, 1.5, -0.25] m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 偏航角 | 40.000001 ° | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 水平平移向量 | [-0.65, 0.0, 0.25] m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 水平平移距离 | 0.696419 m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 安全抬升 | 0.0 m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| 垂直下降距离 | 0.9 m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| centroid_rms | 0.0 m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |

**唯一对应关系**（销→孔）：

| 销 | 孔 | 径向间隙 | 孔底间隙 | 出处 |
|---|---|---|---|---|
| pin_1 | socket_1 | 0.004 m | 0.03 m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| pin_2 | socket_2 | 0.004 m | 0.03 m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |
| pin_3 | socket_3 | 0.004 m | 0.03 m | [#call_00_kkKBGDdoJavz0OFX65hE3445] |

汇总：min_radial_clr=0.004 m，min_tip_bottom_clr=0.03 m，docked_inter_vol=0.0 m³ [#call_00_kkKBGDdoJavz0OFX65hE3445]。

---

## 3. 两阶段对接（发射台固定不动、火箭不缩放不变形）

### Phase 1 — 发射台上方水平对准
`transform_parts` 仅对 p13 施加绕 up 轴 40.000001° 旋转（枢轴 [0.65, 1.5, -0.25] m）+ 世界平移 [-0.65, 0.0, 0.25] m，**不施加下降**：p13 质心变为 [0.001675, 2.927624, 0.002129]，vol_diff=0.000000000，edge_diff=0.000000000（刚体不变）[#call_00_GCvxlzrFpQyQj0Piud9f5606]。

高空零碰撞验证 `measure_relation(p13, p18)`：**topology=separated**，surf_dist=0.500016 m，inter_vol=0.000000000 m³，contact_area=0.000000 m²，V_in=0.000000 m³ [#call_00_wCYJbZVzEhKLtgMCZmgQ9040]。⇒ Phase 1 已达到精确水平对准且空中无接触。

（注：该次测量的 planar_angle 为 90 deg，即 up 轴与另一体表面法向的夹角，反映火箭轴线垂直于发射台顶面，无歪斜 [#call_00_wCYJbZVzEhKLtgMCZmgQ9040]。）

### Phase 2 — 垂直下降对接
调用 `sweep_collision`：mode='translate'，direction=[0,-1,0]，下降距离 0.9 m、采样 180 步（181 个采样位）、apply_final_pose=True [#call_00_QUP6JTIAmFm6I0fZGbPN3986]。

| 检查项 | 结果 | 出处 |
|---|---|---|
| 全程连续步进碰撞 | collision_free=True | [#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 最大穿插体积（全程） | 0.000000000 m³（0 穿插） | [#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 最小表面距离 | 0.0 m（终态贴面） | [#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 终态承托面贴合间隙 bearing_gap | 0.000000 m ≤ 1 mm ✔ | [#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 刚体体积不变性 | p13 vol_diff=0.0 | [#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 刚体边长不变性 | p13 edge_diff=0.0 | [#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 终态位姿已应用 | applied=True | [#call_00_QUP6JTIAmFm6I0fZGbPN3986] |

终态 `measure_relation(p13, p18)`：topology=**face_contact**，surf_dist=0.000000 m，inter_vol=0.000000000 m³（实体零穿入），contact_area=1.283524 m²，V_in=0.000000 m³ [#call_00_QKe6z3TqY6DEz9PnGRZM0748]。终态 p13 高程 [0.2000, 4.6000] m，仍 watertight、comp=1、vol=5.794340 m³ [#call_01_hZ6WVmcCSEC4AmMieqqw0007]。

### 孔中段高度切片复核
孔深 0.430 m、孔底约 h=0.170 m [#call_00_udZR6wVwfroL1OHMn1t59328]，故在孔中段多点复核：

| 切片高度 | p13 截面 | p18 截面 | 包含判定 | 最小边缘间隙 | 实体重叠 | 出处 |
|---|---|---|---|---|---|---|
| 0.250 m | area=0.156800 m², outers=3, holes=0 | area=10.631888 m², outers=1, holes=3 | all_contained=True | 0.004 m | 0.000000 m² | [#call_01_xdv5bnKdF9huGJ6PdZg56009] |
| 0.385 m | area=0.156800 m², outers=3, holes=0 | area=10.631888 m², outers=1, holes=3 | all_contained=True | 0.004 m | 0.000000 m² | [#call_00_KMTwpVO9ucNp1G0vpDQw1173] |
| 0.500 m | area=0.156800 m², outers=3, holes=0 | area=10.631888 m², outers=1, holes=3 | all_contained=True | 0.004 m | 0.000000 m² | [#call_01_HoKBHKBAICE6nfsYIWNy0743] |

首轮 0.385 m 切片亦得同一结论（all_contained=True，min_edge_clearance=0.004 m，solid_overlap=0.000000 m²）[#call_00_Z6vT1kxuXEtkmg1b90os6702]。四个高度一致证明：3 个销截面（outers=3）**全部严格落在**发射台 3 个孔洞（holes=3）内部，最小径向/边缘间隙 0.004 m（与配准解一致），实体重叠恒为 0。

---

## 4. GLB 导出与独立子进程重读检验

| 文件 | 零件数 | passed | 水密 wt | 边界边 | 非流形边 | 重复面 | 体积（重读） | 体积差 | 出处 |
|---|---|---|---|---|---|---|---|---|---|
| `rocket_docked.glb` | 1 | True | True | 0 | 0 | 0 | 5.794340 m³ | 0.000000 | [#call_00_lqu0eCsnoItLSJHs9xZN2111] |
| `rocket_launchpad_docked.glb` | 2 | True | True | 0 | 0 | 0 | 12.202052 m³ | 0.000000 | [#call_01_f0n5c8lC9S28Bz44huNw8166] |

两者均标注 GLB +Y-up 且 elevation_invariance_ok=True。合体体积 12.202052 m³ 等于火箭 5.794340 m³ 加发射台 6.407712 m³（二者零体积重叠，相互独立可加）[#call_01_f0n5c8lC9S28Bz44huNw8166][#call_00_p16ATiKsEKaU8qpJjjH21941]。

---

## 5. 视觉闭环（隔离定性核查）

| 视图 | 渲染 | 视觉核查结论 |
|---|---|---|
| 侧视 `views/dock_side.png` | side 视图 [#call_00_kYGc1iIU1mjwu7liVu3T0914] | 3 条断言（承托面贴合、无歪斜、发射台未被移动）**全部 agree** [#call_00_JOsNfBGWkRqEHF12WWLG1820] |
| 孔中段剖面 `views/dock_slice.png` | slice [#call_00_AtMawMFkcqKz0rCVGTCe6241] | 3 销可见 agree；「销外有孔轮廓与环隙」**disagree**；无穿出 agree [#call_01_KkhTA1t4eleBALciD5wX9615] |
| 合体轴测 `views/dock_iso.png` | iso 视图 [#call_00_r0971ibettn8GDODAjXx7931] | 火箭立于台上、居中且基座被台面外扩 support —— **全部 agree** [#call_01_7hKzSyi9f5dvc3nqQB0m8893] |
| 强化剖面 `views/dock_slice_2.png` | slice 高亮双体 [#call_00_IvR3Lm4Hgn3ZBCYOopwJ1614] | 「三销在各自孔内且有环隙」仍 **disagree**（同上渲染分辨率限制）；「三销非对称布置」agree [#call_00_kx5QSvaLSG8Ir6IvUV7l9692] |

### 对 disagree 的说明（确定性几何为最终权威）
视觉模型的两次 disagree 均针对「销外可见孔轮廓与环状间隙」，而非针对「销落孔内 / 无穿出 / 无接触」。原因明确：设计径向间隙仅 **0.004 m** [#call_00_kkKBGDdoJavz0OFX65hE3445]，在栅格化 PNG 中不足以形成可辨识的环状像素带；且 slice 渲染只着色截面实体，不绘制孔壁轮廓线。

该定性主张已由三条相互独立的确定性几何证据一致证实：
1. 配准阶段 min_radial_clr 为 0.004 m，docked_inter_vol 为 0.0 m³ [#call_00_kkKBGDdoJavz0OFX65hE3445]；
2. 四个高度（0.250 / 0.385 / 0.500 m 及首轮 0.385 m）切片均为 `holes=3` + `inside_b_holes: all_contained=True` + `min_edge_clearance=0.004 m` + `solid_overlap=0.000000 m²` [#call_01_xdv5bnKdF9huGJ6PdZg56009][#call_00_KMTwpVO9ucNp1G0vpDQw1173][#call_01_HoKBHKBAICE6nfsYIWNy0743][#call_00_Z6vT1kxuXEtkmg1b90os6702]；
3. 终态 `measure_relation` 为 face_contact、inter_vol 为 0.000000000 m³、V_in 为 0.000000 m³ [#call_00_QKe6z3TqY6DEz9PnGRZM0748]。

结论：视觉 disagree 属**渲染可辨识度限制**，不构成几何反证；几何判定（销全部落孔、留径向间隙、零穿入）成立。

---

## 6. 结论汇总

| 要求 | 结论 | 关键数值 |
|---|---|---|
| 识别发射台（顶部 3 非对称内凹孔） | 成立，p18 | sockets=3，depth=0.430 m [#call_00_udZR6wVwfroL1OHMn1t59328] |
| 识别火箭（承托面下 3 非对称插脚） | 成立，p13 | pins=3，len=0.400 m，bearing_h=1.5000 m [#call_02_ejEV4gKRpUjfTLVdire47367] |
| 唯一配准 | valid=1（唯一解） | yaw=40.000001°[#call_00_kkKBGDdoJavz0OFX65hE3445] |
| Phase 1 高空零碰撞 | separated | inter_vol=0.000000000 m³[#call_00_wCYJbZVzEhKLtgMCZmgQ9040] |
| Phase 2 全程 0 穿插 | collision_free=True | max_inter_vol=0.000000000 m³[#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 终态贴合间隙 ≤ 1 mm | 满足 | 0.000000 m[#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 实体零穿入 | 满足 | inter_vol=0.000000000 m³[#call_00_QKe6z3TqY6DEz9PnGRZM0748] |
| 刚体体积/边长不变 | 满足 | vol_diff=0.0, edge_diff=0.0[#call_00_QUP6JTIAmFm6I0fZGbPN3986] |
| 三销落入三孔 | 满足 | all_contained=True, 间隙 0.004 m[#call_00_KMTwpVO9ucNp1G0vpDQw1173] |
| 单火箭 GLB | passed=True | vol=5.794340 m³[#call_00_lqu0eCsnoItLSJHs9xZN2111] |
| 合体 GLB | passed=True | vol=12.202052 m³[#call_01_f0n5c8lC9S28Bz44huNw8166] |

**未提供/未知项**：本模型无房间外壳，故不涉及房间名称、编号、功能类别等元数据，均记为 unknown；发射台与火箭的语义名称系由几何特征（内凹孔/突出销、非对称性）证据推定。