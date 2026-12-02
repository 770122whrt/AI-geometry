# AI-Geometry：可验证的三维空间理解与精确几何编辑

AI-Geometry 从脱敏的 GLB、USD 和 IFC 网格读取几何，回答空间关系问题、检查规则，并在独立副本上编辑和重新验证模型。仓库完整覆盖 `AI + GEOMETRY / 2026` 赛题的 10 道任务，包括房间语义重建与家具合规摆放、尺寸/面积/体积与接触拓扑测量、参数化约束联动与网格布尔封口、门扇连续扫掠求交，以及火箭异形三插脚与发射台精密防撞对接。 [赛题与测量口径](docs/tasks/ai_geometry_2026_tasks.md)

---

## 演示视频与交互式三维展厅（Showcase）

仓库在 [`showcase/`](showcase/) 目录下提供演示视频与单文件离线三维交互展厅（包含「13 页交互式 3D 幻灯片」与「10 题动态 3D 演算台」两种浏览模式）：

| 交付物 | 访问 / 打开方式 | 内容说明 |
|---|---|---|
| **演示视频（4分30秒 · 1080p）** | [`showcase/AI_Geometry_Hackathon_Demo_4m30s.mp4`](showcase/AI_Geometry_Hackathon_Demo_4m30s.mp4) | 展示 `deepseek-chat` 编排 21 个通用几何算子、`fork_branch` 多分支沙盒试算、隔离视觉复核，以及 `Task 01`–`Task 10` 实盘过程与赛题外场景测试（注：视频渲染时间早于本轮文档勘误，Task 03A 截面高与 Task 05 变体数值口径请以本页下方「数值口径与变体对照」及归档报告为准）。 |
| **单文件离线三维交互展厅（双击即开）** | 下载 [`showcase/AI_Geometry_Interactive_Showcase.html`](showcase/AI_Geometry_Interactive_Showcase.html) 后用 Chrome / Edge 直接打开 | **无需本地启动后端服务**。单文件内嵌 13 个水密 `.glb` 三维模型与 WebGL 视图：<br>• **模式 ① 交互式 3D 幻灯片（13 页）**：支持拖拽旋转 3D 几何体、分步推演、`G` 键全局总览、`A` 键打开技术参数与适用边界附录；<br>• **模式 ② 10 题动态 3D 演算台**：支持拖动时间轴、点选 `T01`–`T10` 章节查看三维变换、工具调用步骤与 `[#call_id]` 溯源摘要。 |
| **在线交互展厅（GitHub Pages）** | <https://770122whrt.github.io/AI-geometry/> | 推送 `main` 后由 [`.github/workflows/pages.yml`](.github/workflows/pages.yml) 自动构建部署，内容与离线单文件展厅同步。 |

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

- **输入变化（Brief 1）**。验证覆盖改写指令、净距阈值与房间宽度变化、刚体变换、合并网格、悬空未知部件，以及同一物理场景的三种文件格式（GLB / USD / IFC）与两个赛题外场景（双门洁净室、6 销 8 孔快换工装）。
- **AI 承担的工作（Brief 2）**。例如 Task 09 中，Agent 调用开口与墙体接触算子区分窗和画框，选择检查项并记录可复用的空间图。摆放修复中，Agent 创建分支、选择候选动作并调用工具复验，精确位移、净距和碰撞由确定性几何算子计算。
- **相对已有方法的结果（Brief 3）**。在三个未扰动的标准样例上，规则脚本 `B2` 与 Agent **持平（同为 3/3）**，且 `B2` 单次耗时 `< 1 s`（实盘 Agent 需 `39–124 s`）。在七个成对扰动变体（口语改写、窄房间、阈值变化、合并网格、悬空未知部件）上，`B2` 为 `1/7`，Agent 为 `7/7`。

