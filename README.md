# AI-Geometry：可验证的三维空间理解与精确几何编辑

AI-Geometry 从脱敏的 GLB、USD 和 IFC 网格读取几何，回答空间关系问题、检查规则，并在独立副本上编辑和重新验证模型。仓库完整覆盖 `AI + GEOMETRY / 2026` 赛题的 10 道任务，包括房间语义重建与家具合规摆放、尺寸/面积/体积与接触拓扑测量、参数化约束联动与网格布尔封口、门扇连续扫掠求交，以及火箭异形三插脚与发射台精密防撞对接。 [赛题与测量口径](docs/tasks/ai_geometry_2026_tasks.md)

---

## 演示视频与动态交互展厅（Showcase）

仓库在 [`showcase/`](showcase/) 目录下直接交付**正式演示视频**与**零依赖双击即开的动态三维交互展厅**（包含「13 页交互式 3D 汇报幻灯片」与「10 题全量动态 3D 演算台」双模式一键切换）：

| 交付物 | 访问 / 打开方式 | 内容说明 |
|---|---|---|
| **正式演示视频（4分30秒 · 1080p）** | [`showcase/AI_Geometry_Hackathon_Demo_4m30s.mp4`](showcase/AI_Geometry_Hackathon_Demo_4m30s.mp4) | 聚焦展示 `deepseek-chat` 零死代码自主编排 21 个通用几何算子、`fork_branch` 多分支沙盒试错、隔离视觉复核，以及 `Task 01`–`Task 10` 全题闭环与跨界零改代码泛化。 |
| **单文件离线动态交互展厅（双击即开 · 4.05 MB）** | 下载 [`showcase/AI_Geometry_Interactive_Showcase.html`](showcase/AI_Geometry_Interactive_Showcase.html) 后用 Chrome / Edge 直接双击打开 | **无需安装 Python / Node.js 或启动本地服务**。单文件内嵌全部 13 个真实水密 `.glb` 三维模型与 WebGL 引擎：<br>• **模式 ① 交互式 3D 汇报幻灯片（13 页）**：支持鼠标拖拽旋转 3D 几何体、分步推演、`G` 键全局鸟瞰、`A` 键呼出深度技术备查库；<br>• **模式 ② 10 题全量动态 3D 演算台**：支持任意拖动 `00:00–04:30` 时间轴、点选 `T01`–`T10` 章节实时查看三维变换、LLM 推理要点与 `[#call_id]` 算子溯源。 |
| **在线交互展厅（GitHub Pages）** | <https://770122whrt.github.io/AI-geometry/> | 推送 `main` 后由 [`.github/workflows/pages.yml`](.github/workflows/pages.yml) 自动构建部署，浏览器点击即看（同含 13 页 3D 幻灯片与 10 题动态演算台）。 |

---

## 系统分工

| 层 | 职责 |
|---|---|
| 确定性几何内核 | 读取世界坐标下的匿名网格，测量距离、面积、体积和截面，执行变换、布尔编辑与导出复核。 |
| 显式空间地图 | 保存房间局部坐标系、贯通开口、部件关系、围合归属、规则余量和几何分支。Task 09 产出的 `spatial_map.json` 可供后续房间题使用。 |
| 统一 Agent | 主推理 `deepseek-chat`（`thinking=false`）通过同一组 21 个通用工具选择测量对象、验证角色假设、把题面要求转成约束、安排编辑与复验，并从工具记录引用数值。隔离的单轮视觉模型 `deepseek-flash` 给出定性复核，几何工具裁决分歧。 |

模块按 `io → kernel → facts → spatial_map → agent → tasks` 单向依赖。导入时剥离对象名称、材质与层级，导出 GLB 统一到 `+Y` 朝上，并在校验记录中保存坐标映射。

---

## 赛题 Brief 1–3 与验证结果

- **输入变化（Brief 1）**。验证覆盖改写指令、净距阈值与房间宽度变化、刚体变换、合并网格、悬空未知部件，以及同一物理场景的三种文件格式（GLB / USD / IFC）。
- **AI 承担的工作（Brief 2）**。例如 Task 09 中，Agent 用开口与墙体接触证据区分窗和画框，选择检查项并记录可复用的空间图。摆放修复中，Agent 选择分支和动作并调用工具复验，位移、净距和碰撞由几何算子计算。
- **相对已有方法的结果（Brief 3）**。B2 在三个标准样例上与 Agent 同为 3/3。七个成对扰动上，B2 为 1/7，Agent 为 7/7。优势出现在本次测试的指令适配、可行位置调整、网格拆分和未知项处理。

