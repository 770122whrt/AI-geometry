export type VideoSceneKind =
  | 'intro'
  | 't01'
  | 't02'
  | 't03'
  | 't04'
  | 't05'
  | 't06'
  | 't07'
  | 't08'
  | 't09'
  | 't10'
  | 'outro';

export interface SubtitleCue {
  at: number;
  text: string;
}

export interface CleanToolStep {
  tool: string;
  action: string;
  cite: string;
}

export interface VideoChapterSpec {
  id: string;
  sceneKind: VideoSceneKind;
  taskIndex?: number;
  badge: string;
  title: string;
  llmRoleTitle: string;
  llmCognitiveBullets: string[];
  toolSteps: CleanToolStep[];
  statsBadge: string;
  visionBadge: string;
  kpiLeftLabel: string;
  kpiLeftValue: string;
  kpiRightLabel: string;
  kpiRightValue: string;
  durationSec: number;
  subtitles: SubtitleCue[];
}

export const VIDEO_FPS = 30;

// ============================================================================
// Full 4:30 (270s) Master Storyboard — Giant-Font, Zero-Jargon, High-Contrast!
// ============================================================================
export const FULL_VIDEO_CHAPTERS: VideoChapterSpec[] = [
  {
    id: 'act1_intro',
    sceneKind: 'intro',
    badge: '系统总览',
    title: 'LLM 规划编排 × 确定性几何内核',
    llmRoleTitle: 'LLM 承担的运行时决策',
    llmCognitiveBullets: [
      '① 场景探索：针对匿名网格选择测量与取证顺序',
      '② 算子组合：调用同一组 21 个通用几何工具',
      '③ 分支试错：克隆沙盒副本比较候选修复方案',
    ],
    toolSteps: [
      { tool: 'build_scene_graph', action: '构建贴墙局部坐标 (+u, +v, +h)', cite: '#c01' },
      { tool: 'fork_branch', action: '克隆独立沙盒试算编辑方案', cite: '#c02' },
      { tool: 'visual_check', action: '隔离视觉复核，分歧由几何算子终裁', cite: '#c03' },
    ],
    statsBadge: '14/14 官方实盘通过',
    visionBadge: '99 项视觉断言 (13 分歧几何终裁) · 1,631 数溯源',
    kpiLeftLabel: '通用几何工具集',
    kpiLeftValue: '21 个通用工具',
    kpiRightLabel: '官方实盘验收',
    kpiRightValue: '10 题 (14/14) 通过 ✓',
    durationSec: 38,
    subtitles: [
      { at: 0.0, text: 'AI-Geometry：可验证三维空间理解与精确几何编辑' },
      { at: 0.25, text: '纯视觉估算易穿模，固定节点规则遇旋转与匿名即失效' },
      { at: 0.50, text: 'LLM 负责假设验证、21 工具编排、分支比选与隔离视觉复核' },
      { at: 0.76, text: '确定性几何内核计算精确数值，下面逐题展示 10 题实盘记录' },
    ],
  },
  {
    id: 'task_01',
    sceneKind: 't01',
    taskIndex: 1,
    badge: 'TASK 01',
    title: '椅子方位测距与 90° 旋转不变性',
    llmRoleTitle: 'LLM：建贴墙系 + 旋转前后核对',
    llmCognitiveBullets: [
      '以门洞底边投影建立室内局部参照系',
      '测出椅到门 0.47m · 窗 2.28m · 画 3.85m',
      '绕前左角竖轴转 90°，核验相对量零变化',
    ],
    toolSteps: [
      { tool: 'build_scene_graph', action: '锁定前左角原点 [4.6, 0, 2.0]', cite: '#c01' },
      { tool: 'measure_relation', action: '测三组最短面距与 65.0° 门墙角', cite: '#c12' },
      { tool: 'transform_parts', action: '克隆分支整房绕竖轴刚体转 90°', cite: '#c24' },
    ],
    statsBadge: '23 轮 · 36 次调用',
    visionBadge: '2 次视觉体检 Agree ✓ · 147 数溯源',
    kpiLeftLabel: '门扇与门墙夹角',
    kpiLeftValue: '65.00°（0 偏差）',
    kpiRightLabel: '90° 旋转相对误差',
    kpiRightValue: '0.0000 m ✓',
    durationSec: 14,
    subtitles: [
      { at: 0.0, text: 'Task 01：建贴墙局部系，精算椅子方位与三组面距' },
      { at: 0.50, text: '绕前左角旋转 90° 后，内部相对距离与 65° 门角零变化' },
    ],
  },
  {
    id: 'task_02',
    sceneKind: 't02',
    taskIndex: 2,
    badge: 'TASK 02',
    title: '球方五位体积 & 椅脚面接触辨析',
    llmRoleTitle: 'LLM：五分支推球 + 接触拓扑判读',
    llmCognitiveBullets: [
      '开辟 5 个沙盒分支沿法向推球测体积',
      '测出椅脚与地面真实面接触 0.0121 m²',
      '严格区分面接触、边角接触与穿模重叠',
    ],
    toolSteps: [
      { tool: 'fork_branch ×5', action: '球心置于 0 → 2.75m 五组独立位置', cite: '#c04' },
      { tool: 'measure_relation', action: '计算正方体内外球冠体积占比', cite: '#c15' },
      { tool: 'query_slab_contact', action: '椅脚面接触 0.0121m² · 重叠为 0', cite: '#c22' },
    ],
    statsBadge: '22 轮 · 38 次调用',
    visionBadge: '4 次视觉体检 Agree ✓ · 180 数溯源',
    kpiLeftLabel: '五球位体积误差',
    kpiLeftValue: '< 0.11%（5 分支）',
    kpiRightLabel: '椅脚接触 / 重叠',
    kpiRightValue: '0.0121 m² / 0 重叠',
    durationSec: 15,
    subtitles: [
      { at: 0.0, text: 'Task 02：5 个分支沿法向推球，精算正方体内外体积' },
      { at: 0.52, text: '辨析椅脚 0.0121 m² 面接触，不把接触误判为穿模' },
    ],
  },
  {
    id: 'task_03',
    sceneKind: 't03',
    taskIndex: 3,
    badge: 'TASK 03',
    title: '净尺寸扣重 & 球 1 m² 截面反解',
    llmRoleTitle: 'LLM：并集去重扣面积 + 截面求高',
    llmCognitiveBullets: [
      '不扣门窗框直接测出墙体净开口宽高',
      '椅腿座面做二维并集投影，仅扣重一次',
      '在球下半区反解 1.0 m² 水平截面高度',
    ],
    toolSteps: [
      { tool: 'inspect_slab_features', action: '测出净门洞 1.0×2.1m · 窗洞 1.4m', cite: '#c05' },
      { tool: 'slice_section', action: '地板 19.20m² 扣椅子并集 0.23m²', cite: '#c11' },
      { tool: 'slice_section', action: '反解 1.0m² 截面距球底 0.1747m', cite: '#c19' },
    ],
    statsBadge: '36 轮 · 36 次调用',
    visionBadge: '5 次视觉复核 (2 分歧几何终裁) · 170 数溯源',
    kpiLeftLabel: '地板净面积 → 扣椅',
    kpiLeftValue: '19.20 → 18.97 m²',
    kpiRightLabel: '1m² 截面高 (网格/解析)',
    kpiRightValue: '0.1747 / 0.1744 m',
    durationSec: 14,
    subtitles: [
      { at: 0.0, text: 'Task 03：测房间门窗净开口，多部件并集单次扣重' },
      { at: 0.52, text: '反解球下半区 1.0 m² 截面高 0.1747 m（解析解 0.1744 m）' },
    ],
  },
  {
    id: 'task_04',
    sceneKind: 't04',
    taskIndex: 4,
    badge: 'TASK 04',
    title: '家具四项合规与口语改写鲁棒性',
    llmRoleTitle: 'LLM：口语规则映射 + 单位归一化',
    llmCognitiveBullets: [
      '将“1200 mm”等口语自动换算为 1.20 m',
      '按门洞室内底边测出椅距门仅 0.4700 m',
      '四项逐条判读，3 组改写题 4/4 全通过',
    ],
    toolSteps: [
      { tool: 'build_scene_graph', action: '提取地板边界与门洞底边线段', cite: '#c02' },
      { tool: 'evaluate_constraints', action: '归一化毫米单位并核查四项规则', cite: '#c08' },
      { tool: 'measure_relation', action: '定位违规：椅距门 0.4700m < 1m', cite: '#c14' },
    ],
    statsBadge: '15 轮 · 17 次调用',
    visionBadge: '2 次视觉体检 Agree ✓ · 98 数溯源',
    kpiLeftLabel: '椅子距门实测值',
    kpiLeftValue: '0.4700 m（违规）',
    kpiRightLabel: '口语改写鲁棒对比',
    kpiRightValue: 'LLM 4/4 vs 基线 0/3',
    durationSec: 15,
    subtitles: [
      { at: 0.0, text: 'Task 04：将不同口语与毫米单位自动对齐合规检查' },
      { at: 0.52, text: '检出椅距门 0.47 米违规，3 组改写提示词 4/4 全过' },
    ],
  },
  {
    id: 'task_05',
    sceneKind: 't05',
    taskIndex: 5,
    badge: 'TASK 05 · 深拆 ①',
    title: '三摆位比选与标准房 / 1.2m 窄房修复',
    llmRoleTitle: 'LLM 推理：多克隆分支比选与避障',
    llmCognitiveBullets: [
      '标准房 (4.8m)：优选位置2 (位移0.90m)，修复位置1右移至 1.0700m',
      '1.2m 窄房变体：固定“右移”规则直接穿出右墙失败',
      '窄房变体中改沿纵深 (+v) 退避，修复后门距 1.5036m',
    ],
    toolSteps: [
      { tool: 'fork_branch ×11', action: '标准房修复 +u 0.60m → 门距 1.0700m', cite: '#c06' },
      { tool: 'transform_parts', action: '1.2m窄房变体：改沿 +v 纵深退避', cite: '#c29' },
      { tool: 'evaluate_constraints', action: '窄房变体复检：门距 1.5036m 合规', cite: '#c41' },
    ],
    statsBadge: '标准 40轮/50次 · 窄房 13轮',
    visionBadge: '3 次视觉复核 Agree ✓ · 169 数溯源',
    kpiLeftLabel: '标准房(4.8m)修复门距',
    kpiLeftValue: '1.0700 m (+u 0.60m)',
    kpiRightLabel: '窄房变体(1.2m)修复门距',
    kpiRightValue: '1.5036 m (+v 退避)',
    durationSec: 26,
    subtitles: [
      { at: 0.0, text: 'Task 05：标准 4.8m 房内位置 1 右移 0.60m 即可达 1.0700m' },
      { at: 0.36, text: '但在 1.2m 窄房扰动变体中，固定右移规则会撞穿右侧墙体' },
      { at: 0.70, text: '窄房变体下 Agent 改沿纵深退避至 1.5036 米，复检四项合规' },
    ],
  },
  {
    id: 'task_06',
    sceneKind: 't06',
    taskIndex: 6,
    badge: 'TASK 06 · 深拆 ②',
    title: '四态联动：扩宽 · 圆窗 · 缩回居中',
    llmRoleTitle: 'LLM 编排：墙—窗—地—画联动约束',
    llmCognitiveBullets: [
      '扩至 6.0m：延展墙地、右墙携画同步平移',
      '反解等面积圆窗半径 R=0.7899m 重塑窗框',
      '缩回 5.4m 自动保持正中，房间 14 构件全水密',
    ],
    toolSteps: [
      { tool: 'transform_parts', action: '向右扩至 6.0m，右墙携挂画同步外移', cite: '#c09' },
      { tool: 'slice_section', action: '重开 R=0.7899m 等面积圆洞与窗框', cite: '#c21' },
      { tool: 'measure_relation', action: '缩回 5.4m 校验窗心 u=2.7000m 居中', cite: '#c33' },
    ],
    statsBadge: '32 轮 · 35 次调用',
    visionBadge: '3 次视觉复核 (1 分歧几何终裁) · 129 数溯源',
    kpiLeftLabel: '等面积圆窗半径',
    kpiLeftValue: 'R = 0.7899 m',
    kpiRightLabel: '5.4m 回调居中核验',
    kpiRightValue: 'u = 2.7000 m · 水密 ✓',
    durationSec: 27,
    subtitles: [
      { at: 0.0, text: 'Task 06：编排墙、窗、地、画多部件参数化联动改模' },
      { at: 0.35, text: '4.8m 扩至 6.0m 携画右移，再重塑等面积圆形窗' },
      { at: 0.70, text: '缩回 5.4m 后圆窗保持居中，导出房间 14 构件独立校验水密' },
    ],
  },
  {
    id: 'task_07',
    sceneKind: 't07',
    taskIndex: 7,
    badge: 'TASK 07',
    title: '正方体拉高 3m & 球底切平封口',
    llmRoleTitle: 'LLM：双副本布尔切封 + 水密体检',
    llmCognitiveBullets: [
      '副本 1：保持底面不动，将顶面拉升至 3.0m',
      '副本 2：距球底 0.50m 切除下部并平面封口',
      '子进程重读检验：水密封闭、0 破洞、0 重复面',
    ],
    toolSteps: [
      { tool: 'fork_branch ×2', action: '建立长方体拉高与切球两个独立副本', cite: '#c03' },
      { tool: 'slice_section', action: 'h=0.50m 水平切球并生成平面封口盖', cite: '#c12' },
      { tool: 'inspect_part', action: '核验水密封闭 · 0 破洞 · 误差 0.094%', cite: '#c18' },
    ],
    statsBadge: '18 轮 · 20 次调用',
    visionBadge: '3 次视觉复核 (1 分歧几何终裁) · 96 数溯源',
    kpiLeftLabel: '切封后网格体检',
    kpiLeftValue: '0 破洞 · 0 重复面 ✓',
    kpiRightLabel: '球冠体积相对误差',
    kpiRightValue: '0.094%（< 0.3%）',
    durationSec: 15,
    subtitles: [
      { at: 0.0, text: 'Task 07：双分支完成正方体拉高 3m 与球底切平封口' },
      { at: 0.52, text: '切口平面封盖水密，零边界边，体积相对偏差 0.094%' },
    ],
  },
  {
    id: 'task_08',
    sceneKind: 't08',
    taskIndex: 8,
    badge: 'TASK 08 · 深拆 ③',
    title: '几何反推门轴 & 0°→90° 连续扫掠',
    llmRoleTitle: 'LLM 推理：把手定轴 + 18 次二分扫掠',
    llmCognitiveBullets: [
      '由门把手位置反推远侧窄面中线真实转轴',
      '状态 1 全程无碰（最近间距 0.0835m）',
      '状态 2 经 18 次二分加密扫掠锁定 0.1° 碰撞角',
    ],
    toolSteps: [
      { tool: 'measure_relation', action: '定位把手对侧竖直窄面中线转轴', cite: '#c05' },
      { tool: 'sweep_collision ×18', action: '0°→90° 二分加密搜索碰椅角度', cite: '#c24' },
      { tool: 'visual_check', action: '锁定首碰 20.9° · 重叠 [21.0°, 77.1°]', cite: '#c36' },
    ],
    statsBadge: '37 轮 · 38 次调用',
    visionBadge: '2 次视觉体检 Agree ✓ · 138 数溯源',
    kpiLeftLabel: '状态 2 首次碰椅角',
    kpiLeftValue: '20.9°（精确至 0.1°）',
    kpiRightLabel: '状态 2 重叠区间',
    kpiRightValue: '[21.0°, 77.1°] ✓',
    durationSec: 25,
    subtitles: [
      { at: 0.0, text: 'Task 08 深拆：由门把手几何反推远侧窄面真实转轴' },
      { at: 0.38, text: '连续 18 次扫掠求交，在角度域由粗到细二分逼近' },
      { at: 0.72, text: '精准锁定 20.9° 首次碰椅，重叠区间 [21.0°, 77.1°]！' },
    ],
  },
  {
    id: 'task_09',
    sceneKind: 't09',
    taskIndex: 9,
    badge: 'TASK 09 · 深拆 ④',
    title: '零元数据盲识件 · 粘连切分 · 未知拒答',
    llmRoleTitle: 'LLM 破案：53 次几何取证（0 元数据）',
    llmCognitiveBullets: [
      '严禁读名称材质，纯靠三维形状与接触推理',
      '凭「后墙是否贯通开洞」区分同尺寸窗与画',
      '自动切分粘连网格，悬空孤立框诚实标未知',
    ],
    toolSteps: [
      { tool: 'inspect_slab_features', action: '探测墙体贯通开口：穿洞=窗 / 实心=画', cite: '#c14' },
      { tool: 'query_slab_contact', action: '归组门扇把手门框并锁定宿主墙体', cite: '#c28' },
      { tool: 'annotate_part ×18', action: '切分粘连件，悬空框诚实标 unknown', cite: '#c47' },
    ],
    statsBadge: '19 轮 · 53 次调用',
    visionBadge: '3 次视觉复核 (3 分歧几何终裁) · 121 数溯源',
    kpiLeftLabel: '纯几何盲识件调用',
    kpiLeftValue: '53 次取证 · 0 元数据',
    kpiRightLabel: '粘连与未知项变体',
    kpiRightValue: '3 / 3 通过（B2 为 1/3）',
    durationSec: 26,
    subtitles: [
      { at: 0.0, text: 'Task 09：剥离名称材质，经 53 次纯几何取证识别构件角色' },
      { at: 0.36, text: '依据宿主墙是否具贯通开口，区分同尺寸窗户与挂画' },
      { at: 0.70, text: '切分连通粘连网格，对证据不足的悬空框标注为 unknown' },
    ],
  },
  {
    id: 'task_10',
    sceneKind: 't10',
    taskIndex: 10,
    badge: 'TASK 10 · 精密装配',
    title: '火箭三异形插脚配准与 47 步盲对接',
    llmRoleTitle: 'LLM 规划：截面指纹配准 + 防撞下降',
    llmCognitiveBullets: [
      '切片提取三异形插脚与凹槽两两定距指纹',
      '求解唯一刚体配准：偏航 +40°、平移 0.696m',
      '先空中水平对准，再分 47 步竖直无穿插落座',
    ],
    toolSteps: [
      { tool: 'inspect_slab_features', action: '提取火箭三插脚与发射台凹槽指纹', cite: '#c06' },
      { tool: 'transform_parts', action: '空中对准：转 +40.00° · 平移 0.6964m', cite: '#c17' },
      { tool: 'sweep_collision', action: '竖直 47 步下降 0.90m · 0 穿插到位', cite: '#c26' },
    ],
    statsBadge: '27 轮 · 32 次调用',
    visionBadge: '4 次视觉复核 (2 分歧几何终裁) · 143 数溯源',
    kpiLeftLabel: '唯一刚体配准解',
    kpiLeftValue: '+40.00° · 0.6964 m',
    kpiRightLabel: '47 步下降与跨格式',
    kpiRightValue: '0 穿插 · 4mm 环隙 ✓',
    durationSec: 27,
    subtitles: [
      { at: 0.0, text: 'Task 10：火箭三异形插脚非对称分布，径向环隙 4 毫米' },
      { at: 0.36, text: '切片提取插脚与凹槽几何指纹，解出 +40° 唯一配准角' },
      { at: 0.70, text: '先空中对准再 47 步无穿插落座，GLB 与 IFC 双格式均验证通过' },
    ],
  },
  {
    id: 'act3_outro',
    sceneKind: 'outro',
    badge: '总结与归档核验',
    title: '跨场景泛化验证与工具数值溯源',
    llmRoleTitle: '跨场景测试与评测汇总',
    llmCognitiveBullets: [
      '引擎未改代码测试「双门洁净室」与「8 孔工装」',
      '官方 GLB / IFC / USD 共 14/14 实盘通过并支持回放',
      '14 条官方实盘 1,631 个小数绑定 [#call_id] 记录',
    ],
    toolSteps: [
      { tool: '跨场景测试 ①', action: '封闭双门洁净室推车退避 → 净距 1.27m 合规', cite: 'OOD-1' },
      { tool: '跨场景测试 ②', action: '8 孔工装 210mm 超差拒收 + 6 销配准压装', cite: 'OOD-2' },
      { tool: '成对与溯源汇总', action: '标准 3/3 平 · 扰动 7/7 vs B2 1/7 · 1,631 数溯源', cite: 'PASS' },
    ],
    statsBadge: '官方 14/14 · 跨界 2/2',
    visionBadge: '标准与B2持平(3/3) · 扰动 7/7 vs 1/7',
    kpiLeftLabel: '官方实盘与跨界测试',
    kpiLeftValue: '14/14 官方 + 2/2 跨界',
    kpiRightLabel: '官方实盘小数溯源',
    kpiRightValue: '1,631 项绑定工具记录',
    durationSec: 28,
    subtitles: [
      { at: 0.0, text: '除 10 道赛题外，还在双门洁净室与 8 孔工装场景完成测试' },
      { at: 0.38, text: '标准场景与 B2 同为 3/3；7 组扰动变体上 Agent 7/7 对比 B2 1/7' },
      { at: 0.72, text: '全部实盘轨迹、B2 规则基线与已知能力边界均在仓库公开可查' },
    ],
  },
];

