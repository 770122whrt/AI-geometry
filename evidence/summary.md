# AI-Geometry 评测汇总

## 统一 21 工具 Agent 实盘

实盘存档共 **14/14** 通过（共核对 `1000` 处工具引用、`1631` 个报告小数）。通过状态沿用运行清单的验收标志，依据任务结束、报告溯源和启用视觉时的调用记录。题 02 和 03 的 A/C 子题各计一次运行。
详见[GLB 实盘汇总](final_live_glb/summary.md)。

| 输入格式 | 场景 | 通过/运行数 | 覆盖题数 |
|---|---|---:|---:|
| GLB | `standard` | 12/12 | 10 |
| IFC | `standard` | 1/1 | 1 |
| USD | `standard` | 1/1 | 1 |

| 运行 | 格式 / 场景 | 模型 | 状态 | 轮次 / 工具 / 视觉 | 引用数 / 已核对小数 | 证据 |
|---|---|---|---|---:|---:|---|
| `t01` | GLB / standard | `deepseek-chat` | PASS | 23 / 36 / 2 | 80 / 147 | [结果](final_live_glb/t01/result.json) · [报告](final_live_glb/t01/report.md) · [trace](final_live_glb/t01/trace.jsonl) |
| `t02a` | GLB / standard | `deepseek-chat` | PASS | 15 / 24 / 2 | 77 / 110 | [结果](final_live_glb/t02a/result.json) · [报告](final_live_glb/t02a/report.md) · [trace](final_live_glb/t02a/trace.jsonl) |
| `t02c` | GLB / standard | `deepseek-chat` | PASS | 7 / 14 / 2 | 42 / 70 | [结果](final_live_glb/t02c/result.json) · [报告](final_live_glb/t02c/report.md) · [trace](final_live_glb/t02c/trace.jsonl) |
| `t03a` | GLB / standard | `deepseek-chat` | PASS | 19 / 14 / 3 | 39 / 55 | [结果](final_live_glb/t03a/result.json) · [报告](final_live_glb/t03a/report.md) · [trace](final_live_glb/t03a/trace.jsonl) |
| `t03c` | GLB / standard | `deepseek-chat` | PASS | 17 / 22 / 2 | 67 / 115 | [结果](final_live_glb/t03c/result.json) · [报告](final_live_glb/t03c/report.md) · [trace](final_live_glb/t03c/trace.jsonl) |
| `t04` | GLB / standard | `deepseek-chat` | PASS | 15 / 17 / 2 | 56 / 98 | [结果](final_live_glb/t04/result.json) · [报告](final_live_glb/t04/report.md) · [trace](final_live_glb/t04/trace.jsonl) |
| `t05` | GLB / standard | `deepseek-chat` | PASS | 40 / 50 / 3 | 107 / 169 | [结果](final_live_glb/t05/result.json) · [报告](final_live_glb/t05/report.md) · [trace](final_live_glb/t05/trace.jsonl) |
| `t06` | GLB / standard | `deepseek-chat` | PASS | 32 / 35 / 3 | 103 / 129 | [结果](final_live_glb/t06/result.json) · [报告](final_live_glb/t06/report.md) · [trace](final_live_glb/t06/trace.jsonl) |
| `t07` | GLB / standard | `deepseek-chat` | PASS | 18 / 20 / 3 | 59 / 96 | [结果](final_live_glb/t07/result.json) · [报告](final_live_glb/t07/report.md) · [trace](final_live_glb/t07/trace.jsonl) |
| `t08` | GLB / standard | `deepseek-chat` | PASS | 37 / 38 / 2 | 77 / 138 | [结果](final_live_glb/t08/result.json) · [报告](final_live_glb/t08/report.md) · [trace](final_live_glb/t08/trace.jsonl) |
| `t09` | GLB / standard | `deepseek-chat` | PASS | 19 / 53 / 3 | 69 / 121 | [结果](final_live_glb/t09/result.json) · [报告](final_live_glb/t09/report.md) · [trace](final_live_glb/t09/trace.jsonl) |
| `t10` | GLB / standard | `deepseek-chat` | PASS | 27 / 32 / 4 | 75 / 143 | [结果](final_live_glb/t10/result.json) · [报告](final_live_glb/t10/report.md) · [trace](final_live_glb/t10/trace.jsonl) |
| `t10` | IFC / standard | `deepseek-chat` | PASS | 23 / 29 / 4 | 92 / 163 | [结果](final_live_ifc/t10/result.json) · [报告](final_live_ifc/t10/report.md) · [trace](final_live_ifc/t10/trace.jsonl) |
| `t04` | USD / standard | `deepseek-chat` | PASS | 20 / 29 / 3 | 57 / 77 | [结果](final_live_usd/t04/result.json) · [报告](final_live_usd/t04/report.md) · [trace](final_live_usd/t04/trace.jsonl) |

## B2 规则基线对照与扰动评测

说明：`B2` 规则基线的全部 10 个案例均可通过 `python -m aigeo run <t04|t05|t09> --b2` 或 `python tools/run_replay_all.py` 在本地离线重跑（无需 API Key）；对应实盘配对可经 `python tools/run_live_eval.py` 重跑。注意 `t05 / standard`（4.8 m 标准房，右移修复门距 `1.0700 m`）与 `t05 / narrow_room`（1.20 m 窄房变体，纵深退避门距 `1.5036 m`）分属不同房间尺度场景。