| 评测 | 可核对结果 | 范围与复现说明 |
|---|---|---|
| 统一 Agent 官方实盘 | **14/14** 通过验收与同版本回放 | GLB **12/12**（覆盖全部 10 题，02 和 03 各含 A/C 两个子题），另有 USD Task 04 **1/1**、IFC Task 10 **1/1**。共核对 `1,000` 处引用、`1,631` 个小数。详见 [实盘与基线总表](evidence/summary.md) · [GLB 12 题明细](evidence/final_live_glb/summary.md)。 |
| 赛题外（OOD）实盘 | **2/2** 通过验收与子进程水密重读 | 封闭双门洁净室（42 轮 / 261 个小数溯源）与 6 销 8 孔快换工装（35 轮 / 260 个小数溯源）。连同官方 14 条实盘共 **16/16**（累计核对 `2,152` 个小数），见 [`authenticData.json`](presentation/src/data/authenticData.json) 与 [`run_ood_generalization.py`](presentation/scripts/run_ood_generalization.py)。 |
| 离线跨格式几何校验 | GLB **5/5**、USD **5/5**、IFC **5/5** | 对照房间局部尺度、椅子门距与规则、球体测量、装配配准等确定性指标（`pytest tests/tasks`）。 |
| B2 规则脚本 vs. Ours | **4/10 vs. 10/10**（标准 **3/3 平**，扰动 **1/7 vs. 7/7**） | `B2` 规则基线的全部 10 个案例均可通过 `python tools/run_replay_all.py` 或 `--b2` 离线重跑（无需 API Key）；Live 配对可通过 [`tools/run_live_eval.py`](tools/run_live_eval.py) 重跑。 |
| B0 硬编码门距 vs. Ours | **0/2 vs. 2/2** | 匿名化与偏航 33° 加平移的门距探针，可直接离线运行 [`tools/demo_b0_hardcoded_fail.py`](tools/demo_b0_hardcoded_fail.py)。 |
| 离线独立扰动 | **3/3** | Task 01 刚体旋转/平移、Task 03A 改截面面积（`1.2 m²`）、Task 07 改切割高度（`0.75 m`），包含在 [`tools/run_replay_all.py`](tools/run_replay_all.py) 中。 |
| 视觉复核与误差注入 | 实盘 **99** 项判断（**84** 一致 / **13** 分歧 / **2** 存疑）；注入检出 **5/6**、误报 **0/6** | 14 条官方实盘共 38 次隔离视觉调用，15 处分歧或存疑均由几何工具复核裁决并写入报告（如 `t03a` 纠正了“球径约等于正方体棱长”的定性误述，`t10` 排除了局部切片渲染漏画外框的假阳性）。12 样例误差注入可经 `python -m aigeo run vision_injection` 重跑；未建立独立 VLM-only 整题基线。 |

### 数值口径与跨场景变体对照说明

为便于核对报告、评测表与交互展厅中的数值，以下列出容易混淆的场景变体与测量基准约定：

- **Task 01 横向偏移基准面约定**：椅子占地中心相对门洞中心的横向偏移按**左墙内表面（`u = 0`）**测量为 **`+0.7000 m`**（见 [`t01/report.md`](evidence/final_live_glb/t01/report.md)）；左墙厚度为 `0.200 m`，若改按**墙体厚度中心面（`u = -0.1000 m`）**起算则对应 `+0.8000 m`。
- **Task 03A 球 `1 m²` 截面高度**：官方球体（`R = 1.0000 m`）下半区截面积为 `1.0000 m²` 处距球底高度，三角网格实测解为 **`0.1747 m`**（`0.174681 m`），理想球解析解为 **`0.1744 m`**（`0.174355 m`，见 [`t03a/report.md`](evidence/final_live_glb/t03a/report.md)）。
- **Task 05 标准房 vs. 窄房扰动变体的修复门距**：
  - **官方标准房间（净宽 `4.80 m`，[`final_live_glb/t05/report.md`](evidence/final_live_glb/t05/report.md)）**：位置 1 向右（`+u`）平移 `0.60 m` 修复后门洞净距为 **`1.0700 m`**（备选纯 `+v` 向后平移修复为 `1.0779 m`）；三候选位置中最优为位置 2（门距 `1.3700 m`）。
  - **`1.20 m` 窄房扰动变体（`t05 / narrow_room`，[`t05_narrow_room_live/result.json`](evidence/t05_narrow_room_live/result.json)）**：因净宽缩至 `1.20 m`，固定向右平移会穿出右墙，Agent 改沿纵深（`+v`）退避修复后门洞净距为 **`1.5036 m`**。
- **门扇扫掠干涉角度（官方房间 vs. 赛题外洁净室）**：官方 `Task 08` 状态 2 中门扇首次接触椅子角度为 **`20.9°`**（重叠区间 `20.99°–77.12°`）；幻灯片第 8 页赛题外「双门洁净室」中侧门接触实验推车的角度为 **`28.5°`**（重叠区间 `28.57°–75.52°`）。
- **报告小数溯源统计范围**：官方 GLB 12 条实盘共核对 **`1,391`** 个小数（`851` 处引用）；计入 USD `t04`（`77` 个）与 IFC `t10`（`163` 个）后，14 条官方实盘共 **`1,631`** 个小数（`1,000` 处引用）；再计入 2 条赛题外实盘（`261 + 260` 个）后，16 条实盘合计 **`2,152`** 个小数。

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

# 2) 运行全量单元测试与 10 道任务级确定性几何验收测试（含 GLB / USD / IFC 跨格式一致性，无需 API Key）
.\.venv\Scripts\pytest.exe tests/unit tests/tasks -q

# 3) 对归档实盘轨迹做离线确定性回放与哈希一致性复核（示例：Task 09、Task 10 与跨格式 USD/IFC）
.\.venv\Scripts\python.exe -m aigeo unified t09 --replay evidence/final_live_glb/t09/trace.jsonl --out-root outputs/replay_check
.\.venv\Scripts\python.exe -m aigeo unified t10 --replay evidence/final_live_glb/t10/trace.jsonl --out-root outputs/replay_check
.\.venv\Scripts\python.exe -m aigeo unified t04 --format usd --replay evidence/final_live_usd/t04/trace.jsonl --out-root outputs/replay_check_usd
.\.venv\Scripts\python.exe -m aigeo unified t10 --format ifc --replay evidence/final_live_ifc/t10/trace.jsonl --out-root outputs/replay_check_ifc

