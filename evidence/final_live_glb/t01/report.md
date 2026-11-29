# Task 01 报告：房间几何测量、门扇夹角与 90° 旋转验证

## 0. 前置信息与坐标系
- 由 `build_scene_graph` 复核后确认：房间围合组 **enclosure_group_id = g1**，净尺寸 4.8000 m × 4.0000 m × 3.0000 m，地板面积 19.199999 m² [#call_00_ELXFYG4VeRLVLPVrfED02983]。
- 局部坐标系（`u, v, up`）原点 `origin_front_left = [4.6, 0.0, 2.0]`（世界坐标，m）[#call_00_ELXFYG4VeRLVLPVrfED02983]；`u` 由左墙内表面指向右墙，`v` 由开放前地面边缘指向后墙。
- 左墙 p05 有一个门洞：宽 1.000 m、高 2.100 m、门槛高度 0.000 m，门洞中心 `uv = [0.0, 0.95]` [#call_00_ELXFYG4VeRLVLPVrfED02983]；独立复核 `inspect_slab_features(p05)` 得 openings = 1 个 1.00×2.10 m、sill = 0.00 m [#call_00_RttPTWrdnLNCG4uI8wwo0370]。
- 后墙 p08 有窗洞 1.400 m × 1.400 m、sill 0.900 m，中心 `uv=[2.4, 4.0]` [#call_00_ELXFYG4VeRLVLPVrfED02983]。
- 房间名称 / 编号 / 功能类别：**unknown**（缺少 room_name_or_number、functional_category_metadata 元数据）[#call_00_ELXFYG4VeRLVLPVrfED02983]。
- 相关部件（几何证据，不依赖名称）：p15 椅子（地板上的家具，占地 0.2300 m²）[#call_00_XiedpNd8zTgu32b1rlw24850]、p12 门扇（2.03 × 0.88 × 0.04 m 的倾斜薄板）[#call_00_XiedpNd8zTgu32b1rlw24850]、p01 窗框、p07 画框 [#call_00_HxHwiIb9ealvk1Bi2jL44196]。
- p11（g2）、p17（g2）、p13（g3）、p18（g3）属于其它空间组，均未参与本次计算与旋转 [#call_01_LJMfyGwgABlQzCKS4P5K5536]。

## 1. 椅子相对门洞中心地面投影的方位与距离
- 门洞中心在地板（h=0）上的垂直投影即 `uv = [0.0, 0.95]` 处点（门洞属左墙 p05，门槛高度 0.000 m）[#call_00_ELXFYG4VeRLVLPVrfED02983][#call_00_RttPTWrdnLNCG4uI8wwo0370]。
- 椅子 p15 占地中心（局部）`uv = [0.7, 1.62]`，占地 AABB = [0.47, 1.37] × [0.93, 1.87] [#call_00_XiedpNd8zTgu32b1rlw24850]。
- 相对门洞中心：`du = +0.7000 m`、`dv = +0.6700 m` [#call_00_XiedpNd8zTgu32b1rlw24850]。

| 判定项 | 结论 | 数值与出处 |
| --- | --- | --- |
| 左 / 右 | **右侧**（du>0，朝 +u 即右墙方向） | 0.7000 m [#call_00_XiedpNd8zTgu32b1rlw24850] |
| 前 / 后 | **后方**（dv>0，朝 +v 即后墙方向） | 0.6700 m [#call_00_XiedpNd8zTgu32b1rlw24850] |
| 平面斜距 | 未用工具直接求解 | 本次不报精确值（避免口算） |

## 2. 椅子到门扇、窗框、画框的最短三维表面距离（由近到远）
| 排序 | 目标 | 最短三维表面距离 | 出处 |
| --- | --- | --- | --- |
| 1（最近） | 门扇 p12 | 0.469970 m | [#call_01_ZBWgJ88fkLI5hB2tEwoM9479] |
| 2 | 窗框 p01 | 2.276666 m | [#call_02_vXumjjuW9pA5TENSh2MG8971] |
| 3（最远） | 画框 p07 | 3.848805 m | [#call_03_3nwPMU7EyoLjkQNZS5xp2239] |

三者拓扑均为 `separated`（无实体重叠、交点体积 0.000000000 m³），故上述数值即真实最小间隙 [#call_01_ZBWgJ88fkLI5hB2tEwoM9479][#call_02_vXumjjuW9pA5TENSh2MG8971][#call_03_3nwPMU7EyoLjkQNZS5xp2239]。

## 3. 门扇平面与门所在墙面的较小夹角
- 门扇 p12 与左墙 p05 的 `planar_angle = 65.0 deg`，两者最短表面距离 0.060345 m [#call_00_s7EtVKrx5aKhiH1rKux88070]。因此**较小夹角 = 65.0°** [#call_00_s7EtVKrx5aKhiH1rKux88070]。
- 交叉校核：p12 与门垛 p16 的面夹角为 25.0 deg、表面距离 0.008757 m [#call_01_eZzbjWcAgbL6Uu3DSrHu5862]；p12 与地板 p03 夹角为 90.0 deg、表面距离 0.010000 m、脚印重叠 0.0352 m² [#call_02_O7lSLWqLsPeZ9NivyEeR1132]，说明门扇竖直并绕竖轴自墙面转出约 25°，与 65.0° 互为余角，物理一致 [#call_00_s7EtVKrx5aKhiH1rKux88070][#call_01_eZzbjWcAgbL6Uu3DSrHu5862][#call_02_O7lSLWqLsPeZ9NivyEeR1132]。

## 4. 独立副本分支上绕「地板前左角局部原点」竖轴旋转 90°
### 4.1 操作与范围
- 从 `main` 派生独立分支 **`rot90`**（main 未被改动）[#call_00_yFh08txlMGxOPp0y8Ssb9194]。
- 仅对房间空间组 **g1** 的全部 14 个部件（p01–p10、p12、p14、p15、p16）施加刚体旋转：`axis_world=[0,1,0]`（竖直轴）、`pivot_world=[4.6, 0.0, 2.0]`（即 origin_front_left）、`rotation_deg=90`；逐件 `vol_diff=0.000000000`、`edge_diff=0.000000000`，刚体不变性成立 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260]。其它独立模型组 p11/p13/p17/p18 未被旋转 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260][#call_01_LJMfyGwgABlQzCKS4P5K5536]。
- 在 `rot90` 上重建局部坐标系：原点仍为 `origin_front_left = [4.6, 0.0, 2.0]`，净尺寸 4.8000 m × 4.0000 m × 3.0000 m，门洞 1.000 m × 2.100 m sill 0.000 m @ `uv=[0.0, 0.95]`，窗洞 1.400 m × 1.400 m sill 0.900 m @ `uv=[2.4, 4.0]`，g1 角色划分与旋转前一致 [#call_00_rOuR0FXGvu0VhAUsbFkc0892]；独立复核门洞特征仍为 1 个 1.00×2.10 m、sill 0.00 m [#call_00_oIvopFPHw8BWPwO5UUIG1247]。

### 4.2 世界坐标变化（旋转前 → 旋转后）
| 部件 | main 世界质心 | rot90 世界质心 | 出处 |
| --- | --- | --- | --- |
| 椅子 p15 | [5.3, 0.4504, 0.3232] | [2.92315, 0.450444, 1.3] | 前 [#call_00_XiedpNd8zTgu32b1rlw24850] / 后 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260] |
| 门扇 p12 | [5.0338, 1.025, 1.304] | [3.904048, 1.025, 1.566225] | 前 [#call_00_HxHwiIb9ealvk1Bi2jL44196] / 后 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260] |
| 门把手 p02 | [5.3609, 1.0, 1.2011] | [3.801142, 1.0, 1.239062] | 前 [#call_00_HxHwiIb9ealvk1Bi2jL44196] / 后 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260] |
| 地板 p03 | [7.0, -0.06, 0.0] | [2.6, -0.06, -0.4] | 前 [#call_00_HxHwiIb9ealvk1Bi2jL44196] / 后 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260] |
| 窗框 p01 | [7.0, 1.6, -2.1] | [0.5, 1.6, -0.4] | 前 [#call_00_HxHwiIb9ealvk1Bi2jL44196] / 后 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260] |

- **发生变化的世界坐标**：所有被旋转部件在世界 X 与 Z 方向的分量均改变（椅子 X 由 5.3 → 2.92315、Z 由 0.3232 → 1.3；门扇 X 由 5.0338 → 3.904048、Z 由 1.304 → 1.566225）[#call_00_XiedpNd8zTgu32b1rlw24850][#call_00_HxHwiIb9ealvk1Bi2jL44196][#call_00_oAGrzCbnjCmQ4R9Oqgev3260]。
- **保持不变的世界坐标**：竖直分量（世界 Y / up 轴）全部不变——椅子 Y 仍为 0.450444、门扇 Y 仍为 1.025、把手 Y 仍为 1.0、地板 Y 仍为 -0.06、窗框 Y 仍为 1.6 [#call_00_XiedpNd8zTgu32b1rlw24850][#call_00_HxHwiIb9ealvk1Bi2jL44196][#call_00_oAGrzCbnjCmQ4R9Oqgev3260]；枢轴点 [4.6, 0.0, 2.0] 亦为不动点 [#call_00_oAGrzCbnjCmQ4R9Oqgev3260]。

### 4.3 旋转前后相对位置、最短距离与夹角是否不变
| 指标 | main | rot90 | 是否不变 |
| --- | --- | --- | --- |
| 椅子相对门洞中心 du | +0.7000 m [#call_00_XiedpNd8zTgu32b1rlw24850] | +0.7000 m [#call_00_TXg2GL5crvQpU5bYS5tt8085] | 不变 |
| 椅子相对门洞中心 dv | +0.6700 m [#call_00_XiedpNd8zTgu32b1rlw24850] | +0.6700 m [#call_00_TXg2GL5crvQpU5bYS5tt8085] | 不变（仍右侧、后方） |
| 椅子→门扇 p12 最短距离 | 0.469970 m [#call_01_ZBWgJ88fkLI5hB2tEwoM9479] | 0.469970 m [#call_00_JUb0QikGFol3Wgrh892o1771] | 不变 |
| 椅子→窗框 p01 最短距离 | 2.276666 m [#call_02_vXumjjuW9pA5TENSh2MG8971] | 2.276666 m [#call_01_0ntC7IbDoiuLMrAVagCJ9794] | 不变 |
| 椅子→画框 p07 最短距离 | 3.848805 m [#call_03_3nwPMU7EyoLjkQNZS5xp2239] | 3.848805 m [#call_02_Po04jM5GHV9CKkFPimVM1190] | 不变 |
| 门扇与左墙夹角 | 65.0 deg [#call_00_s7EtVKrx5aKhiH1rKux88070] | 65.0 deg [#call_03_xN48AN3UV7pRXwouSDPY2150] | 不变 |
| 门扇与左墙最短距离 | 0.060345 m [#call_00_s7EtVKrx5aKhiH1rKux88070] | 0.060345 m [#call_03_xN48AN3UV7pRXwouSDPY2150] | 不变 |

结论：世界绝对坐标发生改变（水平分量绕竖轴旋转），但**全部局部相对量——椅子相对门洞的左右/前后关系及其 0.7000 m 与 0.6700 m 分量、三项最短表面距离、门扇与墙面 65.0° 较小夹角——均严格保持不变**，因为旋转是以房间局部原点为枢轴的刚体整体旋转 [#call_00_TXg2GL5crvQpU5bYS5tt8085][#call_00_JUb0QikGFol3Wgrh892o1771][#call_03_xN48AN3UV7pRXwouSDPY2150]。

## 5. 渲染与隔离视觉定性核查
- main 中性 iso 视图 `views/main_iso.png` [#call_00_dEkW1feFjmaeGuCc9OYA6303]；隔离视觉核查三项主张（门扇斜立于左墙门洞并向室内倾斜、椅子紧邻门扇位于室内侧、后墙有窗洞且右墙有挂画）全部 `agree` [#call_00_bC6ByydGrkgGnKC9K51c8090]。
- rot90 中性 iso 视图 `views/rot90_iso.png` [#call_01_U9JmUUhKZ5aWuSYLPLkl7002]；核查「旋转后仍保留门扇+椅子、窗洞与画框」「矩形脚印保持」「无部件脱离围合飞散」全部 `agree` [#call_00_TyowWDJulnW9qBfxKFfZ6392]。

## 6. 导出与独立子进程校验
- main 房间组导出 `room_main.glb`：passed=True、wt=True、boundary=0、non_manifold=0、dup_faces=0、体积 9.729118 m³（diff=0.000000）[#call_00_TGKv1IP2PXiW3eVg0g0x9532]。
- rot90 房间组导出 `room_rot90.glb`：passed=True、wt=True、boundary=0、non_manifold=0、dup_faces=0、体积 9.729118 m³（diff=0.000000），与 main 完全一致，证明旋转为严格刚体变换 [#call_00_rfrqe4S9V95X6olyElX58198]。

## 7. 假设与不确定项
- 门洞中心地面投影采用自动建图给出的门洞 `uv=[0.0, 0.95]`（门槛高度 0.000 m，未扣除门套/门框）[#call_00_ELXFYG4VeRLVLPVrfED02983][#call_00_RttPTWrdnLNCG4uI8wwo0370]。
- 房间名称/编号/功能：**unknown**（缺少相应元数据）[#call_00_ELXFYG4VeRLVLPVrfED02983]。
- 椅子「占地中心」采用 p15 占地区域（footprint）中心 `uv=[0.7, 1.62]`，与 OBB 质心水平投影一致 [#call_00_XiedpNd8zTgu32b1rlw24850]。
- 门扇夹角采用工具报告的平面夹角 65.0 deg（较小夹角）[#call_00_s7EtVKrx5aKhiH1rKux88070]。