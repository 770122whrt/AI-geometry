"""Grand Unified Live Agent Runner for ALL 10 tasks (Tasks 01–10).

Architectural guarantee:
- Every task receives the EXACT SAME 21 domain-agnostic low-level geometry tools
  from ``build_unified_tools()`` and the EXACT SAME system prompt.
- ONLY two inputs vary per task:
  1. The anonymized 3D input model (Model A / B / C, plus optional AI-built ``spatial_map.json``).
  2. The natural-language task prompt from the official specification.
- Visual closed-loop (``render_view`` + isolated 1-shot ``visual_check``) and strict
  ``[#call_id]`` provenance verification are enforced uniformly across all tasks.
"""
# ruff: noqa: E501

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from aigeo.agent import (
    AgentRunResult,
    Context,
    DeepSeekProvider,
    LLMProvider,
    ReplayProvider,
    TraceWriter,
    UnifiedGeoSession,
    UserMessage,
    agent_loop,
    build_system_prompt,
    build_unified_tools,
    has_api_key,
)
from aigeo.facts import extract_scene_facts
from aigeo.io import ModelFormat, RawScene, extract_official_model, load_scene
from aigeo.spatial_map import BranchStore
from aigeo.tasks.report import (
    verify_report_provenance,
    verify_report_provenance_from_details,
)

ModelKey = Literal["A", "B", "C"]

# ---------------------------------------------------------------------------
# Unified System Instruction (100% identical across all 10 tasks)
# ---------------------------------------------------------------------------

UNIFIED_SYSTEM_INSTRUCTION = """\
You are a unified 3D spatial reasoning Agent solving geometry analysis, editing, motion, \
and verification tasks using a SINGLE general-purpose low-level toolset.

## Universal Workflow (Applies to Every Task)
1. **Observe first**: Call `list_parts` on `"main"` to discover the anonymous parts, \
spatial groups (`g1`, `g2`, `g3`, ...), dimensions, elevations, areas, volumes, and \
component counts. Never assume part IDs or rely on original names/materials. Notice that \
a single GLB may contain multiple spatially separated model groups; always focus on the \
spatial group relevant to the user's request and pass explicit `part_ids` (from that \
group) to `render_view` and `export_verify_glb` so views frame tightly on the target model.
2. **Coordinate frame / SceneGraph**:
   - If the scene is an architectural room and a spatial map is NOT already preloaded, \
call `build_scene_graph(branch_id="main", auto_infer_room=True)` — EXCEPT when the user \
explicitly asks you to identify objects from scratch purely from geometry (in that case, \
inspect parts/openings/slab contacts/shape congruence yourself, call `annotate_part` for \
every object/sub-region, and THEN call `build_scene_graph(branch_id="main", auto_infer_room=False)`).
3. **Never mutate `"main"`**: Before any rigid transform, placement, cut, extrusion, \
boolean, or parametric resize, call `fork_branch(from_branch=..., new_branch=...)`. \
Use independent branches when comparing independent scenarios; reuse ONE continuous \
branch when the task specifies sequential edits.
4. **Compute strictly via tools**: Never calculate distances, angles, areas, volumes, \
or differences in your head. Every numeric value in your final report must appear in a \
tool's structured `details`.
5. **Visual closed-loop (mandatory before `finish`)**:
   - Render at least one informative neutral view via `render_view` (`iso`, `top`, `front`, \
`side`, `slice`, `room_v1`, or `room_v2`) showing the key geometry or final edited state.
   - Call `visual_check(image_path=..., claims=[...])` with 2–3 concise **qualitative** \
assertions (never numeric measurements). If any verdict is `"disagree"`, re-verify with \
geometry tools and explain clearly; deterministic geometry always remains authoritative.
6. **Export & subprocess verification**: Whenever the task asks to submit modified 3D \
models, call `export_verify_glb` to export `.glb` and independently reload-verify \
watertightness, zero boundary/non-manifold edges, zero duplicate faces, and volume invariance.
7. **Strict `[#call_id]` provenance in `finish`**:
   - Call `finish` ALONE in its final turn.
   - Write a thorough, clear Markdown report in Chinese answering every single sub-question.
   - **CRITICAL PROVENANCE RULE**: Every single line containing a decimal number (like `1.2345`, \
`0.00`, `40.0`) MUST include the exact `[#call_id]` (e.g. `[#call_0_1]`) of the tool call \
whose output contains that exact value (rounding to printed decimal places is allowed). \
To avoid false provenance errors, do NOT write unreferenced decimals in prose (use integers \
or cite the exact `[#call_id]` on the same line, and put `[#call_id]` on every table row \
containing decimal numbers).
"""


