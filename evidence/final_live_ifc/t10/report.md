# Task 10 报告：火箭（Model B，匿名编号）与发射台纯几何识别 + 两阶段对接

> 说明：本报告所有数值均直接取自工具 `details`，每个含小数的行均在行末附该值所处工具的 call id。

---

## 1. 纯几何识别（不依赖名称/颜色/材质）

对 main 分支的匿名零件调用 list_parts [#call_00_spAKjfBqWgV0hVjvw3JY8472]，其中空间组 g3 的两个零件为「外置作业对象」（其余 g1 为房间构件）：

| 零件 | OBB 尺寸 (m) | 高程范围 (m) | 体积 (m³) | 水密 | 组件 |
|---|---|---|---|---|---|
| p18（g3） | 3.600×3.000×0.600 | 0.000–0.600 | 6.4077 | 是 | 1 [#call_00_spAKjfBqWgV0hVjvw3JY8472] |
| p13（g3） | 4.400×2.023×1.992 | 1.100–5.500 | 5.7943 | 是 | 1 [#call_00_spAKjfBqWgV0hVjvw3JY8472] |
| p11 / p17（g2） | 立方体 | 0 起 | — | 是 | 1 [#call_00_spAKjfBqWgV0hVjvw3JY8472] |

### 1.1 发射台判定（顶部 3 个非对称内凹孔）
- inspect_slab_features(p18, mode=recessed_sockets) 报告内凹孔数 = 3，顶面高度 0.6 m，顶面面积 10.631888 m²，三孔深度均 0.43 m [#call_00_isLEAlu3868BiMhOfIR06549]
- hole_1：mrr 0.208×0.308 m，面积 0.064064 m²，孔心 (0.382597, -0.272249) [#call_00_isLEAlu3868BiMhOfIR06549]
- hole_2：mrr 0.208×0.288 m，面积 0.059904 m²，孔心 (0.064691, 0.453448) [#call_00_isLEAlu3868BiMhOfIR06549]
- hole_3：mrr 0.178×0.248 m，面积 0.044144 m²，孔心 (-0.404821, -0.090664) [#call_00_isLEAlu3868BiMhOfIR06549]
- 三孔尺寸与相对位置互不相同 ⇒ 非对称；p18 为厚顶板、向上开 3 个盲孔的台体（发射台）[#call_00_isLEAlu3868BiMhOfIR06549]

### 1.2 火箭判定（底部承托面下 3 个非对称插脚）
- inspect_slab_features(p13, mode=protruding_pins) 报告插脚数 = 3，承托面高度 1.5 m，面积 1.2948 m²，枢轴 (0.65, 0.25, 1.5) [#call_01_DlPkwQ52wNjruFW5J8mF4791]
- pin_1：mrr 0.200×0.300 m，长 0.4 m，中心 (-0.131912, 0.195517) [#call_01_DlPkwQ52wNjruFW5J8mF4791]
- pin_2：mrr 0.200×0.280 m，长 0.4 m，中心 (0.091027, 0.955778) [#call_01_DlPkwQ52wNjruFW5J8mF4791]
- pin_3：mrr 0.170×0.240 m，长 0.4 m，中心 (-0.618389, 0.840761) [#call_01_DlPkwQ52wNjruFW5J8mF4791]
- 三脚尺寸与分布非对称 ⇒ 火箭本体；脚长 0.4 m 小于孔深 0.43 m，孔底间隙由配准确认 [#call_01_DlPkwQ52wNjruFW5J8mF4791][#call_00_isLEAlu3868BiMhOfIR06549]

补充：p13 有 2 个朝下面（承托面 + 脚端面），p18 有 2 个朝上面 [#call_00_XY7sixXmbRP3V2ULe2fY2525]。已标注 p18 = launchpad [#call_00_4YYF9ztRt6NOk7yT11FU8423]、p13 = rocket [#call_01_xrWYQnCcV1kXsVl1N1fP6953]。房间 g1 经 SceneGraph 自动推断为 4.8×4.0×3.0 m 三墙房间，房间名称/编号/功能 unknown（缺元数据）[#call_01_2mk3baqtq2NRcEUcPd2e7471]。

---

## 2. 刚性配准（多项式锚点剪枝）

solve_rigid_registration(moving=p13, fixed=p18) [#call_00_P6lXG0sQXhh7VidF68c85903]：

- feasible = True，算法 polynomial_anchor_pruning [#call_00_P6lXG0sQXhh7VidF68c85903]
- 剪枝统计：anchor_pairs = 2，dist_pruned = 0，prop_rejected = 1，evaluated = 1，唯一可行解 valid = 1 [#call_00_P6lXG0sQXhh7VidF68c85903]
- 旋转参考轴 = [0.0, 0.0, 1.0]（世界 +Z，即场景 up 轴）；旋转基点 pivot_world = [0.65, 0.25, 1.5] [#call_00_P6lXG0sQXhh7VidF68c85903]
- 偏航角 = 40.000001 ° [#call_00_P6lXG0sQXhh7VidF68c85903]
- 水平平移向量 = [-0.65, -0.25, 0.0] m；水平距离 = 0.696419 m [#call_00_P6lXG0sQXhh7VidF68c85903]
- 垂直下降距离 = 0.9 m；安全抬升 = 0.0 m [#call_00_P6lXG0sQXhh7VidF68c85903]
- 唯一对应关系：pin_1→hole_1、pin_2→hole_2、pin_3→hole_3 [#call_00_P6lXG0sQXhh7VidF68c85903]
- 各销径向间隙 = 0.004 / 0.004 / 0.004 m（min 0.004 m）[#call_00_P6lXG0sQXhh7VidF68c85903]
- 各销孔底间隙 = 0.03 / 0.03 / 0.03 m（min 0.03 m）[#call_00_P6lXG0sQXhh7VidF68c85903]
- centroid_rms = 0.0 m；docked_inter_vol = 0.0 m³ [#call_00_P6lXG0sQXhh7VidF68c85903]

解读：脚长 0.4 m 对孔深 0.43 m 给出 0.03 m 孔底间隙 [#call_01_DlPkwQ52wNjruFW5J8mF4791][#call_00_isLEAlu3868BiMhOfIR06549][#call_00_P6lXG0sQXhh7VidF68c85903]；三销旁侧各留 0.004 m 径向间隙 ⇒ 真正接触发生在承托面与顶板上表面之间，而非销侧壁 [#call_00_P6lXG0sQXhh7VidF68c85903]。

---

## 3. 独立副本分支上的两阶段执行

从 main 派生独立分支 dock（main 全程未被修改）[#call_00_NbxnJyUbMROPQebH43x18415]。

### Phase 1：发射台上方水平对准（只旋转 + 水平平移；发射台不动，火箭不缩放）
transform_parts(branch=dock, p13, 绕 +Z 通过 pivot [0.65,0.25,1.5] 旋转 40.000001°，平移 [-0.65,-0.25,0.0]) [#call_00_fPbaqAi6NUxSH6k8JTYn2323]：
- 变换后形心 = [0.001675, -0.002129, 2.927624] m；高程仍 1.1000–5.5000 m [#call_01_UiPO2Id3R7ksEeOMHvAD6582]
- 刚体不变量：vol_diff = 0.000000000，edge_diff = 0.000000000 ⇒ 未缩放、未变形 [#call_00_fPbaqAi6NUxSH6k8JTYn2323]

高空零碰撞验证 measure_relation(p13, p18) [#call_00_qZa9zmAjA93iT2WXQqFq4149]：
- topology = separated，surface distance = 0.500016 m（插脚悬于孔口之上）[#call_00_qZa9zmAjA93iT2WXQqFq4149]
- inter_vol = 0.000000000 m³，contact_area = 0.000000 m² ⇒ 高空阶段零碰撞 [#call_00_qZa9zmAjA93iT2WXQqFq4149]
- planar_angle = 90.0 deg [#call_00_qZa9zmAjA93iT2WXQqFq4149]
- p13 体积仍 5.794340 m³，水密、单连通 [#call_01_UiPO2Id3R7ksEeOMHvAD6582]

### Phase 2：垂直下降对接（沿 -up，全程连续步进碰撞检测）
sweep_collision(mode='translate', direction=[0,0,-1], distance=0.9 m, num_steps=180 → 182 采样, apply_final_pose=True) [#call_00_cfhNH6GWfh9pLji4RMz41343]：
- collision_free = True，max_inter_vol = 0.000000000 m³ ⇒ 全程 0 穿插 [#call_00_cfhNH6GWfh9pLji4RMz41343]
- min_surf_dist = 0.0 m（最终接触瞬间）[#call_00_cfhNH6GWfh9pLji4RMz41343]
- 刚体不变量：p13 vol_diff = 0.0，edge_diff = 0.0 ⇒ 体积与边长不变性成立 [#call_00_cfhNH6GWfh9pLji4RMz41343]
- 终态已应用（applied = True）[#call_00_cfhNH6GWfh9pLji4RMz41343]

终态贴合验证：
- measure_relation(p13,p18)：topology = face_contact，surface distance = 0.000000 m（≤ 1 mm，满足），inter_vol = 0.000000000 m³（实体零穿入），contact_area = 1.283524 m²，cen_dist = 1.726557 m [#call_00_Vy257KfLbFQyw0tZopoh8938]
- p13 终态高程 = 0.2–4.6 m，形心 z = 2.027624 m [#call_01_MCZTyiIWalZjbcYHkDCi1770]（相比初始高程 1.100–5.500 m 精确下降 0.9 m [#call_00_spAKjfBqWgV0hVjvw3JY8472][call_00_P6lXG0sQXhh7VidF68c85903]）
- query_slab_contact(p13, p18)：dist = 0.0000 m，attached = True，embedded = False（depth = 0.0000 m），未与孔贯通重叠 ⇒ 贴合但零嵌入 [#call_00_FO8mvAxGMQXxBbX3fstD8035]
- 体积保持 5.794340 m³ [#call_00_Vy257KfLbFQyw0tZopoh8938]

孔中段高度剖面复核（孔顶 0.6 m、孔深 0.43 m，取孔中段）[#call_00_isLEAlu3868BiMhOfIR06549]：
- slice_section(h_world=0.4 m)：p13 截面 0.1568 m²、3 个外轮廓、0 孔；p18 截面 10.631888 m²、1 外轮廓 + 3 孔；inside_b_holes 判定 all_contained = True，min_edge_clearance = 0.004 m，solid_overlap = 0.000000 m² [#call_01_v9K6B87nL1JcGcbOxCeg3582]
- 交叉校验 slice_section(h_world=0.35 m)：结论一致，all_contained = True、min_edge_clearance = 0.004 m、solid_overlap = 0.000000 m² [#call_01_5sGqfVE831vobIQK3nKC3464]
⇒ 三销严格落入三孔，四周留 0.004 m 空隙，零实体重叠 [#call_01_v9K6B87nL1JcGcbOxCeg3582]。

---

## 4. 导出与独立子进程重读校验

| 文件 | 零件 | passed | 水密 | boundary 边 | non_manifold | 重复面 | 体积 (m³) | 体积差 | 高程不变性 |
|---|---|---|---|---|---|---|---|---|---|
| rocket_docked.glb | p13 | True | True | 0 | 0 | 0 | 5.794340 | 0.000000 | ok [#call_00_Gfhw33aNu3SDmKYkGuom0668] |
| rocket_launchpad_docked.glb | p13+p18 | True | True | 0 | 0 | 0 | 12.202052 | 0.000000 | ok [#call_01_Zha1BoxvEbnjxqHr4Tat6426] |

- 合体体积 12.202052 m³ 与火箭 5.794340 m³ 加台体 6.4077 m³ 相符（各值均出自工具）[#call_01_Zha1BoxvEbnjxqHr4Tat6426][#call_00_Gfhw33aNu3SDmKYkGuom0668][#call_00_spAKjfBqWgV0hVjvw3JY8472]
- 两个 GLB 均在独立子进程中重读：水密、0 破洞（boundary edges）、0 非流形边、0 重复面、体积零差 ⇒ 导出未损伤几何 [#call_00_Gfhw33aNu3SDmKYkGuom0668][#call_01_Zha1BoxvEbnjxqHr4Tat6426]。

---

## 5. 视觉闭环（隔离定性核查）

1. 侧视图：render_view(view_type='side') → views/dock_side.png [#call_00_oX69tEpf1gfojFH7Lg1T1397]；visual_check 两条定性断言均 agree —— ①火箭底面与发射台顶面贴合、无可见间隙与歪斜；②火箭竖直、未沉入台体 [#call_00_LAHA0Sp1rnZBqB4eYFPX1177]。
2. 孔中段水平剖面：render_view(view_type='slice', slice_height_m=0.4) → views/dock_slice.png [#call_01_xskhAy3eLVUOtSDQo1AJ6860]；首轮核查为 unsure/disagree，因该剖面渲染只显示 3 个销断面、未绘出被切台体外形与孔轮廓 [#call_01_e0MYAo0VKUA8Dt9ZmDPF2696]；重渲染 views/dock_slice_2.png 后仍 disagree [#call_00_LNxjamJIkUYrucPHZMPU8716][#call_00_Gkta1FeRlGHklsRRlhKq7321]。判定为渲染底图信息不足（缺板体/孔轮廓）的可视化局限，不代表几何错误；几何层已由两个独立高度的 slice_section 硬核验证 all_contained = True、min_edge_clearance = 0.004 m、solid_overlap = 0.000000 m²（h=0.35 m [#call_01_5sGqfVE831vobIQK3nKC3464]；h=0.4 m [#call_01_v9K6B87nL1JcGcbOxCeg3582]）。确定性几何结果权威。
3. 补充等轴测视图：render_view(view_type='iso') → views/dock_iso.png [#call_01_5UIfE6JUGOqWbaiRFxTM0121]；visual_check 两条断言均 agree（火箭竖直立于台面、底面与台面齐平无歪斜、无可见穿入）[#call_00_1c3rVEikzlNr9bGf0Nt98472]。

---

## 6. 结论汇总

| 核验项 | 结果 | 出处 |
|---|---|---|
| 发射台 = 顶部 3 非对称内凹孔 | 确认（3 孔，尺寸/位置各异，深 0.43 m） | [#call_00_isLEAlu3868BiMhOfIR06549] |
| 火箭 = 底部 3 非对称插脚 | 确认（3 脚，长 0.4 m） | [#call_01_DlPkwQ52wNjruFW5J8mF4791] |
| 唯一配准解 | valid = 1（evaluated = 1，prop_rejected = 1） | [#call_00_P6lXG0sQXhh7VidF68c85903] |
| 偏航角 | 40.000001 ° | [#call_00_P6lXG0sQXhh7VidF68c85903] |
| 水平平移 / 距离 | [-0.65, -0.25, 0.0] m / 0.696419 m | [#call_00_P6lXG0sQXhh7VidF68c85903] |
| 垂直下降 | 0.9 m | [#call_00_P6lXG0sQXhh7VidF68c85903] |
| 径向间隙 / 孔底间隙 | 0.004 m ×3 / 0.03 m ×3 | [#call_00_P6lXG0sQXhh7VidF68c85903] |
| Phase 1 高空零碰撞 | separated，inter_vol = 0.000000000 m³，缝隙 0.500016 m | [#call_00_qZa9zmAjA93iT2WXQqFq4149] |
| Phase 2 全程 0 穿插 | collision_free = True，max_inter_vol = 0.000000000 m³ | [#call_00_cfhNH6GWfh9pLji4RMz41343] |
| 终态贴合间隙 ≤ 1 mm | 0.000000 m（face_contact，接触面积 1.283524 m²） | [#call_00_Vy257KfLbFQyw0tZopoh8938] |
| 实体零穿入 | inter_vol = 0.000000000 m³；embedded depth = 0.0000 m | [#call_00_Vy257KfLbFQyw0tZopoh8938][#call_00_FO8mvAxGMQXxBbX3fstD8035] |
| 刚体不变性 | vol_diff = 0.0，edge_diff = 0.0（两阶段各一次） | [#call_00_fPbaqAi6NUxSH6k8JTYn2323][#call_00_cfhNH6GWfh9pLji4RMz41343] |
| 三销落入三孔 | all_contained = True，min_edge_clearance = 0.004 m，solid_overlap = 0.000000 m² | [#call_01_v9K6B87nL1JcGcbOxCeg3582][#call_01_5sGqfVE831vobIQK3nKC3464] |
| GLB 子进程复核 | 2/2 passed，水密、0 破洞、0 非流形、0 重复面、体积零差 | [#call_00_Gfhw33aNu3SDmKYkGuom0668][#call_01_Zha1BoxvEbnjxqHr4Tat6426] |

Task 10 全部要求完成：火箭以「先水平对准、后垂直下降」两阶段方式在独立分支 dock 上安全对接于发射台，未缩放、未变形，main 未被修改；单件与合体 GLB 均通过独立子进程复核。
