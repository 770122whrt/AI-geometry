# AI-Geometry Grand Unified Live Evaluation Summary (Tasks 01–10)

- **Architecture**: Single unified 21-tool low-level geometry Agent (distinct registered toolsets across all 12 runs = **1**)
- **LLM**: Live `deepseek-chat` (`DEEPSEEK_API_KEY`)
- **Vision**: Strictly isolated one-shot `deepseek-flash` (`render_view` + `visual_check`)
- **AI-to-AI Chaining**: Live `t09` built `spatial_map.json` from zero metadata, consumed by downstream room tasks (`t01`, `t02c`, `t03c`, `t04`, `t05`, `t06`, `t08`)

| Run | Task | Model | Passed | Turns | Calls | Tools Used | Citations / Verified Decimals | Vision Checks (agree/disagree/unsure) | Chained `spatial_map` | Elapsed |
|---|---|---|:---:|---:|---:|---:|---:|---:|:---:|---:|
| `t01` | Task 01 | C | PASS | 23 | 36 | 14/21 | OK (80/147) | 2 (6/0/0) | Yes | 107.1s |
| `t02a` | Task 02 (Model A) | A | PASS | 15 | 24 | 9/21 | OK (77/110) | 2 (6/0/0) | No | 144.8s |
| `t02c` | Task 02 (Model C) | C | PASS | 7 | 14 | 8/21 | OK (42/70) | 2 (5/0/0) | Yes | 50.2s |
| `t03a` | Task 03 (Model A) | A | PASS | 19 | 14 | 7/21 | OK (39/55) | 3 (4/2/1) | No | 130.1s |
| `t03c` | Task 03 (Model C) | C | PASS | 17 | 22 | 11/21 | OK (67/115) | 2 (6/0/0) | Yes | 238.8s |
| `t04` | Task 04 | C | PASS | 15 | 17 | 11/21 | OK (56/98) | 2 (5/0/0) | Yes | 93.8s |
| `t05` | Task 05 | C | PASS | 40 | 50 | 14/21 | OK (107/169) | 3 (8/0/0) | Yes | 287.8s |
| `t06` | Task 06 | C | PASS | 32 | 35 | 14/21 | OK (103/129) | 3 (7/1/0) | Yes | 220.2s |
| `t07` | Task 07 | A | PASS | 18 | 20 | 10/21 | OK (59/96) | 3 (6/1/0) | No | 138.6s |
| `t08` | Task 08 | C | PASS | 37 | 38 | 14/21 | OK (77/138) | 2 (6/0/0) | Yes | 522.2s |
| `t09` | Task 09 | C | PASS | 19 | 53 | 14/21 | OK (69/121) | 3 (6/3/0) | No | 215.1s |
| `t10` | Task 10 | B | PASS | 27 | 32 | 15/21 | OK (75/143) | 4 (8/2/0) | No | 195.8s |

## Totals
- **Pass Rate**: **12 / 12** (all 10 official tasks covered)
- **Identical Toolset Parity**: **1** unified toolset (21 tools)
- **Total Verified Provenance Numbers**: **1391** numbers across **851** `[#call_id]` citations
- **Total Isolated Vision Checks**: **31** one-shot `deepseek-flash` calls

## Key Conclusions Extracted by Live DeepSeek
- **`t01` (Task 01)**: 椅子在门洞中心投影右侧 0.7000 m、后方 0.6700 m；到门扇/窗框/画框最短距离 0.469970/2.276666/3.848805 m；门扇与墙面较小夹角 65.0°；房间组 g1 绕局部原点竖轴旋转 90° 后世界水平坐标改变但相对位置、最短距离与夹角全部不变（体积 9.729118 m³ 一致）。
- **`t02a` (Task 02 (Model A))**: 球与正方体在 5 个球心距离位置的关系全部由 measure_relation 测得并视觉核对：0/0.25/0.75/2.25/2.75 m 分别对应严格内部、内切、部分相交、外切、分离。
- **`t02c` (Task 02 (Model C))**: 模型 C：椅子 (p15) 仅与地板 (p03) 存在真实面接触；与左墙、后墙、右墙、门扇 (p12) 全部为分离（无面接触、无实体重叠）。
- **`t03a` (Task 03 (Model A))**: Model A（g2）：正方体边长 2.5 m、球 R=1.000000 m；网格与理想解误差远小于规定容差，A=1 m² 截面网格高 0.174681 m，解析 0.174355 m，二者高度一致。
- **`t03c` (Task 03 (Model C))**: Model C 房间净宽 4.800 m × 净深 4.000 m × 墙高 3.000 m，墙厚 0.200 m；门洞 1.000×2.100 m、窗洞 1.400×1.400 m（窗台 0.900 m）；地板顶面积 19.200 m²，椅子投影占地 0.230 m²，剩余 18.970 m²。
- **`t04` (Task 04)**: Model C 家具合规审查：家具数量通过、占地通过、穿墙通过；距门距离不通过（椅子 p15 距左墙门洞仅 0.4700 m < 1.000 m）。
- **`t05` (Task 05)**: Model C：位置 2 与位置 3 四项规则全通过，位置 1 门洞净距仅 0.4700 m 未通过；位置 1 向右(+u)平移 0.60 m 至 u=1.30 后四项全通过（门距 1.0700 m）。因位移最小（0.9000 m < 0.9276 m），推荐位置 2。
- **`t06` (Task 06)**: 同一 t06 分支上完成 4.8→6.0 m 加宽、等面积圆窗替换、再缩至 5.4 m 三步联动；圆窗自动居中（左右边距各 1.9100 m，误差 0.000000 m），18 部件全水密，GLB 导出经独立子进程验证通过（0 边界/非流形边、0 重复面、体积守恒 10.337871 m³）。
- **`t07` (Task 07)**: 分支1将正方体(p11)顶面抬高0.5m得2.5×2.5×3.0m长方体(vol 15.625→18.750, area 37.5→42.5)；分支2将球(p17,R=1)沿h=0.5m切平保上(vol 4.185→3.531, cap area 2.3536)，与解析球冠公式吻合；两GLB独立重读均水密、边界/非流形/重复面=0、体积偏差0。
- **`t08` (Task 08)**: 状态1（椅子原位）门扇扫掠全程无接触，最小净距 0.083528 m；状态2（椅子中心 u=0.55, v=0.95）首次接触角 20.9°，实体重叠区间 20.99°–77.12°。
- **`t09` (Task 09)**: 全部 18 个匿名网格已用纯几何证据识别：房间 g1 含地板/左墙/后墙/右墙、门组件（门扇+把手+两根全等竖梃+过梁）、窗组件（窗框+玻璃）、画框+画板、椅子；g2/g3 的 4 个网格为房外独立模型，标为 unknown。
- **`t10` (Task 10)**: 纯几何识别出发射台 p18（顶部 3 个非对称内凹孔）与火箭 p13（底部承托面伸出 3 个非对称插脚），多项式锚点剪枝配准得唯一解；两阶段对接全程零穿插，终态承托面贴合间隙 0 mm、实体零穿入、体积与边长不变，三销严格落入三孔并留有径向间隙；两个 GLB 均通过独立子进程水密/0 破洞/0 重复面/体积不变检验。