| 评测 | 可核对结果 | 范围 |
|---|---|---|
| 统一 Agent 实盘 | **14/14** 通过验收与同版本回放 | GLB **12/12**，覆盖 10 题（02 和 03 各有 A/C 两个子题）。另有 USD Task 04 **1/1**、IFC Task 10 **1/1**。详见 [实盘与基线总表](evidence/summary.md) · [GLB 12 题明细](evidence/final_live_glb/summary.md)。 |
| 离线跨格式几何校验 | GLB **5/5**、USD **5/5**、IFC **5/5** | 对照房间局部尺度、椅子门距与规则、球体测量、装配配准等确定性指标。 |
| B2 规则脚本 vs. Ours | **4/10 vs. 10/10** | Task 04/05/09 成对评测（历史记录，V3 前版本录制，仅保留结果摘要）。扰动子集 **1/7 vs. 7/7**，含改写、窄房间、阈值变化、合并网格与悬空部件。 |
| B0 硬编码门距 vs. Ours | **0/2 vs. 2/2** | 匿名化与偏航 33° 加平移的门距探针。 |
| 离线独立扰动 | **3/3** | Task 01 刚体旋转/平移、Task 03A 改截面面积、Task 07 改切割高度（离线确定性记录）。 |
| 视觉复核与诊断 | 实盘 **99** 项判断（**84** 一致 / **13** 分歧 / **2** 存疑）；注入检出 **5/6**、误报 **0/6** | 14 条实盘共 38 次隔离视觉调用，15 处分歧或存疑均由几何工具复核裁决并写入报告（如 `t03a` 纠正了 Agent“球径约等于棱长”的定性误述）。注入实验为 V3 前历史记录（12 样例摘要）；VLM-only 整题对照暂无可计分记录。 |

上述 **14/14 统一 Agent 实盘**要求任务正常结束、`[#call_id]` 小数溯源核对通过、启用视觉时完成隔离复核，且录制轨迹在当前提交上通过 `--replay` 哈希一致性重算（历史成对评测与注入实验仅保留结果摘要，不在当前提交回放范围内）。最终报告、轨迹、视角图与导出模型（Task 06/07/10）保存在纳入版本管理的 [`evidence/`](evidence/summary.md)。 [B0 复算脚本](tools/demo_b0_hardcoded_fail.py)

### 10 道赛题实盘证据快速索引

| 题号 | 核心考察点 | 实盘轮次 / 工具调用 | 归档报告与完整轨迹 |
|---|---|---:|---|
| **Task 01** | 椅子方位测距、门扇夹角与 90° 刚体旋转不变性 | 23 轮 / 36 次 | [报告](evidence/final_live_glb/t01/report.md) · [trace](evidence/final_live_glb/t01/trace.jsonl) |
| **Task 02** | 球方五位置体积占比（A）& 椅脚面接触辨析（C） | 15+7 轮 / 24+14 次 | [02A 报告](evidence/final_live_glb/t02a/report.md) · [02C 报告](evidence/final_live_glb/t02c/report.md) |
| **Task 03** | 球 1 m² 截面高度反解（A）& 房间净尺寸与地板扣重（C） | 19+17 轮 / 14+22 次 | [03A 报告](evidence/final_live_glb/t03a/report.md) · [03C 报告](evidence/final_live_glb/t03c/report.md) |
| **Task 04** | 家具四项规则审查与口语改写 / 跨格式（GLB & USD） | 15 / 20 轮 | [GLB 报告](evidence/final_live_glb/t04/report.md) · [USD 报告](evidence/final_live_usd/t04/report.md) |
| **Task 05** | 三状态沙盒比选与窄房间自适应避障平移修复 | 40 轮 / 50 次 | [报告](evidence/final_live_glb/t05/report.md) · [trace](evidence/final_live_glb/t05/trace.jsonl) |
| **Task 06** | 四态连续改模：单侧扩宽、等面积圆窗重塑与回调居中 | 32 轮 / 35 次 | [报告](evidence/final_live_glb/t06/report.md) · [导出模型](evidence/final_live_glb/t06/t06_room_5_4m_circle.glb) |
| **Task 07** | 正方体拉高 3 m 与球底 0.5 m 平面切封口水密复验 | 18 轮 / 20 次 | [报告](evidence/final_live_glb/t07/report.md) · [导出模型](evidence/final_live_glb/t07/t07_sphere_cut.glb) |
| **Task 08** | 几何反推真实门轴与 0°→90° 二分加密扫掠碰撞（0.1°） | 37 轮 / 38 次 | [报告](evidence/final_live_glb/t08/report.md) · [trace](evidence/final_live_glb/t08/trace.jsonl) |
| **Task 09** | 零元数据盲识件、开口穿墙判别、粘连切分与未知拒答 | 19 轮 / 53 次 | [报告](evidence/final_live_glb/t09/report.md) · [spatial_map](evidence/final_live_glb/t09/spatial_map.json) |
| **Task 10** | 火箭三异形插脚截面指纹配准与 47 步防撞下降（GLB & IFC） | 27 / 23 轮 | [GLB 报告](evidence/final_live_glb/t10/report.md) · [IFC 报告](evidence/final_live_ifc/t10/report.md) |

---

## 完整复现指南（Reproduction Guide）

### 1. 零环境配置：浏览动态 3D 幻灯片与 10 题演算台

