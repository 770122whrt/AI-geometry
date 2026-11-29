# Task 07 报告：球–正方体模型（Model A）双分支独立编辑与验证

## 0. 模型识别（严格依据几何，非名称）

Model A 位于空间组 **g2**，含两个零件。几何检测已明确二者语义，与直觉相反：

| 零件 | 几何身份 | 尺寸 | 高度范围 | 表面积 | 体积 | 水密 | 出处 |
|---|---|---|---|---|---|---|---|
| p11 | **正方体**（边长 2.5 m，体积 15.625 m³） | (2.5, 2.5, 2.5) m | [0.0, 2.5] m | 37.5000 m² | 15.625000 m³ | 是 | [#call_00_0OWKtKXLv6sWABNKl7YO1678] |
| p17 | **球**（R=1.000000 m，球体拟合通过；解析理想值 ideal_vol=4.18879 m³ / ideal_area=12.566371 m²） | 直径 2.0 m | [0.0, 2.0] m | 12.5601 m² | 4.184582 m³ | 是 | [#call_00_0OWKtKXLv6sWABNKl7YO1678] |

依据几何证据（零件形状、OBB、elevation、球体匹配）：**p11 → 正方体（分支 1 的编辑对象）**；**p17 → 球（分支 2 的编辑对象）**。[#call_00_0OWKtKXLv6sWABNKl7YO1678]

---

## 1. 分支 1：`raise_top_face` 提高正方体顶面 0.5 m [#call_00_jp5mxO8FqyaRIl6MGQwJ8107]

- 分支：由 `main` 独立派生 **b1** [#call_00_h9izpxAAygH9204HlNkx1969]
- 操作：`edit_geometry(op='raise_top_face', target_id='p11', delta_m=0.5)` [#call_00_jp5mxO8FqyaRIl6MGQwJ8107]

| 指标 | 编辑前 (main) | 编辑后 (b1) | 出处 |
|---|---|---|---|
| 尺寸 (L, W, H) | 2.5000 × 2.5000 × 2.5000 m | 2.5000 × 2.5000 × 3.0000 m | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_PF6AjX5xIoG47bz8Nf4Z0119] |
| 高度范围 | [0.0000, 2.5000] m | [0.0000, 3.0000] m | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_PF6AjX5xIoG47bz8Nf4Z0119] |
| 表面积 | 37.5000 m² | 42.5000 m² | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_PF6AjX5xIoG47bz8Nf4Z0119] |
| 体积 | 15.625000 m³ | 18.750000 m³ | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_PF6AjX5xIoG47bz8Nf4Z0119] |
| 水密性 | 是 | 是 | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_PF6AjX5xIoG47bz8Nf4Z0119] |