# 4) 一键离线重跑全部 10 组 B2 规则基线（4/10 通过，扰动 1/7）与独立几何扰动套件（无需 API Key）
.\.venv\Scripts\python.exe tools/run_replay_all.py

# 5) 复现 B0 硬编码脚本在匿名化与 33° 刚体偏航下的失效对比探针
.\.venv\Scripts\python.exe tools/demo_b0_hardcoded_fail.py
```

### 3. 配置 `DEEPSEEK_API_KEY`：重跑 Live Agent 实盘、成对扰动与赛题外泛化

复制 [`.env.example`](.env.example) 为 `.env` 并填入 `DEEPSEEK_API_KEY` 后，可重跑 Live 实盘（默认写入本地忽略目录 `outputs/`，不覆盖 `evidence/` 归档）：

```powershell
# 重跑官方 GLB 全部 12 个子任务（覆盖 Task 01 – Task 10）
.\.venv\Scripts\python.exe -m aigeo unified all --format glb --live --max-turns 60 --out-root outputs/v3_live_glb

# 重跑跨格式 USD（Task 04）与 IFC（Task 10）实盘
.\.venv\Scripts\python.exe -m aigeo unified t04 --format usd --live --out-root outputs/v3_live_usd
.\.venv\Scripts\python.exe -m aigeo unified t10 --format ifc --live --out-root outputs/v3_live_ifc

# 重跑 Task 04/05/09 的 10 组 Live 扰动配对评测与 12 样例视觉误差注入实验
.\.venv\Scripts\python.exe tools/run_live_eval.py

# 重跑 2 组赛题外（OOD）场景（双门洁净室 + 6 销 8 孔快换工装）
.\.venv\Scripts\python.exe presentation/scripts/run_ood_generalization.py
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

## 能力边界与局限说明

- **纯几何语义的认识论边界**：匿名网格仅支持建立几何围合、贯通开口与接触拓扑事实（如“椅子位于围合组 `g1` 地板上”）；房间名称、编号与业务功能在缺少文本元数据时必须输出 `unknown`。
- **碎片重组与焊死网格的拓扑边界**：`split_components` 支持分离互不连通的网格连通块，可选平面分解模式支持切分具有明确正交板件证据的闭合壳体；但若同一件复杂家具在导出时被拆成多个互不接触的匿名节点且缺乏围合/接触分组线索，或多个曲面有机零件被布尔焊死为无几何棱线分界的单一流形，当前方法仍无法可靠恢复原始对象边界。
- **旋转扫掠分辨率与开口薄壳边界**：门扇旋转扫掠通过保守距离下界排除安全区间并以 `0.1°` 步长二分加密定位接触边界（非纯解析临界角求根），若极窄擦碰区间窄于采样容差仍存在漏检可能；单层非水密薄壳可精确计算表面最短距离与二维投影，但其三维布尔穿入体积无完备定义。
- **隔离视觉复核与数值溯源的作用边界**：软件截面渲染（`slice`）在多物体同切或局部视口裁切时可能漏画外围轮廓（如 `t03a` 正方体低高程截面、`t10` 销孔外板边界），且 12 样例误差注入测试中仍有 `1/6` 细微注入异常未被检出，因此视觉模块仅作定性复核提醒，所有分歧均由确定性几何算子终裁。同样，`[#call_id]` 溯源仅保证报告小数出自真实工具返回（防止凭空编造数值），不能单独替代对测量基准选型正确性的多分支交叉核验。
- **固定标准场景下的成本权衡**：在未发生指令改写、尺寸缩窄或拓扑粘连的标准房间场景（`3/3`）上，确定性规则脚本 `B2` 与 Agent 准确率持平且单次运行 `< 1 s`，而统一 Agent 实盘单题需 `7–40` 轮交互（耗时 `50–522 s`），更适合结构未知、约束口语化或需跨分支试错修复的非标场景。

---

## 仓库导航

- `showcase/`：正式 `4m30s` 1080p 演示视频与 `4.05 MB` 零依赖单文件动态三维交互展厅 HTML。
- `presentation/`：交互式 3D 汇报幻灯片与 10 题动态演算台的 React + Three.js 前端工程源码。
- `src/aigeo/` 与 `tests/`：确定性几何内核、显式空间图、21 原语统一 Agent 实现与自动化测试集。
- `evidence/`：14/14 实盘轨迹（`trace.jsonl`）、`[#call_id]` 溯源报告、渲染视图与导出模型归档。
- `asset/`：官方只读三维模型资产 ZIP。
- `docs/tasks/`：[赛题全量规范与测量口径汇编](docs/tasks/ai_geometry_2026_tasks.md)。