- **离线单文件方式（推荐）**：直接用 Chrome 或 Edge 打开 [`showcase/AI_Geometry_Interactive_Showcase.html`](showcase/AI_Geometry_Interactive_Showcase.html)。
  - 在**幻灯片模式**下：使用 `←` / `→` 或 `Space` 翻页与推进步骤，按 `G` 呼出全页总览，按 `A` 打开深度技术备查库，按 `V` 或右上角「`10题演算台`」切换至动态演算台。
  - 在**10 题动态 3D 演算台模式**下：按 `Space` 播放/暂停，拖动底部进度条或点击 `T01`–`T10` 胶囊即时跳转对应赛题，点击左下角「`返回 13 页交互 PPT`」切回幻灯片。
- **在线方式**：直接访问 <https://770122whrt.github.io/AI-geometry/>。

### 2. 无需 API Key：运行离线确定性测试与实盘轨迹回放（约 5 分钟）

环境要求：**Python 3.12+**（Windows PowerShell 示例；测试会自动从只读资产包 `asset/` 提取临时沙箱副本并在结束后清理）：

```powershell
# 1) 创建虚拟环境并安装全部几何与多格式（GLB / USD / IFC）依赖
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,formats]"

# 2) 运行全量单元测试与 10 道任务级确定性几何验收测试（无需任何 API Key）
.\.venv\Scripts\pytest.exe tests/unit tests/tasks -q

# 3) 对归档实盘轨迹做离线确定性回放与哈希一致性复核（示例：Task 09 与 Task 10）
.\.venv\Scripts\python.exe -m aigeo unified t09 --replay evidence/final_live_glb/t09/trace.jsonl --out-root outputs/replay_check
.\.venv\Scripts\python.exe -m aigeo unified t10 --replay evidence/final_live_glb/t10/trace.jsonl --out-root outputs/replay_check

# 4) 复现 B0 硬编码脚本在匿名化与刚体偏航下的崩溃/失效对比探针
.\.venv\Scripts\python.exe tools/demo_b0_hardcoded_fail.py
```

### 3. 配置 `DEEPSEEK_API_KEY`：从零重跑 10 题 Live Agent 实盘

复制 [`.env.example`](.env.example) 为 `.env` 并填入 `DEEPSEEK_API_KEY` 后，可完整重跑新一轮 Live 实盘（输出写入本地忽略目录 `outputs/`，不会覆盖 `evidence/` 归档）：

```powershell
# 重跑 GLB 全部 12 个子任务（覆盖 Task 01 – Task 10）
.\.venv\Scripts\python.exe -m aigeo unified all --format glb --live --max-turns 60 --out-root outputs/v3_live_glb

# 重跑跨格式 USD（Task 04）与 IFC（Task 10）实盘
.\.venv\Scripts\python.exe -m aigeo unified t04 --format usd --live --out-root outputs/v3_live_usd
.\.venv\Scripts\python.exe -m aigeo unified t10 --format ifc --live --out-root outputs/v3_live_ifc

# 汇总生成评测报表
.\.venv\Scripts\python.exe -m aigeo summary
```

### 4. 前端交互展厅源码启动与单文件重新打包（可选）

交互式幻灯片与 10 题动态演算台源码位于 [`presentation/`](presentation/)（Node.js 20+）：

```powershell
cd presentation
npm install

# 启动本地开发热更新服务（http://127.0.0.1:5173/）
npm run dev

# 重新编译并打包输出零依赖单文件 showcase/AI_Geometry_Interactive_Showcase.html
npm run build:single
```

---

## 使用边界

- 匿名网格可以支持“椅子在几何围合组 `g1` 内”的判断。房间名称、编号与功能在缺少对应元数据时为 `unknown`。
- 连通分量拆分识别彼此分离的网格。可选平面模式可分解有明确正交板件证据的闭合焊合外壳。完全焊死且缺少可辨几何分界的零件仍无法恢复原对象身份。
- 开口壳体可测表面间距，交叉时实体穿入体积可能无法判定。旋转扫掠对可证明安全的区间做排除，极值和重叠边界仍受实测姿态与容差约束。
- 软件剖面渲染（`slice`）在多物体同切或嵌套局部聚焦时可能裁切外围轮廓或细微环隙（如 `t03a` 正方体低高程截面、`t10` 销孔间隙局部表现），相关定性分歧统一由精确几何切片与距离算子终裁。

---

## 仓库导航

- `showcase/`：正式 `4m30s` 1080p 演示视频与 `4.05 MB` 零依赖单文件动态三维交互展厅 HTML。
- `presentation/`：交互式 3D 汇报幻灯片与 10 题动态演算台的 React + Three.js 前端工程源码。
- `src/aigeo/` 与 `tests/`：确定性几何内核、显式空间图、21 原语统一 Agent 实现与自动化测试集。
- `evidence/`：14/14 实盘轨迹（`trace.jsonl`）、`[#call_id]` 溯源报告、渲染视图与导出模型归档。
- `asset/`：官方只读三维模型资产 ZIP。
- `docs/tasks/`：[赛题全量规范与测量口径汇编](docs/tasks/ai_geometry_2026_tasks.md)。