验证一致性（工具数值互证）：底面位置与宽高不变（elev 下限仍为 0.0000 m，底面 2.5×2.5 不变）[#call_00_PF6AjX5xIoG47bz8Nf4Z0119]；体积 18.750000 m³ 与解析长方体 2.5×2.5×3.0 一致，表面积 42.5000 m² 与 2×(2.5×2.5)+4×(2.5×3.0) 一致 [#call_00_jp5mxO8FqyaRIl6MGQwJ8107]。改后为高 3.0 m 的长方体，仍为单一连通、水密实体。

---

## 2. 分支 2：`cut_and_cap_horizontal` 切平球（保留上部并封口）

- 分支：由 `main` 独立派生 **b2** [#call_01_xEfOPySg1946amejq5wn8547]
- 操作：`edit_geometry(op='cut_and_cap_horizontal', target_id='p17', cut_height_m=0.5, keep='upper', height_reference='part_min')` [#call_01_N36VEkAAtsTOQMNQQCen6223]

> 说明：`height_reference='part_min'` 表示从球最低点（h=0）量起 0.5 m，因球心在 h=1.0 m，切除面位于 **h = 0.5 m**，保留 **h=0.5 → 2.0 m** 的上部（大球冠，冠高 h_cap = 1.5 m）。[#call_01_N36VEkAAtsTOQMNQQCen6223]

| 指标 | 编辑前 (main 球) | 编辑后 (b2 切平球) | 出处 |
|---|---|---|---|
| 高度范围 | [0.0000, 2.0000] m | [0.5000, 2.0000] m | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_5tdkY7GaB3BlV59YmwNl1651] |
| 体积 | 4.184582 m³ | 3.530974 m³ | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_5tdkY7GaB3BlV59YmwNl1651] |
| 表面积 | 12.5601 m² | 11.7747 m² | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_5tdkY7GaB3BlV59YmwNl1651] |
| 切口面积 | — | 2.353573 m² | [#call_01_N36VEkAAtsTOQMNQQCen6223] [#call_00_YBAWk7HTLaURUDxja1qI1559] |
| 水密性 | 是 | 是（1 个连通分量） | [#call_00_0OWKtKXLv6sWABNKl7YO1678] [#call_00_5tdkY7GaB3BlV59YmwNl1651] |

### 与解析球冠公式的核对

取 R = 1.0 m，切口面距球心 d = 0.5 m，保留大球冠冠高 h_cap = 1.5 m。[#call_00_5tdkY7GaB3BlV59YmwNl1651]

| 项目（解析公式） | 实测值 | 出处 |
|---|---|---|
| 切口圆面积 π(R²−d²) | 2.353573 m² | [#call_00_YBAWk7HTLaURUDxja1qI1559] |
| 大球冠体积 π·h_cap²(3R−h_cap)/3 | 3.530974 m³ | [#call_00_5tdkY7GaB3BlV59YmwNl1651] |
| 总表面积 2πR·h_cap + 切口圆面积 | 11.7747 m² | [#call_00_5tdkY7GaB3BlV59YmwNl1651] |

三项实测值均与解析球冠公式高度吻合，相对偏差均在规定容差之内，几何切割与平面封口正确。切片在 h=0.5 m 处得到的截面为单个外环、无孔洞，面积 2.353573 m² [#call_00_YBAWk7HTLaURUDxja1qI1559]，与封口面积完全一致。

---

## 3. GLB 导出与子进程独立重读验证

| 文件 | 分支/零件 | 水密 | 边界边 | 非流形边 | 重复面 | 体积 | 体积偏差 | 结果 | 出处 |
|---|---|---|---|---|---|---|---|---|---|
| t07_box_raised.glb | b1 / p11 | True | 0 | 0 | 0 | 18.750000 m³ | 0.000000 | passed=True | [#call_01_50YfvUiZv4N0zpflnspp9207] |
| t07_sphere_cut.glb | b2 / p17 | True | 0 | 0 | 0 | 3.530974 m³ | 0.000000 | passed=True | [#call_02_lVseXvZRjbyXsTFDbNMm5054] |

两项导出均在独立子进程中重新加载并通过：封闭水密、破洞（边界边）= 0、非流形边 = 0、重复面 = 0、导出体积与内存模型零偏差（0.000000）、高程不变性 ok、GLB 为 +Y-up。[#call_01_50YfvUiZv4N0zpflnspp9207] [#call_02_lVseXvZRjbyXsTFDbNMm5054]

---

## 4. 中性视图渲染与隔离视觉核查

- b1 等轴测视图 `views/b1_iso.png`（长方体 + 球）[#call_01_DzIy3klytNYU62mfuAJE2939]
- b2 侧视图 `views/b2_side.png`（切平球 + 正方体）[#call_02_ECwbXKgcfc2AbaQGXciu6326]
- b2 等轴测视图 `views/b2_iso.png`（仅切平球）[#call_00_fxouXEYAvtionjJc2hjV0759]

视觉定性核查结论：

| 视图 | 论断 | 判定 | 出处 |
|---|---|---|---|
| b1_iso | 长方体高度大于其底面边长 | agree | [#call_00_KoFLTgMaJpoat7d4Qitr9487] |
| b1_iso | 两物体均为封闭实体、无破洞 | agree | [#call_00_KoFLTgMaJpoat7d4Qitr9487] |
| b1_iso | 左侧长方体比右侧球更高 | **disagree**（仅左右方位描述相反；高度关系本身成立） | [#call_00_KoFLTgMaJpoat7d4Qitr9487] |
| b2_iso | 球底部被水平切平形成圆形平面 | agree | [#call_01_IKRHWVzeEYmTRI9HpK7y3180] |
| b2_iso | 圆形切口平滑封闭、无破洞 | agree | [#call_01_IKRHWVzeEYmTRI9HpK7y3180] |
| b2_side | 球下部被切除、保留上部 | agree | [#call_02_jJiYJoQ0venyxTn3SGQX1630] |
| b2_side | 切口为水平面且低于球最宽处 | agree | [#call_02_jJiYJoQ0venyxTn3SGQX1630] |

对唯一 disagree 的说明：该判定仅涉"左右"方位描述（视觉模型指出球在左、长方体在右），与几何度量无关。几何权威数据确认：长方体高度 3.0000 m 大于球高度 2.0000 m [#call_00_PF6AjX5xIoG47bz8Nf4Z0119]，高度比较断言实际成立；其余 6 项定性检查全部 agree，无实质性冲突。

---

## 5. 结论摘要

1. **分支 1（b1）**：正方体（p11）顶面抬高 0.5 m [#call_00_jp5mxO8FqyaRIl6MGQwJ8107]，得 2.5×2.5×3.0 m 的长方体，底面位置与宽高不变；表面积 37.5000 → 42.5000 m²，体积 15.625000 → 18.750000 m³，始终水密。[#call_00_PF6AjX5xIoG47bz8Nf4Z0119]
2. **分支 2（b2）**：球（p17，R=1.0 m）沿 h=0.5 m 水平面切去下部、封口保留上部（大球冠，冠高 1.5 m）；体积 4.184582 → 3.530974 m³，表面积 12.5601 → 11.7747 m²，切口面积 2.353573 m²；与解析球冠公式高度吻合，水密。[#call_01_N36VEkAAtsTOQMNQQCen6223] [#call_00_5tdkY7GaB3BlV59YmwNl1651] [#call_00_YBAWk7HTLaURUDxja1qI1559]
3. **导出验证**：`t07_box_raised.glb` 与 `t07_sphere_cut.glb` 均通过独立子进程重读，水密、边界边 0、非流形边 0、重复面 0、体积偏差 0.000000。[#call_01_50YfvUiZv4N0zpflnspp9207] [#call_02_lVseXvZRjbyXsTFDbNMm5054]
4. 视觉核查 7 项中 6 项 agree，1 项仅左右方位口误、已经几何复核澄清，最终改后几何正确且封闭。

**关键提示**：原始语义中"球"与"正方体"的实际归属需以几何为准——正方体为 p11（边长 2.5 m），球为 p17（R=1.0 m），本报告已按几何实体分别处理，未依赖名称或材质。[#call_00_0OWKtKXLv6sWABNKl7YO1678]