| 题目与场景 | 验收项和参考 | B2 | Ours | 调用步数、耗时、失败原因 |
|---|---|---|---|---|
| `t01` / `yaw33_translate` | rel_invariance<=1mm/0.1deg, world_err<=1mm, xcheck<=1mm | — | ✓ `t01_yaw33_translate` [scripted] | Ours: 3 turns, 3.0s |
| `t03a` / `area_1_2` | cube=15.625m3, sphere_err<0.3%, h_ideal=0.21385m | — | ✓ `t03a_area_1_2` [scripted] | Ours: 2 turns, 0.577s |
| `t04` / `rewrite_01` | thr=1.00m, door=fail | ✗ `t04_rewrite_01_b2` | ✓ `t04_rewrite_01_live` [agent] (d=0.4700m) | Ours: 9 turns, 48.142s · B2: 0.459s · B2 err: template_parse_failed |
| `t04` / `rewrite_02` | thr=1.20m, door=fail | ✗ `t04_rewrite_02_b2` | ✓ `t04_rewrite_02_live` [agent] (d=0.4700m) | Ours: 6 turns, 37.29s · B2: 0.461s · B2 err: template_parse_failed |
| `t04` / `rewrite_03` | thr=1.00m, door=fail | ✗ `t04_rewrite_03_b2` | ✓ `t04_rewrite_03_live` [agent] (d=0.4700m) | Ours: 5 turns, 23.21s · B2: 0.459s · B2 err: template_parse_failed |
| `t04` / `standard` | thr=1.00m, door=fail | ✓ `t04_standard_b2` (d=0.4700m) | ✓ `t04_standard_live` [agent] (d=0.4700m) | Ours: 8 turns, 39.206s · B2: 0.492s |
| `t05` / `narrow_room` | t05 (narrow_room, thr=1.00m): repairs pass | ✗ `t05_narrow_room_b2` | ✓ `t05_narrow_room_live` [agent] | Ours: 13 turns, 40.389s · B2: 0.156s · B2 err: b2_fixed_right_shift_violated_bounds_or_wall |
| `t05` / `standard` | t05 (standard, thr=1.00m): repairs pass | ✓ `t05_standard_b2` | ✓ `t05_standard_live` [agent] | Ours: 12 turns, 52.421s · B2: 0.649s |
| `t05` / `threshold_1_30` | t05 (threshold_1_30, thr=1.30m): repairs pass | ✓ `t05_threshold_1_30_b2` | ✓ `t05_threshold_1_30_live` [agent] | Ours: 9 turns, 45.5s · B2: 0.669s |
| `t07` / `cut_0_75` | cube=18.750m3, cap_ideal=2.94524m2, vol_ideal=2.86342m3 (<0.3%) | — | ✓ `t07_cut_0_75` [scripted] | Ours: 4 turns, 3.269s |
| `t09` / `floating_unknown` | t09 (floating_unknown): pure-geometry roles + host walls + room_params ±1mm | ✗ `t09_floating_unknown_b2` | ✓ `t09_floating_unknown_live` [agent] | Ours: 18 turns, 106.772s · B2: 0.627s · B2 err: b2_misclassified_floating_frame_without_host_wall |
| `t09` / `merged_mesh` | t09 (merged_mesh): pure-geometry roles + host walls + room_params ±1mm | ✗ `t09_merged_mesh_b2` | ✓ `t09_merged_mesh_live` [agent] | Ours: 16 turns, 89.589s · B2: 0.649s · B2 err: b2_no_region_splitting_for_merged_mesh |
| `t09` / `standard` | t09 (standard): pure-geometry roles + host walls + room_params ±1mm | ✓ `t09_standard_b2` | ✓ `t09_standard_live` [agent] | Ours: 24 turns, 124.182s · B2: 0.589s |

## 成对统计
- 汇总总样例数：`13`（已成对 `10` · 仅 B2 待 live 配对 `0` · 仅 Ours 无 B2 对照 `3`）
- 已成对样例分布 — 两边都通过：`4` · 只有 Agent 通过：`6` · 只有 B2 通过：`0` · 两边都失败：`0`

| 成对样例 | B2 通过 | Ours 通过 |
|---|---:|---:|
| 全部 | 4/10 | 10/10 |
| 标准场景 | 3/3 | 3/3 |
| 规则、尺度或拓扑扰动 | 1/7 | 7/7 |

单独验收的扰动通过 **3/3**。

## B0 硬编码探针与隔离视觉诊断

- B0 门距探针在匿名化、33° 偏航加平移两种条件下通过 **0/2**，Ours 几何测量通过 **2/2**。参考 0.4700 m，B0 匿名化状态为 `CRASH: KeyError('C040') under anonymous deserialization`，偏航后得到 4.7229 m。Ours 的合成 Z-up 门距为 0.4700 m。 [探针结果](probes/b0_vs_ours_demo.json)
- VLM-only 整题通过率暂无可计分的同题对照记录。
- 隔离视觉以渲染图和候选断言为输入。历史实盘评估 **12/12** 个案例，检出 **5/6** 个注入错误，误报 **0/6** 个正确案例。 [注入实验结果](d6_vision_injection_live/vision_injection_report.json)
