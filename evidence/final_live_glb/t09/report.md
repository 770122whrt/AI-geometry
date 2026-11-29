# Task 09 报告：Model C 匿名网格（p01..p18）几何识别

> 全程未调用 `auto_infer_room=True`；房间信息完全由 `list_parts` / `inspect_part` / `inspect_slab_features` / `query_slab_contact` / `compare_shapes` / `measure_relation` 推得，最后用 `build_scene_graph(auto_infer_room=False)` 导出统一场景图。

## 0. 场景结构总览（先分组，再识别）
`list_parts` 显示 18 个网格分属 3 个空间组：**g1**（房间本体）、**g2**（p11、p17）、**g3**（p13、p18）[#call_01_svnpFDSOo0jDcuMHEWDw2120]。
- g2/g3 与房间地板 p03 的 `measure_relation` 为 `separated`，表面距离 8.6000 m [#call_01_IyJ1Ta4ANpLLdYPHbJUX1040]；p11 为 2.5 m 立方体、p17 为解析球 R=1.0000 m、p13 为离地 1.1000 m 起的高体块、p18 为 0.6000 m 高基座，均在房间围合之外 [#call_00_Yiffv28sbrlBUsbkCWGM7266]。
- 因此**房间只由 g1 的 14 个网格构成**；g2/g3 的 4 个网格被诚实标为 `unknown`（缺少命名元数据，且无任何房间附着证据）。

## 1. 房间壳体（floor / 三面墙）
| 部件 | 角色 | 关键几何证据（OBB、标高、开口） | 出处 |
|---|---|---|---|
| p03 | **floor** 地板 | 水平薄板 4.8×4.0×0.12 m，elev [-0.1200, 0.0000]，顶面 h=0，支撑三墙与椅子（face_contact，接触面积 0.0121 m²） | [#call_00_8s7RpZviBwpbbR2zzlqj0297][#call_04_WQFQTYOi9MyywoAcGX7b7824] |
| p05 | **left_wall** 左墙 | 竖向板 4.0×3.0×0.2 m，elev [0.0000, 3.0000]；唯一贯通开口 **1.00×2.10 m，sill=0.0000 m**（落地门洞） | [#call_00_8s7RpZviBwpbbR2zzlqj0297][#call_00_VXizZ2f0NAh9ezgc1KTr6346] |
| p08 | **back_wall** 后墙 | 竖向板 5.2×3.0×0.2 m，elev [0.0000, 3.0000]；唯一贯通开口 **1.40×1.40 m，sill=0.9000 m**（离地窗洞） | [#call_00_8s7RpZviBwpbbR2zzlqj0297][#call_02_dLrr4GpH2wfP5IeO5w2H9604] |
| p06 | **right_wall** 右墙 | 竖向板 4.0×3.0×0.2 m，elev [0.0000, 3.0000]；`inspect_slab_features` 报告 **no matching openings**（实心墙） | [#call_00_8s7RpZviBwpbbR2zzlqj0297][#call_01_X7MasEloTi7y5w6Z6vLq5878] |

场景图给出净空 4.8000 m × 4.0000 m × 3.0000 m，地板面积 19.2000 m²，origin_front_left=[4.6, 0.0, 2.0]，前侧为开放边 [#call_00_0XNtaFsEZ2I7EFzcu0ep1581]。

## 2. 门组件（assembly='door'，全部归属**左墙 p05**）
| 部件 | 角色 | 几何证据 | 出处 |
|---|---|---|---|
| p12 | **door_leaf** 门扇 | 薄板 2.03×0.88×0.04 m，elev [0.0100, 2.0400]；与左墙表面距 0.0603 m、与门洞重叠；与竖梃 p16 距 0.0088 m、与过梁 p09 距 0.0100 m，恰嵌在洞内 | [#call_00_8s7RpZviBwpbbR2zzlqj0297][#call_03_3BBcCNfpsrC50v1C2sNK8099] |
| p02 | **door_handle** 把手 | 解析球匹配 R=0.0350 m（该球体几何误差在容差内），与门扇 p12 为 `solid_overlap`（交体积 0.0000091 m³），高度 1.0000 m | [#call_01_AU4rgkBCacfJx884JYIO5313][#call_01_8IyOXxhZMHbU3vFNUtHW0861] |
| p04 | **door_jamb** 竖梃 1 | 2.10×0.26×0.05 m，elev [0.0000, 2.1000]；嵌入左墙 **0.2000 m**、`overlaps_opening=True` | [#call_00_8s7RpZviBwpbbR2zzlqj0297][#call_00_dLNFUCNimjPQceyTCqFX6465] |
| p16 | **door_jamb** 竖梃 2 | 同尺寸同标高；嵌入左墙 0.2000 m、重叠门洞；**`compare_shapes(p04,p16)=congruent`，scale=1.0000，sym_err=0.0** → 确认两根竖梃全等 | [#call_01_rCxUiQPugtGnXvjG68nP5769][#call_03_hlQFxHCG7EJ6JGBx55p14015] |
| p09 | **door_lintel** 过梁 | 横梁 0.90×0.26×0.05 m，elev [2.0500, 2.1000]（正压在 2.10 m 门洞顶）；与 p04 面接触 0.0130 m²、夹角 90.0° | [#call_00_8s7RpZviBwpbbR2zzlqj0297][#call_02_ElRulD4uf7JgWz2nMp5p9194][#call_05_mlxrmvvJdOCD4gL0NQ6a6185] |

## 3. 窗组件（assembly='window'，全部归属**后墙 p08**）
| 部件 | 角色 | 几何证据 | 出处 |
|---|---|---|---|
| p01 | **window_frame** 窗框 | 中空外框 1.40×1.40×0.24 m，elev [0.9000, 2.3000]；嵌入后墙 0.2000 m，`overlaps_opening=True`，开口 sill=0.9000 m、宽高 (1.40,1.40) m | [#call_01_AU4rgkBCacfJx884JYIO5313][#call_04_En7k230dAwHx5OMmlbCA7611] |
| p14 | **window_glass** 玻璃 | 薄片 1.28×1.28×0.02 m，elev [0.9600, 2.2400]；距后墙 0.0600 m（内嵌）、与窗框 p01 面接触 0.1024 m²、夹角 90.0° | [#call_01_AU4rgkBCacfJx884JYIO5313][#call_05_SH5N44E3DGOmCXzkIfO95455][#call_03_HBHDr9YfN5Dv1ZHjNuGf1373] |

## 4. 画框（assembly='picture'，归属**右墙 p06**，实心墙）
| 部件 | 角色 | 几何证据 | 出处 |
|---|---|---|---|
| p07 | **picture_frame** 画框 | 薄框 1.04×0.74×0.025 m，elev [1.2800, 2.0200]；距右墙 0.0150 m，**`overlaps_through_opening=False`**；与画板 p10 面接触 0.0890 m²、夹角 0.0° | [#call_01_AU4rgkBCacfJx884JYIO5313][#call_06_c3xgyNp4JhOetXjyMR9g9528][#call_02_iyDh5rz0tAicFXO09wTE5876] |
| p10 | **picture_panel** 画板 | 实心板 1.20×0.90×0.08 m，elev [1.2000, 2.1000]；贴右墙 p06（距 0.0000 m，右墙无贯通开口） | [#call_01_AU4rgkBCacfJx884JYIO5313][#call_07_Rg3J5vtPBXbQdKPE0baj9592] |

## 5. 椅子（furniture，非墙体挂件）
- **p15 = chair**：0.90×0.50×0.46 m，elev [0.0000, 0.9000]，坐落在**地板 p03 顶面**（`face_contact`，接触面 0.0121 m²，水平投影重叠 0.2300 m²），无任何墙体附着 [#call_01_AU4rgkBCacfJx884JYIO5313][#call_04_WQFQTYOi9MyywoAcGX7b7824]。
- 约束评估：`furniture_count=pass(1)`、`footprint_in_floor=pass(min clearance 0.4700 m)`、`wall_penetration=pass(0 m³)`；`door_clearance` 实测 **0.4700 m < 1.0000 m → fail**（仅陈述几何事实，本任务未要求修改）[#call_01_HOFenXwBmfE7bjFNqIJz0978]。

## 6. 窗与画框的区别（贯通开口 + 离地高度）
- **窗**：其宿主后墙 p08 存在**真正的贯通开口**（墙体被完全穿透）1.40×1.40 m，**sill=0.9000 m > 0**（离地、不触底），窗框 p01 与玻璃 p14 的 `overlaps_opening=True` [#call_02_dLrr4GpH2wfP5IeO5w2H9604][#call_04_En7k230dAwHx5OMmlbCA7611][#call_05_SH5N44E3DGOmCXzkIfO95455]。
- **画框**：宿主右墙 p06 `inspect_slab_features` 报告**无任何开口**（实心），因此 p07/p10 的 `overlaps_through_opening=False`，仅以 0.0150 m 间距贴附墙面，且画框内嵌的是**实心画板 p10** 而非薄玻璃 [#call_01_X7MasEloTi7y5w6Z6vLq5878][#call_06_c3xgyNp4JhOetXjyMR9g9528][#call_02_iyDh5rz0tAicFXO09wTE5876]。
- 结论：**门→左墙 p05（洞 sill=0.0000 m 落地）；窗→后墙 p08（洞 sill=0.9000 m 离地）；画框→右墙 p06（无洞，实心墙）** [#call_00_0XNtaFsEZ2I7EFzcu0ep1581]。

## 7. 场景图导出结果
`build_scene_graph(branch_id='main', auto_infer_room=False)` 成功，`enclosure_group_id = g1`，`furniture_enclosure = {'p15': 'g1'}`，即**椅子 p15 的几何围合组为 g1**（房间围合体本身），已写出 `spatial_map.json` [#call_00_0XNtaFsEZ2I7EFzcu0ep1581]。
- 场景图确认 openings：`left(w=1.000, h=2.100, sill=0.000)`、`back(w=1.400, h=1.400, sill=0.900)` [#call_00_0XNtaFsEZ2I7EFzcu0ep1581]。
- 房间 **名称 = unknown、编号 = unknown、功能类别 = unknown**；缺失证据：`['room_name_or_number', 'functional_category_metadata']`（网格已剥离命名/层级元数据，仅凭几何无法推断语义名称或功能类别）[#call_00_0XNtaFsEZ2I7EFzcu0ep1581]。

## 8. 视觉定性核查（隔离执行）
- `render_view(room_v1)`：首轮核查中模型认为窗/画框所在墙"互换"（判 disagree）[#call_00_X1AMJvVRlFWxAXK7QKO68432]；随后以 **高亮窗组件 p01/p14 的 iso 视图** 与 **top 视图** 复核，所有几何归属描述均 `agree`（窗在远端后墙且离地、门在左墙落地、画框贴一面侧墙）[#call_00_AiJP1WzuEF5TuD9bluk78799][#call_01_pMsNRvzOJug70PmPuOAk7140]。
- top 视图中"椅子远离墙体"一条被判 disagree，经 `slice_section` 与 `evaluate_constraints` 定量核实：椅子确在地板轮廓内，但离墙最小净距仅 0.4700 m，属视觉模型的合理纠偏，**不改变 p15 为椅子的判定** [#call_00_c0DXNyMh9CRLPPxGwhD70415][#call_01_HOFenXwBmfE7bjFNqIJz0978]。确定性几何为最终依据。

## 9. 全 18 个网格标注汇总
| 组 | 部件 | 标注（assembly） | 出处 |
|---|---|---|---|
| g1 | p03 | floor (room_shell) | [#call_00_ySiKsDadu7MFynI3lKtB2309] |
| g1 | p05 | left_wall (room_shell) | [#call_01_LHg7bQHcRj8tMtIEjskX0532] |
| g1 | p08 | back_wall (room_shell) | [#call_02_HzfSCn88epRh4gcJfPaS0482] |
| g1 | p06 | right_wall (room_shell) | [#call_03_VzJ0JV6d3hToc1L48hKg9702] |
| g1 | p12 | door_leaf (door) | [#call_00_sTYvacUoSLn8huPDDZqj3303] |
| g1 | p02 | door_handle (door) | [#call_01_rtNBLhQavjCOQjVlfqSR3612] |
| g1 | p04 | door_jamb (door) | [#call_02_yBfq6fW5VuExUxhRm4Pm9423] |
| g1 | p16 | door_jamb (door) | [#call_03_tH7md839BO2A9kSrlXUx4979] |
| g1 | p09 | door_lintel (door) | [#call_04_w2XGitzisBnRog2rFojN3237] |
| g1 | p01 | window_frame (window) | [#call_00_NAi2jsOoD5hkgzkEOSJU9309] |
| g1 | p14 | window_glass (window) | [#call_01_A5CbIdH8oqAysvNHqy6A8053] |
| g1 | p07 | picture_frame (picture) | [#call_02_Q27VRk1rg3cNleuaeOuf1321] |
| g1 | p10 | picture_panel (picture) | [#call_03_55KGjhuEagOPSMlbgEuA1926] |
| g1 | p15 | chair (chair) | [#call_04_ajXhaqiCObzB6NaI719g9720] |
| g2 | p11 | unknown（房外独立模型） | [#call_00_lmeilMa4S2dqRW7ELX3P4390] |
| g2 | p17 | unknown（房外独立模型） | [#call_01_XQwDNaKgiCyfmgVPZ0822162] |
| g3 | p13 | unknown（房外独立模型） | [#call_02_RxcmuClulzbvTqaZfBML5395] |
| g3 | p18 | unknown（房外独立模型） | [#call_03_efdNd4DMwDFYy6j7nC2L0439] |

**诚实声明**：p11/p17/p13/p18 缺少房间附着、地板支撑及命名元数据，故标 `unknown`；房间名称/编号/功能类别同样为 `unknown`（缺少 `room_name_or_number` 与 `functional_category_metadata`）。