# 四面封闭洁净实验室 —— 零元数据几何诊断与避障修复报告

> 说明：本报告全部数值均来自几何工具结构化输出，行尾方括号内为溯源调用 ID。房间语义名称/编号/功能类别在模型中没有对应元数据，按规程标注为 **unknown**。

---

## 1. 零元数据全构件识别与脏网格解耦

### 1.1 匿名网格清单（branch=main，空间组 g1，共 13 个 part）
`list_parts` 给出 13 个匿名网格，全部 watertight=True [#call_01_HLRNvAB9vKvjGh7FZhMt6250]。逐个 `inspect_part` 得到尺寸/标高/体量（每行数值均见该行所引调用）：

| part | OBB 尺寸 (m) | 标高范围 (m) | 体积 (m³) | 连通块 | 判定角色 |
|---|---|---|---|---|---|
| p01 | 2.100×0.960×0.040 | 0.0100–2.1100 | 0.080640 | 1 | 门 A 门扇 [#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p02 | 0.140×0.100×0.080 | 0.9800–1.0600 | 0.001120 | 1 | 门 A 把手 [#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p03 | 4.600×3.200×0.200 | 0.0000–3.2000 | 2.514000 | 1 | 墙（世界 x 最小侧，含门槛门洞）[#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p04 | 1.680×1.180×0.020 | 1.0600–2.2400 | 0.039648 | 1 | 高窗玻璃/窗扇 [#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p05 | 0.920×0.680×0.540 | 0.0000–0.9200 | 0.059624 | 1 | 室内落地设备（小型移动推车）[#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p06 | 2.150×1.040×0.040 | 0.0100–2.1600 | 0.089440 | 1 | 门 B 门扇 [#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p07 | 1.800×1.120×0.900 | 0.0000–1.1200 | 0.268240 | 1 | 室内落地设备（重型实验台）[#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p08 | 0.130×0.100×0.080 | 0.9600–1.0400 | 0.001040 | 1 | 门 A 把手 [#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p09 | 6.800×3.200×0.200 | 0.0000–3.2000 | 3.884006 | 1 | 墙（前侧，含高窗洞）[#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p10 | 4.600×3.200×0.200 | 0.0000–3.2000 | 2.943997 | 1 | 墙（世界 x 最大侧实墙）[#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p11 | 6.400×4.600×0.140 | −0.1400–0.0000 | 4.121600 | 1 | 地板 [#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| p12 | 6.800×3.200×0.200 | 0.0000–3.2000 | 3.868000 | 1 | 墙（后侧，含门槛门洞）[#call_00_64Rz5Lkk7EJXn00kfIUu8401] |
| **p13** | 4.9034×1.340×1.1259 | 0.9800–2.3200 | 0.187376 | **2** | **脏网格：合并构件，需拆分** [#call_00_64Rz5Lkk7EJXn00kfIUu8401] |

### 1.2 脏网格解耦（连通块数大于 1）
唯一多连通块网格为 p13（comps=2）[#call_00_64Rz5Lkk7EJXn00kfIUu8401]。`split_components(mode='connected_or_planar_slabs')` 得到两个子区域 [#call_00_UjBVxAGl5zPWUyoU61xC7547]：
- **p13#r0**：1.840×1.340×0.180 m，标高 0.980–2.320 m，体积 0.086976 m³ [#call_00_LTd1Vo8zhgrDc8A2zHAA0256]
- **p13#r1**：0.800×0.800×0.170 m，标高 1.150–1.950 m，体积 0.100400 m³ [#call_00_LTd1Vo8zhgrDc8A2zHAA0256]

### 1.3 贯通开口证据（`inspect_slab_features`, mode=openings）
- p03：1 个开口 **1.00×2.15 m，sill=0.000 m** → 地面门槛门洞（门 A）[#call_01_jQchdrnsDAv3gDsOwBYG0660]
- p09：1 个开口 **1.80×1.30 m，sill=1.000 m** → 高位窗洞 [#call_02_DmEZewQNfuI9cTZ1futF6227]
- p10：**无**开口 → 实墙 [#call_03_6RbloYct9iMqtWoBRcuS4476]
- p12：1 个开口 **1.10×2.20 m，sill=0.000 m** → 地面门槛门洞（门 B）[#call_04_2ZAN8CrADaS5f3bHumaw5472]

### 1.4 板件接触/支撑证据（`query_slab_contact` / `measure_relation`）
- **p01↔p03**：dist=0.0278 m，attached=True，**overlaps_opening=True**（sill=0.0，洞口 1.0×2.15）→ 门 A 门扇 [#call_01_E0I4GOqbfgCs8gkwJjN54874]
- **p06↔p12**：dist=0.0289 m，attached=True，**overlaps_opening=True**（洞口 1.1×2.2）→ 门 B 门扇 [#call_02_NEhjN3Trnuzj1gFLhap44036]
- **p02↔p06**：dist=0.0100 m，attached=True，**embedded depth=0.0400 m**，overlaps_opening=False → 门 B 把手 [#call_02_qY9cOCHlSCW79AvHtPNP9242]
- **p08↔p01**：dist=0.0050 m，attached=True，**embedded depth=0.0400 m** → 门 A 把手 [#call_03_vERENFtNACNPXFA0K5wW0622]
- **p13#r0↔p09**：solid_overlap，**inter_vol=0.020096 m³**，overlaps_opening=True（sill=1.0，洞口 1.8×1.3）→ 高窗窗框（嵌入前墙窗洞）[#call_04_uXm3u0CO3WeGTMPbYVUs0378] [#call_02_bzw7oNFvW81oka7vDOve3915]
- **p13#r1↔p09**：dist=1.7000 m，attached=False（不在前墙）[#call_05_P5tfrtfW4G2JR6ToodzJ3287]；**p13#r1↔p10**：surf_dist=0.000000 m，**face_contact，contact_area=0.640000 m²**，overlaps_opening=False，fp_overlap=0 → 贴挂于实墙内表面、悬空于地板上方（最低标高 1.150 m）的实墙挂装电控箱 [#call_01_7e7tJZiqSyrOHWksAc3F3169] [#call_00_UjulmL8BS9o9Cx2aeGC15050]
- **p05↔p11**：face_contact，contact_area=0.019600 m²，撑地（最低标高 0.000 m）[#call_04_sb93kHFqTqpn1U1ob6Y06219]；**p07↔p11**：face_contact，contact_area=0.040000 m²，撑地 [#call_05_FKKK4VvYQeuxAipPSECb2584] → 两台独立室内落地设备
- **p05↔p03**：dist=0.5126 m，未贴合 → 非墙构件 [#call_03_QFyl4OWqPIfWNAvkXKP24108]
- **墙角关系**：p12↔p03 contact_area=0.640000 m²、p12↔p10 contact_area=0.639999 m²（90° 转角相接）[#call_02_5NQGZSnDL1CcvN2GKWTI3474] [#call_03_3JKq9EXkCAQ8Rb4ZS5gY9988]；p09↔p12 净距 **4.600000 m**（前后墙平行相对）[#call_01_KQ07PtoaqLxu3YgxBlQi7397]；p03↔p10 净距 **6.400000 m**（左右墙平行相对）[#call_04_isyK23QwoC4lMW4gEIs62943]。

> 安装间隙说明：p01 与墙面恒定缝隙 0.0278 m（见 [#call_01_E0I4GOqbfgCs8gkwJjN54874]），p06 与墙面缝隙 0.0289 m（见 [#call_02_NEhjN3Trnuzj1gFLhap44036]），属合页/门框安装偏移，导致包围盒意义出现 20.0° 侧倾法向（p01↔p03 planar_angle=20.0 deg）[#call_03_B8TTipoCS2Soa0midN4X8385]；结合"与门槛门洞重叠 + 把手嵌入 0.0400 m"证据，门扇身份确认无误 [#call_01_E0I4GOqbfgCs8gkwJjN54874] [#call_02_qY9cOCHlSCW79AvHtPNP9242]。

### 1.5 语义标注（`annotate_part`，全部 high 置信度）
| 角色 | part | 调用 |
|---|---|---|
| floor | p11 | [#call_00_6hZPI03PtsfpmHiOaDeK9182] |
| wall_left（含门洞） | p03 | [#call_01_7PTu0j7QytvIBnAGYN5w8179] |
| wall_back（含门洞） | p12 | [#call_02_SbWVJyWihySsOSKOpk5I9444] |
| wall_right（实墙） | p10 | [#call_03_v83bii7XiEpbzd1L8mez0027] |
| wall_front（含高窗洞） | p09 | [#call_04_OJQkSvgJnyX6ShDUlrQu8443] |
| door_leaf（门 A） | p01 | [#call_00_FXe0QUPwgn6YNAfcOx4P1806] |
| door_handle（门 A） | p08 | [#call_01_hC5Oo61SpRa3mILccXjQ5001] |
| door_leaf（门 B） | p06 | [#call_02_GkuHCbQOorUKJGbZpetZ3967] |
| door_handle（门 B） | p02 | [#call_03_EWCtn6s5mxv0dDszwZZl2831] |
| window_pane（高窗组件） | p04 | [#call_04_XuNzXA3lhzvKR4vU0g4e8184] |
| window_frame（高窗组件） | p13#r0 | [#call_00_2jcYeYjpimc7Pf7FcnjS1116] |
| electrical_control_box（实墙挂装） | p13#r1 | [#call_01_WeNvgXkY1oC832Vxwtyw9603] |
| furniture（重型实验台） | p07 | [#call_02_4DMrVuHFZmpK9uMoLT8R0843] |
| furniture（小型移动推车） | p05 | [#call_03_QiK8c2L7MaA5T6bzUAhe7405] |

### 1.6 局部坐标系与空间图（`build_scene_graph(auto_infer_room=True)`）
净空间 **6.4000 m × 4.6000 m × 3.2000 m**，地板面积 29.44 m²，家具投影 1.9872 m²，剩余地面 27.4528 m²；enclosure_group_id=**g1** [#call_00_AvELQkjqur2DebDxU6yg1029]。
- 三个贯通开口（局部坐标）：right(**w=1.000, h=2.150, sill=0.000, center_uv=[6.4,3.5]**)、back(**w=1.100, h=2.200, sill=0.000, center_uv=[3.25,4.6]**)、front(**w=1.800, h=1.300, sill=1.000, center_uv=[3.2,0.0]**) [#call_00_AvELQkjqur2DebDxU6yg1029]
- 家具归属：p05→g1、p07→g1；room_semantic_name=**unknown**，missing_information=['room_name_or_number','functional_category_metadata'] [#call_00_AvELQkjqur2DebDxU6yg1029]
- 朝向校正：门 A 洞口位于局部右侧墙（工具 roles 记 right_wall=p03，与 p03 位于世界坐标最小 x 侧一致）；门 B 洞口位于后墙（back_wall=p12）；门洞中心与推车的相对距离由工具直接给出（见 2.2 小节）[#call_00_AvELQkjqur2DebDxU6yg1029] [#call_00_HmZ3xoleV21jxY51BYdd9592]
- 室内设备局部足迹：**p05 center uv=[5.58, 3.45]，aabb u∈[5.24,5.92]、v∈[3.18,3.72]，fp=0.3672 m²**；**p07 center uv=[1.60,1.15]，aabb u∈[0.70,2.50]、v∈[0.70,1.60]，fp=1.6200 m²** [#call_00_HmZ3xoleV21jxY51BYdd9592]

---

## 2. 双门连续扫掠干涉与门洞净距审查 [#call_00_vMyBtosMburUZenAVvS93270]

### 2.1 连续旋转扫掠（`sweep_collision` 0°→90°，91 步；移动件=门扇+把手，障碍=两台落地设备）
门 A（p01+p08）扫掠结果：铰轴由工具自动推断（水平轴，指向室内），当前开度 20.0°，**发生干涉**，最小净距 0.0 m，**首次接触角 28.5198°**，**重叠角度区间 28.5723° 至 75.5176°**（唯一区间）[#call_00_6bEc48ybI4WcY0VA0YSh1130]。
门 B（p06+p02）扫掠结果：铰轴自动推断（水平轴，指向室内），当前开度 25.0°，**无干涉 collision_free=True**，最小净距 **1.383176 m**，无首次接触、重叠区间为空 [#call_01_RfCPTqWF1xxBpkRYuJ7F1642]。
结论：**只有门 A 发生干涉**，其余角度零接触；门 B 全程无接触。

### 2.2 门洞净距 / 地板内落位 / 穿墙审查（`evaluate_constraints`，`query_margins=True`，branch=main）
- furniture_count：**pass，value=2**（阈值 1）[#call_00_vMyBtosMburUZenAVvS93270]
- footprint_in_floor：**pass，value=0.0 m**，全部家具落地且在楼板内，最小内边距 **0.4800 m** [#call_00_vMyBtosMburUZenAVvS93270]
- **door_clearance：FAIL，value=0.4800 m < 阈值 1.20 m** [#call_00_vMyBtosMburUZenAVvS93270]
- wall_penetration：**pass，最大重叠 0.000000000 m³** [#call_00_vMyBtosMburUZenAVvS93270]
- 违规件定位：**p05（推车）** 相对门 A 中心 left=**0.8200 m** / front=**0.0500 m** → 决定最小净距 0.4800 m；**p07（实验台）** 相对门 A left=**4.8000 m**、相对门 B left=**1.6500 m** → 已合规 [#call_00_HmZ3xoleV21jxY51BYdd9592]。单规则复跑（仅 door_clearance）结果同为 FAIL / 0.4800 m [#call_00_JwQBemWxhnLjYPJZEt2D1798]。
- 干涉机理补充（h=0.500000 m 水平截面）：p05 截面面积 0.019600 m²、p01 截面面积 0.038400 m²，工具报告二者最小边缘净间隙为负值（-0.07 m），即平面投影已交叠，故门扇转动必然扫入推车占地区域 [#call_00_Ne9FqKPmFCejmAX7SwZt4329]。

---

## 3. 分支沙箱局部避障修复（branch=b1，main 保持原状）

1. `fork_branch(from_branch='main', new_branch='b1')` 建立隔离沙箱 [#call_00_uO9Z8BjsJGrVHl1Hk0fq9783]。
2. **重型实验台 p07 完全不动**（b1 内零位移）；仅对违规的**移动推车 p05** 做纯水平平移：`transform_parts(place_center_uv_m=[5.58, 1.55], keep_on_floor=True)` → 新质心 [0.835135, 0.469951, −3.05]，uv=[5.58, 1.55]（沿局部 +v 方向由 v=3.45 移至 v=1.55），**vol_diff=0.000000000 m³、edge_diff=0.000000000（刚体不变）** [#call_00_62BIRLEDQizbmgLEjfDb3158] [#call_00_HmZ3xoleV21jxY51BYdd9592] [#call_00_XPz55AA3AJhGmv29dsyU8362]。

### 3.1 修复后三重复核
- **① 双门洞净距**：`evaluate_constraints` **all_pass=True** —— furniture_count=**2** pass；footprint_in_floor=**0.0 m** pass；**door_clearance=1.2739 m ≥ 1.20 m（pass）**；wall_penetration=**0.000000000 m³** pass；p05 剩余可行域 **15.6915 m²** [#call_00_R2bjRrTNyQY355Gd1Y3Z7312]
- **② 双门连续扫掠零接触**：门 A collision_free=True，最小净距 **1.246399 m**，首次接触 None、重叠区间空 [#call_01_ABjSGhtrgo6OPDlquYNK3471]；门 B collision_free=True，最小净距 **2.20092 m**，无接触 [#call_02_7TLu0p9M1i24dVdbIbVo1271]
- **③ 不撞实验台/墙体**：p05↔p07 分离，表面间距 **2.740000 m**，重叠体积 **0.000000000 m³** [#call_00_wzi7BWIb5GHeMAnQC8bq8655]；p05↔p11 仍 face_contact 撑地（contact_area=**0.019600 m²**）[#call_01_RFXeAbzfcmEsuvZqPdWt6686]；p05 与四墙分别 **0.480000 m**（p03）、**5.240000 m**（p10）、**2.780000 m**（p12）、**1.280000 m**（p09），全部 separated、零穿透 [#call_02_jmTSNhkzpiX0VrKvz0IJ7741] [#call_03_XkFaAal1AjCmnvZ3z0ia0234] [#call_04_7XQlUZcC9j1DHQpgtpaH0504] [#call_05_jNH7ueNwZpLGTwG0Ybp98923]
- 修复后局部足迹与标高：p05 center uv=[5.58, 1.55]，aabb u∈[5.24,5.92]、v∈[1.28,1.82]，fp=**0.3672 m²**，标高 **0.0000–0.9200 m**（仍落地）[#call_00_XPz55AA3AJhGmv29dsyU8362]；相对门中心：门 A 方向 left=**0.8200 m** / front=**1.9500 m**，门 B 方向 right=**2.3300 m** / front=**3.0500 m** [#call_00_XPz55AA3AJhGmv29dsyU8362]（修复前该组值为 left=0.8200 m / front=0.0500 m，见 [#call_00_HmZ3xoleV21jxY51BYdd9592]）

> 说明：工具对已合规的 p07 仍给出可选更优裕度建议（best_repair 方向 right(+u)，move_distance_m=**0.1**，door_distance_m=**3.0017**）[#call_00_R2bjRrTNyQY355Gd1Y3Z7312]，但按题意"重型实验台完全不动"，main 与 b1 中 p07 位移均为零。

---

## 4. 视觉闭环与水密导出

### 4.1 渲染 + 隔离视觉核查
- main 平面图（`views/main_top.png`）：矩形四面墙+地板、仅两个室内落地对象、两个门洞各有一扇门扇 —— 3 条定性断言全部 **agree** [#call_00_rUDjmybqtxJgYarxlcDA9388]
- main 局部 iso（`views/main_iso.png`）：小推车紧贴倾斜门扇、实验台远离门洞 —— 2 条断言 **agree** [#call_01_InfGIF7kEc28Zzh29KXm6418]
- 修复平面图（`views/b1_top.png`）：两对象间有可见空地、小对象不再紧邻门扇、门洞净距圆弧不触碰任何对象 —— 全部 **agree** [#call_01_61Rnf9jZaKzOep576Cy52354]
- 修复净距视图（`views/b1_room_v2.png`，净距弧半径与阈值同值）：2 条 agree、1 条 **disagree**（称"推车仍靠近门洞墙"）[#call_00_mn7XO3jkjQLMLWgVzHhH9291] [#call_00_aIB0f5Pcdr9u0buTV3N92433]
- 修复 iso（`views/b1_iso.png`）：2 条 **disagree**（把高位墙上挂装电控箱 p13#r1 误读为"悬空推车且嵌入墙体"）[#call_00_Eh7IewlhrRK1I6jSOP5N0695]

**几何仲裁（确定性几何优先）**：
- p05 在 b1 实测标高 **0.0000–0.9200 m**、以 contact_area=**0.019600 m²** 与地面 p11 面接触、与四墙均 separated（最小 **0.480000 m**）→ 明确**落地且不穿墙** [#call_00_XPz55AA3AJhGmv29dsyU8362] [#call_01_RFXeAbzfcmEsuvZqPdWt6686] [#call_02_jmTSNhkzpiX0VrKvz0IJ7741]
- 电控箱 p13#r1 本就是墙上挂装件，最低标高 **1.150 m** 且以 face_contact 面积 **0.640000 m²** 贴于实墙内表面，因此"悬空/嵌入"的视觉描述属读图误差 [#call_00_UjulmL8BS9o9Cx2aeGC15050] [#call_00_LTd1Vo8zhgrDc8A2zHAA0256] [#call_00_Eh7IewlhrRK1I6jSOP5N0695]
- "仍靠近门洞"的印象源于门 A 洞口所在墙面距推车仅 **0.480000 m**（该值为墙面距离，并非门洞净距判定值；门洞净距由工具按洞口量取）[#call_02_jmTSNhkzpiX0VrKvz0IJ7741]
- 权威量化指标：门洞净距 **1.2739 m**（不低于阈值）、双门扫掠最小净距 **1.246399 m / 2.20092 m**，均为正、零接触零重叠 → 两处视觉分歧判定为**视觉误读，非几何违规** [#call_00_R2bjRrTNyQY355Gd1Y3Z7312] [#call_01_ABjSGhtrgo6OPDlquYNK3471] [#call_02_7TLu0p9M1i24dVdbIbVo1271]

### 4.2 水密导出与子进程独立校验
`export_verify_glb(branch='b1', filename='cleanroom_repaired.glb', 14 parts)`：**passed=True，watertight=True，boundary edges=0，non-manifold edges=0，duplicate faces=0，总体积 18.058731 m³（diff=0.000000），GLB +Y-up，elevation_invariance_ok=True** [#call_00_pd6RtOxqykEe5IrY72LU5636]。
导出清单包含 p13 拆解后的两个子区域 p13#r0（高窗窗框）与 p13#r1（挂装电控箱），即脏网格已在语义层面彻底解耦且各自保持水密 [#call_00_pd6RtOxqykEe5IrY72LU5636] [#call_00_UjBVxAGl5zPWUyoU61xC7547]。

---

## 5. 结论汇总
1. 13 个匿名网格全部完成零元数据识别：1 地板 + 4 面墙（p03/p12 含地面门槛门洞，p09 含高位窗洞，p10 实墙）+ 2 套门（门扇+把手）+ 高窗组件（窗框 p13#r0 + 玻璃 p04）+ 实墙挂装电控箱（p13#r1）+ 2 台室内落地设备（重型实验台 p07、移动推车 p05）；房间语义名称为 **unknown**（缺元数据）[#call_00_AvELQkjqur2DebDxU6yg1029] [#call_00_UjBVxAGl5zPWUyoU61xC7547]
2. **门 A 干涉**：首次接触角 **28.5198°**，重叠区间 **[28.5723°, 75.5176°]**；**门 B 无干涉**（最小净距 **1.383176 m**）[#call_00_6bEc48ybI4WcY0VA0YSh1130] [#call_01_RfCPTqWF1xxBpkRYuJ7F1642]
3. 修复前最小门洞净距 **0.4800 m**，低于 **1.20 m** 要求，违规件为移动推车 p05；地板内落位（0.0 m）与穿墙（0.000000000 m³）检查均通过 [#call_00_vMyBtosMburUZenAVvS93270]
4. 分支 b1 仅平移推车 p05（v 由 3.45 移至 1.55，实验台零位移）后：门洞净距 **1.2739 m**、门 A 扫掠最小净距 **1.246399 m**、门 B **2.20092 m**、与实验台间距 **2.740000 m**、与墙最小 **0.480000 m**、穿墙重叠 **0.000000000 m³**，**所有约束 all_pass=True** [#call_00_R2bjRrTNyQY355Gd1Y3Z7312] [#call_01_ABjSGhtrgo6OPDlquYNK3471] [#call_02_7TLu0p9M1i24dVdbIbVo1271] [#call_00_wzi7BWIb5GHeMAnQC8bq8655] [#call_00_XPz55AA3AJhGmv29dsyU8362]
5. 已导出并子进程验证 **cleanroom_repaired.glb**：水密、零边界/非流形边、零重复面、体积守恒（**18.058731 m³**，diff=**0.000000**）[#call_00_pd6RtOxqykEe5IrY72LU5636]；两处视觉分歧经几何证据仲裁为误读 [#call_00_mn7XO3jkjQLMLWgVzHhH9291] [#call_00_Eh7IewlhrRK1I6jSOP5N0695]