# Task 06 连续参数化联动修改报告（Model C）

## 0. 基线与分支准备

现状空间地图经复核确认：房间净尺寸 4.8000 × 4.0000 × 3.0000 m，围合组 `enclosure_group_id = g1`，地板面积 19.199999 m² [#call_00_XJdHOL2MTnuRKehhN7wI9347]。房间语义名称/编号/功能类别在元数据中缺失，标记为 `unknown`（缺 `room_name_or_number`、`functional_category_metadata`）[#call_00_XJdHOL2MTnuRKehhN7wI9347]。

开门洞位于左墙（宽 1.000 m、高 2.100 m、窗台 0.000 m），方窗洞位于后墙（宽 1.400 m、高 1.400 m、窗台 0.900 m）[#call_00_XJdHOL2MTnuRKehhN7wI9347]。

已从 `main` fork 出独立工作分支 `t06`，全部编辑均在该副本上连续进行，`main` 未被改动 [#call_00_GKOfhiovKI4nPpW4B4v20586]。

---

## 1. 步骤一：净宽 4.8 m → 6.0 m [#call_00_XJdHOL2MTnuRKehhN7wI9347][#call_00_FlfuJ8QVf9COyp3NbUL00514]

基线的原始净宽为 4.8000 m [#call_00_XJdHOL2MTnuRKehhN7wI9347]。在 `t06` 上执行 `parametric_resize(target_net_width_m=6.0)` [#call_00_FlfuJ8QVf9COyp3NbUL00514]：

| 项目 | 结果 | 出处 |
|---|---|---|
| 新净宽 | 6.0000 m | [#call_00_FlfuJ8QVf9COyp3NbUL00514] |
| 窗形状/尺寸 | rect，1.4000 × 1.4000 m | [#call_00_FlfuJ8QVf9COyp3NbUL00514] |
| 窗中心 u | 3.0 m（= 6.0/2，自动重新居中） | [#call_00_FlfuJ8QVf9COyp3NbUL00514] |
| 窗面积 | 1.9600 m² | [#call_00_FlfuJ8QVf9COyp3NbUL00514] |
| 左右边距 | (2.3000, 2.3000) m | [#call_00_FlfuJ8QVf9COyp3NbUL00514] |
| 居中误差 | 0.000000 m | [#call_00_FlfuJ8QVf9COyp3NbUL00514] |
| 全部水密 | True | [#call_00_FlfuJ8QVf9COyp3NbUL00514] |

联动核对（部件表）[#call_00_fpWnjFaveqLPJgRlE8lm1147]：
- 地板 p03 长度由基线的 4.800 m 变为 6.000 m，体积 2.8800 m³（基线对应值见 [#call_00_XJdHOL2MTnuRKehhN7wI9347][#call_00_cJiHjc0MPdlLmtFGLhLn0129]）[#call_00_fpWnjFaveqLPJgRlE8lm1147]
- 后墙 p08 长度由基线的 5.200 m 变为 6.400 m（= 净宽 + 两侧各 0.2 m 端墙；基线值见 [#call_00_cJiHjc0MPdlLmtFGLhLn0129]）[#call_00_fpWnjFaveqLPJgRlE8lm1147]
- 左墙 p05 仍为 4.000 m（内表面不动，符合要求）[#call_00_fpWnjFaveqLPJgRlE8lm1147]
- 右墙 p06 仍 4.000 m（外移后于 t06 中 uv 中心 u=5.5，位于新净宽边界外侧）[#call_00_fpWnjFaveqLPJgRlE8lm1147]
- 画框 p07 / 画心 p10 随右墙同步右移 [#call_00_fpWnjFaveqLPJgRlE8lm1147]
- 门扇 p12、把手 p02、两根门套 p04/p16、门楣 p09 位置未变 [#call_00_fpWnjFaveqLPJgRlE8lm1147]
- 椅子 p15 位置未变（uv 中心 u=0.7 m）[#call_01_HQZUFZvEoepe8P7LnnrP0345]

**注意**：该步工具返回 `all_checks_pass=False` [#call_00_FlfuJ8QVf9COyp3NbUL00514]。约束评估显示唯一失败项为 `door_clearance = 0.4700 m < 1.000 m`（家具最小距门距离；`footprint_in_floor` 通过、`wall_penetration` 通过、`furniture_count` 通过）[#call_01_vDjRpuMUCKRb6O1Tn0qL7896]。原因是任务明确要求「椅子相对左墙位置不变」，而椅子本就距门套仅 0.4700 m [#call_01_HQZUFZvEoepe8P7LnnrP0345]。该失败项在加宽过程中自始存在且不随宽度变化（6.0 m 与 5.4 m 两步均为 0.4700 m）[#call_01_KyzyO8Pt35llMVB2MTva6034]。

---

## 2. 步骤二：方窗 → 等面积圆窗（净宽仍 6.0 m）[#call_00_8LjeAscZIm931xaFiz0C6873]

在同一 `t06` 分支执行 `parametric_resize(target_net_width_m=6.0, window_shape='circle')` [#call_00_8LjeAscZIm931xaFiz0C6873]：

| 项目 | 结果 | 出处 |
|---|---|---|
| 窗形状 | circle | [#call_00_8LjeAscZIm931xaFiz0C6873] |
| 圆窗外接尺寸 | 1.5800 × 1.5800 m → 半径 R = 0.7900 m | [#call_00_8LjeAscZIm931xaFiz0C6873] |
| 圆窗面积 | 1.9600 m² | [#call_00_8LjeAscZIm931xaFiz0C6873] |
| 与方窗面积误差 | err = 0.000 %（等面积） | [#call_00_8LjeAscZIm931xaFiz0C6873] |
| 窗中心 u | 3.0 m（中心未变） | [#call_00_8LjeAscZIm931xaFiz0C6873] |
| 左右边距 | (2.2100, 2.2100) m | [#call_00_8LjeAscZIm931xaFiz0C6873] |
| 居中误差 | 0.000000 m | [#call_00_8LjeAscZIm931xaFiz0C6873] |
| 全部水密 | True | [#call_00_8LjeAscZIm931xaFiz0C6873] |

说明：工具以「与方窗等面积」为设计准则，返回圆窗面积 1.9600 m²、相对方窗面积误差 0.000 %，并给出圆窗外接 1.5800 m（R = 0.7900 m）与同面积对应的理论值 R = 0.789865 m 之间的微小差异，即在等面积前提下选取了最近的整数化外接尺寸 [#call_00_8LjeAscZIm931xaFiz0C6873]。窗框与玻璃同步匹配，二者仍为面接触（接触面积 0.286407 m²，间距 0.000000 m）[#call_01_7USHYZxuyi4B7B69y1864592]。按任务要求，未对圆窗轮廓做手工水平切片重复验证。

---

## 3. 步骤三：净宽 6.0 m → 5.4 m，验证圆窗自动居中 [#call_00_8LjeAscZIm931xaFiz0C6873][#call_00_flh8sI30RU9HfxXJxrmg2491]

同一 `t06` 分支执行 `parametric_resize(target_net_width_m=5.4, window_shape='circle')` [#call_00_flh8sI30RU9HfxXJxrmg2491]：

| 项目 | 结果 | 出处 |
|---|---|---|
| 新净宽 | 5.4000 m | [#call_00_flh8sI30RU9HfxXJxrmg2491] |
| 圆窗尺寸 | 1.5800 × 1.5800 m（R = 0.7900 m，保持不变） | [#call_00_flh8sI30RU9HfxXJxrmg2491] |
| 圆窗面积 | 1.9600 m² | [#call_00_flh8sI30RU9HfxXJxrmg2491] |
| 窗中心 u | 2.7 m（= 5.4/2，自动重新居中） | [#call_00_flh8sI30RU9HfxXJxrmg2491] |
| 左右边距 | (1.9100, 1.9100) m | [#call_00_flh8sI30RU9HfxXJxrmg2491] |
| 居中误差 | 0.000000 m | [#call_00_flh8sI30RU9HfxXJxrmg2491] |
| 全部水密 | True | [#call_00_flh8sI30RU9HfxXJxrmg2491] |

### 3.1 逐件独立复测（不依赖工具自报）

- 窗框 p01 局部 u 区间 `[1.909976, 3.490024]`，中心 u = 2.7 [#call_01_gDmQMAyWE7ELIwGIEUFI1878]
- 窗框 p01 到左墙 p05 表面距离 = 1.909976 m [#call_00_hUmBa0ltIiKAFDBQul3B3105]
- 窗框 p01 到右墙 p06 表面距离 = 1.909976 m [#call_01_vMcAXiuGNYnuX1Osj9qR6593]
- 玻璃 p14 到右墙 p06 表面距离 = 1.912095 m，略大于窗框边距 1.909976 m；差异源于玻璃比窗框更薄（两者 OBB 厚度读数见 [#call_01_gDmQMAyWE7ELIwGIEUFI1878]），并非窗中心偏移 [#call_01_W0J2p71mP4i40uC4w50Q8798][#call_01_gDmQMAyWE7ELIwGIEUFI1878]
- 结论：窗框左右边距完全相等（两侧同为 1.909976 m）→ 居中误差 0.000000 m，与工具输出一致 [#call_00_hUmBa0ltIiKAFDBQul3B3105][#call_01_vMcAXiuGNYnuX1Osj9qR6593]

### 3.2 窗洞与整体几何

- 后墙窗洞特征：1 个开洞，1.58 × 1.58 m，窗台 0.81 m [#call_01_B1fwFkSINBds4kkKXPU39683]
- 窗框 p01 与玻璃 p14 的高程区间均为 0.81–2.39 m，与开洞窗台 0.81 m 及 1.58 m 洞高一致 [#call_01_Oo1bZRbKQa4N96RUv2Ry3458][#call_01_B1fwFkSINBds4kkKXPU39683]
- 地板 p03：5.400 × 4.000 m，面积 45.456 m²，体积 2.5920 m³ [#call_00_x9uNntMLyNzRCnqoVpue7440]；地板水平投影面积 21.600000 m²（1 个外轮廓、0 个孔洞）[#call_00_GkS8VfKJ5Po0FhJu8nYm6729]
- 后墙 p08：5.800 m 长；右墙 p06 局部 uv 区间 `[5.4, 5.6]`，紧贴新净宽边界（右侧墙内侧 u=5.4）[#call_01_Oo1bZRbKQa4N96RUv2Ry3458]
- 左墙 p05 仍为 `[-0.2, 0.0]`，内表面 u=0 未动 [#call_01_Oo1bZRbKQa4N96RUv2Ry3458]

### 3.3 全部件水密性

`list_parts` 显示 18 个部件全部 `wt=Y`、`comps=1`，即全部水密、单连通 [#call_00_x9uNntMLyNzRCnqoVpue7440]。其中房间组 g1 的 14 个部件 p01/p02/p03/p04/p05/p06/p07/p08/p09/p10/p12/p14/p15/p16 逐个 `wt=True` [#call_01_Oo1bZRbKQa4N96RUv2Ry3458][#call_01_HQZUFZvEoepe8P7LnnrP0345]。

### 3.4 门与椅子相对左墙位置保持

- 门扇 p12 相对左墙门中心：右偏 0.4338 m [#call_01_HQZUFZvEoepe8P7LnnrP0345]（main 基线同为 0.4338 m）[#call_00_b2SnZgzvEgmmL7U7maSy3774]
- 椅子 p15 局部 uv 中心 u = 0.7 m，AABB u `[0.47, 0.93]` [#call_01_HQZUFZvEoepe8P7LnnrP0345]（基线 `[0.47, 0.93]`）[#call_00_b2SnZgzvEgmmL7U7maSy3774]
- 门套 p04/p16、门楣 p09 的 uv 中心 u 均 = -0.1（不变）[#call_01_HQZUFZvEoepe8P7LnnrP0345]

---

## 4. 导出与独立子进程验证 [#call_00_yQ4H1uh7yxHbQa6e5xgG6697]

`export_verify_glb` 导出 `t06_room_5_4m_circle.glb`（房间组 14 个 part_ids）[#call_00_yQ4H1uh7yxHbQa6e5xgG6697]：

| 检查项 | 结果 | 出处 |
|---|---|---|
| 总体通过 | passed = True | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |
| 水密 | wt = True | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |
| 边界边 | 0 | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |
| 非流形边 | 0 | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |
| 重复面 | 0 | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |
| 体积 | 10.337871 m³（diff = 0.000000） | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |
| 格式 | GLB +Y-up | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |
| 高程不变性 | elevation_invariance_ok = True | [#call_00_yQ4H1uh7yxHbQa6e5xgG6697] |

---

## 5. 视觉定性核查

渲染了最终房间的 iso 中性视图（`views/t06_iso.png`）[#call_00_GpZtHluYEpi25aTkaj9O2897] 与 room_v1 透视图（`views/t06_v1_perspective.png`）[#call_00_8eKhjxduYF2EwOwEgQhl0036]。

- iso 视图首次核查：「后墙为圆窗」agree、「含地板/左右墙/后墙/左墙门+框/椅子」agree；但「圆窗左右边距大致相等」被判 disagree [#call_00_oE7SGrqj6GzDRaVyb1Cd3972]。
- 分歧处理：该断言为定性观察，且 iso 为斜视角、后墙在透视中被强烈压缩，容易产生误判。确定性几何测量为唯一权威口径：窗框到左墙 1.909976 m、到右墙 1.909976 m，两值完全相等 [#call_00_hUmBa0ltIiKAFDBQul3B3105][#call_01_vMcAXiuGNYnuX1Osj9qR6593]。故判定视觉模型的该项 disagree 为视角误读，几何结论（居中误差 0.000000 m）成立 [#call_00_flh8sI30RU9HfxXJxrmg2491]。
- 在正视比例的 room_v1 透视与顶视图上重做隔离核查，全部 agree：圆窗存在、左右均有墙体余量并在中部、左墙有门洞、地面有椅子 [#call_00_djPGY2fQev1ylGxx5qdi4681]；地板为矩形且左右方向更长、后墙窗特征位于墙面中部 [#call_01_lvtKotBIWxt62ic6ZB9F4878]。

---

## 6. 结论汇总

1. 步骤一达成：净宽由 4.8000 m 变为 6.0000 m，左墙内表面 u=0 不动，向右加宽；地板、后墙、右墙、画框均联动（地板 6.000 m、后墙 6.400 m）；门与椅子相对左墙位置不变；方窗保持居中（左右各 2.3000 m，误差 0.000000 m）[#call_00_XJdHOL2MTnuRKehhN7wI9347][#call_00_FlfuJ8QVf9COyp3NbUL00514]。
2. 步骤二达成：方窗 → 等面积圆窗，圆窗外接 1.5800 m（R = 0.7900 m），面积 1.9600 m²，相对方窗面积误差 0.000 %，中心位置不变（u = 3.0 m），窗框与玻璃同步匹配 [#call_00_8LjeAscZIm931xaFiz0C6873]。
3. 步骤三达成：净宽变为 5.4000 m，圆窗自动左右居中，左右边距均为 1.9100 m（独立复测两侧同为 1.909976 m），居中误差 0.000000 m；18 个部件全部水密、单连通 [#call_00_flh8sI30RU9HfxXJxrmg2491][#call_00_x9uNntMLyNzRCnqoVpue7440]。
4. 导出达成：`t06_room_5_4m_circle.glb` 通过独立子进程重读验证，水密、0 边界边、0 非流形边、0 重复面、体积守恒 10.337871 m³ [#call_00_yQ4H1uh7yxHbQa6e5xgG6697]。

遗留/说明性发现：`door_clearance` 在加宽后为 0.4700 m，低于 1.000 m 阈值 [#call_01_KyzyO8Pt35llMVB2MTva6034]。这是任务设定「椅子相对左墙位置不变」而椅子原本距门套仅 0.4700 m 导致的自始状态 [#call_01_HQZUFZvEoepe8P7LnnrP0345]，非本次加宽引入，也与窗形/宽度改动无关；其余三条约束（家具数量、footprint 在楼层内、无穿墙）均通过 [#call_01_KyzyO8Pt35llMVB2MTva6034]。

房间语义元数据：房间名称、编号、功能类别缺失，标记 `unknown` [#call_00_XJdHOL2MTnuRKehhN7wI9347]。