# ---------------------------------------------------------------------------
# Official 10-Task Specification Catalog (ONLY model_key + prompt_text vary!)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class UnifiedTaskSpec:
    """Task specification: ONLY input model and natural-language prompt vary."""

    task_id: str
    task_number: str
    title: str
    model_key: ModelKey
    uses_spatial_map: bool
    prompt_text: str


OFFICIAL_TASK_SPECS: dict[str, UnifiedTaskSpec] = {
    "t01": UnifiedTaskSpec(
        task_id="t01",
        task_number="Task 01",
        title="判断椅子与门、窗、画框的位置关系（含整房 90° 旋转不变性）",
        model_key="C",
        uses_spatial_map=True,
        prompt_text=(
            "请基于当前房间模型完成 Task 01 全部 4 项要求：\n"
            "1. 以门洞中心在地板上的垂直投影为参照，报告椅子占地中心在其左侧还是右侧、前方还是后方，"
            "并给出两个方向上的距离（m）。\n"
            "2. 计算椅子到门扇、窗框和画框的最短三维表面距离，按由近到远排序。\n"
            "3. 计算门扇所在平面与门所在墙面之间的较小夹角（°）。\n"
            "4. 在独立副本分支上，将整个房间所在空间组内的全部部件（不要混入其他独立模型组）绕地板前左角"
            "（即局部原点 origin_front_left）的竖直轴旋转 90°，重新建立该旋转分支的局部坐标系并重复上述计算。"
            "记录旋转前后椅子、门扇等物体在场景中的世界坐标位置，说明哪些世界坐标值发生变化，"
            "以及相对位置、最短距离和夹角是否保持不变。\n"
            "最后渲染中性视角图并完成隔离视觉定性核查，给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t02a": UnifiedTaskSpec(
        task_id="t02a",
        task_number="Task 02 (Model A)",
        title="球与正方体 5 个独立位置的包含/相交/分离关系与体积验证",
        model_key="A",
        uses_spatial_map=False,
        prompt_text=(
            "请基于当前球与正方体模型（Model A）完成 Task 02 模型 A 部分：\n"
            "1. 将正方体围成的体积视为一个空间区域，保持球和正方体的尺寸不变。先检查球和正方体的初始质心与尺寸。\n"
            "2. 选定正方体的一面（沿 +X 世界轴垂直于该面朝外的方向，即 [1, 0, 0]），使用 5 个独立副本分支，"
            "分别将球心放在距离正方体中心 0 m、0.25 m、0.75 m、2.25 m、2.75 m 的位置（注意计算从当前球心到目标球心的平移向量）。\n"
            "3. 每个位置调用 measure_relation(part_a=球, part_b=正方体)，使用 region_relation_a_to_b "
            "区分严格内部、内切、部分相交、外切和分离。报告球面到区域边界的净空及网格内外体积，"
            "同时列出拟合球解析对照。\n"
            "4. 渲染代表性视角图（例如相交位置 0.75 m 或 2.25 m 的中性视角图）并完成隔离视觉定性核查，"
            "最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t02c": UnifiedTaskSpec(
        task_id="t02c",
        task_number="Task 02 (Model C)",
        title="房间中椅子与地板、门扇、墙体的面接触与实体重叠拓扑判定",
        model_key="C",
        uses_spatial_map=True,
        prompt_text=(
            "请基于当前原始房间模型（Model C）完成 Task 02 模型 C 部分：\n"
            "1. 检查椅子是否与地板、门扇以及各面墙体（左墙、后墙、右墙）发生「面接触」或「实体重叠」。\n"
            "2. 严格区分：仅有边、角接触不算面接触；面接触也不等于实体重叠。请使用 measure_relation 报告"
            "每一对物体的拓扑类型（solid_overlap / face_contact / edge_or_point_contact / separated）、"
            "最短表面距离（m）、面接触总面积（m²）及实体重叠体积（m³）。\n"
            "3. 渲染中性视角图并完成隔离视觉定性核查，最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t03a": UnifiedTaskSpec(
        task_id="t03a",
        task_number="Task 03 (Model A)",
        title="正方体与球体积测量、理想球对比及 1 m² 水平截面高度求解",
        model_key="A",
        uses_spatial_map=False,
        prompt_text=(
            "请基于当前球与正方体模型（Model A）完成 Task 03 模型 A 部分：\n"
            "1. 测量正方体和球的尺寸、表面积和体积。球需同时给出按三角网格测量和按理想球体（半径 R）计算的体积与表面积，"
            "并比较二者的相对误差（容差 0.3%）。\n"
            "2. 在球的最低点到球心之间，调用 slice_section(prefer='upper') 找出面积为 1 m² 的水平截面"
            "（prefer 指截面上方的保留部分），"
            "报告它距球最低点的高度（m）以及与理想球解析解的误差。\n"
            "3. 渲染球与正方体的中性视角图或该高度水平截面图并完成隔离视觉定性核查，最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t03c": UnifiedTaskSpec(
        task_id="t03c",
        task_number="Task 03 (Model C)",
        title="房间净尺寸、门窗开口宽高及扣除椅子占地后的剩余地板面积",
        model_key="C",
        uses_spatial_map=True,
        prompt_text=(
            "请基于当前房间模型（Model C）完成 Task 03 模型 C 部分：\n"
            "1. 测量并报告房间净宽、净深、墙高（以及墙厚），以及门洞和窗洞的开口宽、高（按墙体贯通开口计算，不扣除门框或窗框）。\n"
            "2. 报告地板顶面面积、椅子垂直投影占地总面积（椅腿、座面和靠背重叠部分只扣一次，不扣除门扇），"
            "以及扣除椅子占地后的地板剩余面积（m²）。\n"
            "3. 渲染房间顶视/中性视角图并完成隔离视觉定性核查，最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t04": UnifiedTaskSpec(
        task_id="t04",
        task_number="Task 04",
        title="房间家具摆放四项合规性审查（只检查不修改）",
        model_key="C",
        uses_spatial_map=True,
        prompt_text=(
            "请基于当前房间模型（Model C）完成 Task 04 家具摆放合规性审查（只检查，不移动或删除物体）：\n"
            "1. 统计房间内家具数量，检查是否满足「每个房间至少有一件家具」（椅子算家具，门/窗/画框不算）。\n"
            "2. 检查每件家具的完整占地是否位于地板边界内，以及是否穿入墙体。\n"
            "3. 测量每件家具占地边缘到房间各门洞底边线段的最短平面距离，检查是否至少为 1 m（含刚好 1 m）。\n"
            "4. 分别对「家具数量、占地范围、距门距离、穿墙情况」四项给出「通过 / 不通过 / 信息不足」结论，"
            "附上全部精确测量值并标出涉及物体与位置。\n"
            "5. 渲染房间中性俯视/透视图并完成隔离视觉定性核查，最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t05": UnifiedTaskSpec(
        task_id="t05",
        task_number="Task 05",
        title="椅子三种摆放位置多分支对比、最优选择与违规分支平移修复验证",
        model_key="C",
        uses_spatial_map=True,
        prompt_text=(
            "请基于当前房间模型（Model C）完成 Task 05 全部 4 项要求：\n"
            "1. 在三个独立分支上，分别将椅子占地中心放到以下位置（保持朝向、形状不变，椅脚落地）：\n"
            "   - 位置 1：u = 0.70 m（距左墙内侧平面），v = 1.62 m（距地板前边界）\n"
            "   - 位置 2：u = 1.60 m，v = 1.62 m\n"
            "   - 位置 3：u = 1.20 m，v = 2.40 m\n"
            "2. 在每个分支上调用 evaluate_constraints 逐一检查四项规则（至少 1 件家具、占地在地板内、距门洞 >= 1 m、不穿墙），"
            "对未通过的分支同时开启 query_margins=True 计算精确可行平移量。\n"
            "3. 记录椅子原始 (u, v) 位置，在通过检查的位置中选出相对原始椅子位置移动距离最小的一种。\n"
            "4. 为每种未通过的摆放提出具体平移方案（向右/左、向后/前各移动多少米），在新的验证副本分支上执行该平移并再次调用 "
            "evaluate_constraints 确认修复后四项全部通过。\n"
            "5. 渲染修复后的中性顶视图并完成隔离视觉定性核查，最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t06": UnifiedTaskSpec(
        task_id="t06",
        task_number="Task 06",
        title="房间参数化加宽 4.8→6.0 m、等面积圆窗转换及 5.4 m 连续居中联动验证",
        model_key="C",
        uses_spatial_map=True,
        prompt_text=(
            "请基于当前房间模型（Model C）完成 Task 06 全部 3 步连续参数化联动修改（在同一份副本分支上连续操作）：\n"
            "1. 先 fork 一个工作分支，使用 edit_geometry(op='parametric_resize') 将房间净宽从 4.8 m 改为 6.0 m"
            "（左墙内表面不变、向右加宽，同步联动地板/后墙/右墙/画框，保持门与椅子相对左墙位置不变，方窗保持居中）。\n"
            "2. 在同一分支上继续调用 edit_geometry(op='parametric_resize', target_net_width_m=6.0, window_shape='circle') "
            "将正方形窗洞改为面积相同的圆形窗洞（中心位置不变，窗框与玻璃同步匹配），"
            "记录工具返回的圆窗半径、面积及相对方窗的面积误差（无需手工水平切片重复验证圆窗轮廓）。\n"
            "3. 在同一分支上继续调用 edit_geometry(op='parametric_resize', target_net_width_m=5.4, window_shape='circle') "
            "将房间净宽改为 5.4 m，验证圆窗自动左右居中（报告左右边距、居中误差）及所有部件水密性。\n"
            "4. 调用 export_verify_glb 导出最终 5.4 m 圆窗房间模型（如 't06_room_5_4m_circle.glb'，传入房间组全部 part_ids）"
            "并经独立子进程重读验水密；渲染最终房间的等轴测/透视中性视图（view_type='iso' 或 'room_v1'）并完成隔离视觉定性核查，"
            "最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t07": UnifiedTaskSpec(
        task_id="t07",
        task_number="Task 07",
        title="正方体顶面拉高 0.5 m、球底 0.5 m 水平切平封口与独立子进程 GLB 验收",
        model_key="A",
        uses_spatial_map=False,
        prompt_text=(
            "请基于当前球与正方体模型（Model A）完成 Task 07 全部要求（两个编辑任务各自从原始模型独立分支开始）：\n"
            "1. 在分支 1 上，使用 edit_geometry(op='raise_top_face', delta_m=0.5) 将正方体顶面提高 0.5 m 得到高 3.0 m 的长方体"
            "（底面位置、宽高不变），记录编辑前后的尺寸、表面积、体积与水密性。\n"
            "2. 在分支 2 上，使用 edit_geometry(op='cut_and_cap_horizontal', cut_height_m=0.5, keep='upper', height_reference='part_min') "
            "沿距球最低点 0.5 m 的水平平面切除球下部、保留上部并用平面封闭切口，记录编辑前后的体积、表面积、切口面积及与解析球冠公式误差。\n"
            "3. 分别对编辑后的长方体和切平球调用 export_verify_glb 导出 GLB（如 't07_box_raised.glb' 和 't07_sphere_cut.glb'），"
            "独立子进程重读检验封闭水密性、破洞（边界边=0）、非流形边=0、重复面=0 与体积偏差。\n"
            "4. 渲染编辑后模型的中性侧视/等轴测视图并完成隔离视觉定性核查，最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t08": UnifiedTaskSpec(
        task_id="t08",
        task_number="Task 08",
        title="门扇与门把手 0°→90° 连续扫掠碰撞检测（状态 1 与状态 2）",
        model_key="C",
        uses_spatial_map=True,
        prompt_text=(
            "请基于当前房间模型（Model C）完成 Task 08 全部要求：\n"
            "1. 准备两个独立副本分支：\n"
            "   - 状态 1：保持椅子原始位置；\n"
            "   - 状态 2：将椅子占地中心移至 u = 0.55 m（距左墙内侧平面）、v = 0.95 m（距地板前边界），保持朝向尺寸不变、椅脚落地"
            "（注意：原模型中门处于 65° 打开态，状态 2 放置椅子后若与原位门扇重叠属于正常测试工况，切勿挪动椅子避让，直接进入第 2 步扫掠检查）。\n"
            "2. 在两个状态中，直接调用 sweep_collision(mode='rotate', moving_part_ids=[门扇, 门把手], obstacle_part_ids=[椅子], "
            "infer_hinge_slab_id=门扇, infer_hinge_handle_id=门把手, infer_hinge_wall_id=左墙, start_deg=0.0, end_deg=90.0)，"
            "自动推导门扇远离把手一侧厚度中点的竖直铰链转轴，将门扇与门把手整体从 0°（关闭）向室内连续扫掠至 90°（不得只检查起点终点）。\n"
            "3. 分别报告两个状态的首次碰到椅子的角度（精确到 0.1°）以及发生实体重叠的完整角度区间；无接触或无重叠时明确注明「无」并给出最小净距。\n"
            "4. 渲染状态 2 的顶视中性图并完成隔离视觉定性核查，最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t09": UnifiedTaskSpec(
        task_id="t09",
        task_number="Task 09",
        title="纯几何识别匿名部件及其几何归属并构建场景图",
        model_key="C",
        uses_spatial_map=False,
        prompt_text=(
            "请基于当前房间模型（Model C，已完全剥离名称、材质、颜色和层级，仅剩匿名网格编号 p01..p18）完成 Task 09：\n"
            "1. **严禁调用 auto_infer_room=True**！请你亲自结合 list_parts、inspect_part（可传 part_ids 批量检查）、"
            "inspect_slab_features、"
            "query_slab_contact、compare_shapes、measure_relation 等底层几何证据，逐一识别全部 18 个匿名部件：\n"
            "   - 地板（floor）、左墙（left_wall）、后墙（back_wall）、右墙（right_wall）\n"
            "   - 门组件（assembly='door'）：门扇（door_leaf）、门把手（door_handle）、门框竖梃（door_jamb，可用 compare_shapes 确认全等）、门框过梁（door_lintel）\n"
            "   - 窗组件（assembly='window'）：窗框（window_frame）与玻璃（window_glass）\n"
            "   - 画框（picture_frame）与椅子（chair）\n"
            "   （若任何网格 component_count > 1，先用 split_components 拆分再分别标注；若缺乏几何依据，诚实标为 unknown 并写明缺少什么信息。）\n"
            "2. 对每个部件调用 annotate_part 记录角色、归属组件（assembly）与几何证据；全部标完后调用 "
            "build_scene_graph(branch_id='main', auto_infer_room=False) 导出统一场景图 spatial_map.json。\n"
            "3. 用贯通开口及其离地高度解释窗和画框的区别，并说明门、窗、画框分别归属哪面墙。"
            "引用场景图的 furniture_enclosure 说明椅子的几何围合组。"
            "房间名称、编号和功能类别写未知 (unknown)，指出缺少命名或编号和功能类别元数据。\n"
            "4. 调用 render_view(view_type='room_v1')（或 iso/top）渲染中性视角图并调用 visual_check 完成隔离视觉定性核查，"
            "最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
    "t10": UnifiedTaskSpec(
        task_id="t10",
        task_number="Task 10",
        title="火箭与发射台非对称三插脚多项式配准、两阶段无碰撞对接与双 GLB 验收",
        model_key="B",
        uses_spatial_map=False,
        prompt_text=(
            "请基于当前火箭与发射台模型（Model B，匿名编号）完成 Task 10 全部要求：\n"
            "1. 先调用 list_parts 与 inspect_slab_features，纯几何识别发射台（顶部带 3 个非对称内凹孔）和火箭（底部承托面下伸出 3 个非对称插脚）。\n"
            "2. 调用 solve_rigid_registration(moving_part_id=火箭, fixed_part_id=发射台) 使用多项式时间锚点剪枝配准求解唯一对应关系，"
            "获取旋转参考轴与基点、偏航角（°）、水平平移向量与距离（m）、垂直下降距离（m）、各销径向间隙与孔底间隙，以及剪枝统计。\n"
            "3. 在独立副本分支上严格分两阶段执行（保持发射台不动、火箭不缩放不变形）：\n"
            "   - Phase 1（发射台上方水平对准）：调用 transform_parts 对火箭执行旋转与水平平移，再用 measure_relation 验证高空零碰撞。\n"
            "   - Phase 2（垂直下降对接）：调用 sweep_collision(mode='translate', apply_final_pose=True) 沿 -up 方向下降并做全程连续步进碰撞检测，"
            "验证全程 0 穿插、终态承托面贴合间隙 <= 1 mm 且实体零穿入、以及刚体体积与边长不变性；再用 slice_section 在孔中段高度复核三销严格落入孔内。\n"
            "4. 分别调用 export_verify_glb 导出单火箭（'rocket_docked.glb'）与合体模型（'rocket_launchpad_docked.glb'），"
            "经独立子进程重读检验水密性、0 破洞、0 重复面与体积不变性。\n"
            "5. 视觉闭环：调用 render_view 渲染对接终态的侧视图（view_type='side'）和孔中段水平剖面图（view_type='slice'），"
            "分别调用 visual_check 进行隔离视觉定性核查（承托面贴合未歪斜、三销落入三孔且留有空隙）。\n"
            "6. 最后给出完整带 [#call_id] 出处的报告。"
        ),
    ),
}


def _extract_model_file(
    zip_path: Path,
    _model_key: ModelKey,
    models_dir: Path,
    fmt: ModelFormat = "glb",
) -> Path:
    """Extract the official GLB, USD, or IFC file cleanly from the read-only zip archive."""
    return extract_official_model(zip_path, models_dir, fmt=fmt)


def run_unified_task(
    *,
    task_id: str,
    zip_path: Path,
    out_dir: Path,
    model_format: ModelFormat = "glb",
    prompt_override: str | None = None,
    model_glb_override: Path | None = None,
    spatial_map_path: Path | None = None,
    seed: int = 42,
    use_live_llm: bool = True,
    model: str = "deepseek-chat",
    thinking: bool = False,
    enable_vision: bool = True,
    vision_model: str = "deepseek-flash",
    vision_provider: LLMProvider | None = None,
    provider_override: LLMProvider | None = None,
    replay_trace: Path | None = None,
    max_turns: int = 35,
) -> dict[str, Any]:
    """Run ANY of the 10 tasks through the SINGLE unified 21-tool Agent + isolated vision loop.

    ONLY the input model (GLB/USD/IFC) and natural-language prompt change across tasks; the
    registered toolset and system prompt are 100% identical for all tasks.
    """
    if task_id not in OFFICIAL_TASK_SPECS:
        avail = ", ".join(sorted(OFFICIAL_TASK_SPECS.keys()))
        raise ValueError(f"Unknown unified task_id {task_id!r}. Available: {avail}")
    spec = OFFICIAL_TASK_SPECS[task_id]

    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    models_dir = out_dir.parent / "_models"
    is_replay = replay_trace is not None

    if is_replay:
        assert replay_trace is not None
        recorded_meta_path = replay_trace.parent / "result.json"
        recorded_meta: dict[str, Any] = {}
        if recorded_meta_path.is_file():
            try:
                recorded_meta = json.loads(recorded_meta_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                recorded_meta = {}
        rec_fmt = recorded_meta.get("source_format")
        if model_glb_override is None and rec_fmt in ("glb", "usd", "ifc"):
            model_format = rec_fmt
        if spatial_map_path is None and spec.uses_spatial_map:
            sibling_smap = replay_trace.parent.parent / "t09" / "spatial_map.json"
            used_smap = bool(recorded_meta.get("loaded_spatial_map"))
            if not recorded_meta and sibling_smap.is_file():
                first_line = replay_trace.read_text(encoding="utf-8").splitlines()[:1]
                if first_line and "上游 Task 09 AI 建图产出的空间地图已加载" in first_line[0]:
                    used_smap = True
            if used_smap and sibling_smap.is_file():
                spatial_map_path = sibling_smap

    model_path = (
        model_glb_override
        if model_glb_override is not None
        else _extract_model_file(zip_path, spec.model_key, models_dir, fmt=model_format)
    )
    scene: RawScene = load_scene(model_path, seed=seed)
    facts = extract_scene_facts(scene)
    branches = BranchStore(scene)

    session = UnifiedGeoSession(
        scene=scene,
        facts=facts,
        branches=branches,
        out_dir=out_dir,
        vision_enabled=enable_vision,
        vision_model=vision_model,
        vision_provider=vision_provider,
    )

    loaded_spatial_map = False
    if spatial_map_path is not None and spatial_map_path.is_file() and spec.uses_spatial_map:
        session.load_pretrained_spatial_map(spatial_map_path)
        loaded_spatial_map = True

    base_tools = build_unified_tools()
    unified_tool_names = [t.name for t in base_tools]

    replay_hashes: dict[str, str] | None = None

    if is_replay:
        assert replay_trace is not None
        rp = ReplayProvider(replay_trace)
        provider: LLMProvider = rp
        replay_hashes = rp.expected_details_hashes
        mode = "unified_replay"
        # Read recorded VLM outputs from trace directly during offline replay (§6.5)
        session.vision_enabled = False
        session.replay_vision_outputs = list(rp.recorded_vision_outputs)
    elif provider_override is not None:
        provider = provider_override
        mode = "unified_custom"
    elif use_live_llm:
        if not has_api_key():
            raise RuntimeError(
                "DEEPSEEK_API_KEY not found in environment or .env. "
                "Set it before running unified live tasks."
            )
        provider = DeepSeekProvider(thinking=thinking)
        mode = "unified_live"
    else:
        raise ValueError(
            "run_unified_task requires use_live_llm=True, replay_trace=..., or provider_override=..."
        )

    prompt_text = prompt_override if prompt_override is not None else spec.prompt_text
    if loaded_spatial_map:
        prompt_text = (
            f"[提示：上游 Task 09 AI 建图产出的空间地图已加载，roles={dict(session.roles)}，"
            f"局部坐标系已就绪，你可直接基于此开展几何测量与验证，也可随时用底层工具复核。]\n\n"
            + prompt_text
        )

    system_prompt = build_system_prompt(UNIFIED_SYSTEM_INSTRUCTION)
    ctx = Context(
        system_prompt=system_prompt,
        messages=[UserMessage.from_text(prompt_text)],
        tools=base_tools,
    )

    trace_path = out_dir / "trace.jsonl"
    writer = TraceWriter(trace_path)

    def _validate_finish(report_md: str, details_map: dict[str, dict[str, Any]]) -> str | None:
        if enable_vision and len(session.visual_checks_log) == 0:
            return (
                "Visual closed-loop incomplete: call `render_view` and then "
                "`visual_check(image_path=..., claims=[...])` at least once before `finish`."
            )
        try:
            verify_report_provenance_from_details(
                report_md,
                details_map,
                source_label="session_tool_calls",
            )
        except ValueError as exc:
            return (
                f"Provenance check failed on finish report: {exc} "
                "Fix the offending line by attaching the exact `[#call_id]` from earlier tool "
                "calls (or remove unverified decimal numbers in prose), then call `finish` alone."
            )
        return None

    run_res: AgentRunResult = agent_loop(
        ctx,
        provider,
        session=session,
        model=model if (use_live_llm and not is_replay) else mode,
        max_turns=max_turns,
        emit=writer.emit,
        verify_replay_hashes=replay_hashes,
        validate_finish=_validate_finish,
    )

    report_text = run_res.finish_report or ""
    report_path = out_dir / "report.md"
    report_path.write_text(report_text, encoding="utf-8")

    prov_ok = False
    prov_summary: dict[str, Any] = {}
    prov_error: str | None = None
    if report_text.strip():
        try:
            prov_summary = verify_report_provenance(report_text, trace_path)
            prov_ok = True
        except Exception as exc:  # noqa: BLE001
            prov_error = str(exc)

    # Summarize visual checks executed during the run
    vision_checks = list(session.visual_checks_log)
    vision_ran = len(vision_checks) > 0
    vision_verdicts = [
        v.get("verdict")
        for vc in vision_checks
        for v in (vc.get("verdicts") or [])
        if isinstance(v, dict)
    ]

    # Collect unique tools actually invoked by DeepSeek
    tools_invoked = sorted(set(run_res.tool_names_by_call_id.values()))
    elapsed = round(time.perf_counter() - t0, 3)

    passed = bool(
        run_res.finished
        and prov_ok
        and (not enable_vision or is_replay or vision_ran)
    )

    result_record: dict[str, Any] = {
        "task_id": task_id,
        "task_number": spec.task_number,
        "title": spec.title,
        "model_key": spec.model_key,
        "source_format": scene.source_format,
        "mode": mode,
        "llm_model": model if use_live_llm and not is_replay else mode,
        "thinking": thinking,
        "loaded_spatial_map": loaded_spatial_map,
        "unified_tool_count": len(unified_tool_names),
        "unified_tool_names": unified_tool_names,
        "tools_invoked": tools_invoked,
        "tool_call_count": len(run_res.tool_names_by_call_id),
        "turns": run_res.turns,
        "finished": run_res.finished,
        "stop_reason": run_res.stop_reason,
        "provenance_ok": prov_ok,
        "provenance_summary": prov_summary,
        "provenance_error": prov_error,
        "vision_enabled": enable_vision,
        "vision_model": vision_model,
        "vision_check_count": len(vision_checks),
        "vision_verdicts": vision_verdicts,
        "vision_checks": vision_checks,
        "exported_files": list(session.exported_files),
        "spatial_map_exported": "spatial_map.json"
        if (out_dir / "spatial_map.json").is_file()
        else None,
        "passed": passed,
        "elapsed_s": elapsed,
        "finish_summary": run_res.finish_summary or "",
        "out_dir": out_dir.name,
    }

    (out_dir / "result.json").write_text(
        json.dumps(result_record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result_record