export const SAMPLE_VIDEO_CHAPTERS: VideoChapterSpec[] = [
  { ...FULL_VIDEO_CHAPTERS[0], durationSec: 5 },
  { ...FULL_VIDEO_CHAPTERS[1], durationSec: 5 },
  { ...FULL_VIDEO_CHAPTERS[8], durationSec: 5 },
  { ...FULL_VIDEO_CHAPTERS[10], durationSec: 5 },
];

export interface ResolvedFrameState {
  chapter: VideoChapterSpec;
  chapterIndex: number;
  totalChapters: number;
  localSec: number;
  localProgress: number;
  activeSubtitle: string;
  completedTaskCount: number;
  currentTaskNum: number;
}

export function resolveVideoFrame(
  frame: number,
  mode: 'sample' | 'full'
): ResolvedFrameState {
  const chapters = mode === 'sample' ? SAMPLE_VIDEO_CHAPTERS : FULL_VIDEO_CHAPTERS;
  const totalSec = chapters.reduce((acc, c) => acc + c.durationSec, 0);
  const clampedSec = Math.max(0, Math.min(totalSec - 0.001, frame / VIDEO_FPS));

  let acc = 0;
  let chosenIdx = chapters.length - 1;
  let localSec = 0;

  for (let i = 0; i < chapters.length; i++) {
    const dur = chapters[i].durationSec;
    if (clampedSec < acc + dur || i === chapters.length - 1) {
      chosenIdx = i;
      localSec = clampedSec - acc;
      break;
    }
    acc += dur;
  }

  const ch = chapters[chosenIdx];
  const localProgress = Math.max(0, Math.min(1, localSec / ch.durationSec));

  let activeSubtitle = ch.subtitles[0]?.text ?? '';
  for (const cue of ch.subtitles) {
    if (localProgress >= cue.at) {
      activeSubtitle = cue.text;
    }
  }

  let currentTaskNum = 0;
  if (ch.sceneKind === 'outro') {
    currentTaskNum = 11;
  } else if (ch.taskIndex) {
    currentTaskNum = ch.taskIndex;
  }

  const completedTaskCount =
    ch.sceneKind === 'outro' ? 10 : ch.taskIndex ? ch.taskIndex - 1 : 0;

  return {
    chapter: ch,
    chapterIndex: chosenIdx,
    totalChapters: chapters.length,
    localSec,
    localProgress,
    activeSubtitle,
    completedTaskCount,
    currentTaskNum,
  };
}
