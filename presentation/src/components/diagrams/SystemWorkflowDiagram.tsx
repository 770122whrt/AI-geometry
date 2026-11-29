import React, { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { ArrowRight, CheckCircle2 } from 'lucide-react';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from '../three/CadStudioCanvas';

interface SystemWorkflowDiagramProps {
  activeStep: number;
  onSelectStep: (step: number) => void;
}

const ROLE_COLORS: Record<string, { color: string; edge: string; opacity?: number }> = {
  p03: { color: '#CBD5E1', edge: '#475569' },
  p05: { color: '#FFFFFF', edge: '#64748B', opacity: 0.55 },
  p08: { color: '#FFFFFF', edge: '#64748B', opacity: 0.65 },
  p06: { color: '#FFFFFF', edge: '#64748B', opacity: 0.55 },
  p12: { color: '#7C3AED', edge: '#2E1065' },
  p02: { color: '#F59E0B', edge: '#78350F' },
  p01: { color: '#0284C7', edge: '#0C4A6E' },
  p14: { color: '#38BDF8', edge: '#0284C7', opacity: 0.72 },
  p07: { color: '#EA580C', edge: '#7C2D12' },
  p10: { color: '#FB923C', edge: '#9A3412' },
  p15: { color: '#10B981', edge: '#064E3B' },
  p16: { color: '#6366F1', edge: '#312E81' },
  p09: { color: '#6366F1', edge: '#312E81' },
  p04: { color: '#6366F1', edge: '#312E81' },
};

const Workflow3DRoomScene: React.FC<{ stageIdx: number }> = ({ stageIdx }) => {
  const parts = useExtractedGlbParts('/models/room_main.glb');
  const safeChairRef = useRef<THREE.Group>(null);

  const doorPart = parts.find((p) => p.name.startsWith('p12'));
  const chairPart = parts.find((p) => p.name.startsWith('p15'));

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (safeChairRef.current) {
      const k =
        stageIdx === 2
          ? THREE.MathUtils.smoothstep((Math.sin(t * 2.0) + 1) * 0.5, 0.1, 0.9)
          : 1;
      safeChairRef.current.position.set(1.05 * k, 0, -0.72 * k);
    }
  });

  return (
    <group>
      {parts.map((p, idx) => {
        const key = p.name.slice(0, 3);
        const isWall = key === 'p05' || key === 'p06' || key === 'p08';
        const isChair = key === 'p15';
        const info = ROLE_COLORS[key] ?? { color: '#94A3B8', edge: '#334155' };

        let color = info.color;
        let opacity = info.opacity ?? 0.95;
        let edge = info.edge;

        if (stageIdx === 0) {
          color = isWall ? '#F8FAFC' : idx % 2 === 0 ? '#DBEAFE' : '#E2E8F0';
          opacity = isWall ? 0.5 : 0.95;
          edge = '#334155';
        } else if (stageIdx === 3) {
          color = isWall ? '#F1F5F9' : '#CBD5E1';
          opacity = isWall ? 0.48 : 0.96;
          edge = '#475569';
        } else if (stageIdx === 4) {
          edge = isWall ? '#64748B' : '#059669';
        }

        if (isChair && stageIdx >= 2) {
          return null;
        }

        return (
          <CadPartMesh
            key={`rm-${stageIdx}-${p.name}`}
            geometry={p.geometry}
            color={color}
            opacity={opacity}
            edgeColor={edge}
          />
        );
      })}

      {stageIdx === 1 && (
        <group position={[4.68, 0.04, -1.92]}>
          <mesh position={[1.5, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
            <cylinderGeometry args={[0.055, 0.055, 3.0, 18]} />
            <meshBasicMaterial color="#10B981" />
          </mesh>
          <mesh position={[3.1, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
            <coneGeometry args={[0.14, 0.34, 18]} />
            <meshBasicMaterial color="#10B981" />
          </mesh>
          <mesh position={[0, 0, 1.25]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.055, 0.055, 2.5, 18]} />
            <meshBasicMaterial color="#0284C7" />
          </mesh>
          <mesh position={[0, 0, 2.6]} rotation={[Math.PI / 2, 0, 0]}>
            <coneGeometry args={[0.14, 0.34, 18]} />
            <meshBasicMaterial color="#0284C7" />
          </mesh>
          <mesh position={[0, 1.3, 0]}>
            <cylinderGeometry args={[0.055, 0.055, 2.6, 18]} />
            <meshBasicMaterial color="#7C3AED" />
          </mesh>
          <mesh position={[0, 2.7, 0]}>
            <coneGeometry args={[0.14, 0.34, 18]} />
            <meshBasicMaterial color="#7C3AED" />
          </mesh>
        </group>
      )}

      {stageIdx >= 2 && chairPart && (
        <group>
          {stageIdx === 2 && (
            <CadPartMesh
              geometry={chairPart.geometry}
              color="#FB7185"
              opacity={0.38}
              edgeColor="#BE123C"
            />
          )}

          <group ref={safeChairRef}>
            <CadPartMesh
              geometry={chairPart.geometry}
              color={stageIdx === 3 ? '#94A3B8' : '#10B981'}
              opacity={0.96}
              edgeColor={stageIdx === 3 ? '#334155' : '#064E3B'}
            />
          </group>

          {doorPart && stageIdx !== 3 && (
            <mesh
              position={[doorPart.box.min.x + 0.05, 0.03, doorPart.box.max.z]}
              rotation={[-Math.PI / 2, 0, 0]}
            >
              <circleGeometry args={[1.05, 36, 0, Math.PI / 2]} />
              <meshBasicMaterial
                color={stageIdx === 4 ? '#10B981' : '#F59E0B'}
                transparent
                opacity={0.36}
                side={THREE.DoubleSide}
              />
            </mesh>
          )}
        </group>
      )}
    </group>
  );
};

// High-Density Visual Flow Block for the Selected Stage (ZERO Empty Whitespace, ZERO Verbose Sentences!)
const StageVisualFlowBoard: React.FC<{ idx: number }> = ({ idx }) => {
  if (idx === 0) {
    return (
      <div className="h-full rounded-2xl bg-white border-2 border-purple-200 p-3 flex flex-col gap-2.5">
        <div className="flex-1 grid grid-cols-3 gap-2.5">
          {['GLB 网格', 'USD 场景', 'IFC 建筑'].map((fmt) => (
            <div
              key={fmt}
              className="rounded-xl bg-purple-50 border border-purple-200 flex items-center justify-center text-[20px] font-black text-[#513F9D]"
            >
              {fmt}
            </div>
          ))}
        </div>

        <div className="py-2 px-4 rounded-xl bg-[#513F9D] text-white text-center text-[19px] font-black shrink-0">
          ⬇ 统一尺寸单位 · 自动拆成独立零件
        </div>

        <div className="flex-1 grid grid-cols-4 gap-2">
          {['墙体', '房门', '窗户', '桌椅'].map((part) => (
            <div
              key={part}
              className="rounded-xl bg-emerald-50 border border-emerald-300 flex items-center justify-center text-[19px] font-black text-emerald-800"
            >
              ✓ {part}
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (idx === 1) {
    return (
      <div className="h-full rounded-2xl bg-white border-2 border-sky-200 p-3 flex flex-col gap-2.5">
        <div className="flex-1 grid grid-cols-2 gap-3">
          <div className="px-3 rounded-xl bg-sky-50 border border-sky-200 flex items-center justify-center text-[19.5px] font-black text-[#0369A1]">
            1. 找地板定上下方向
          </div>
          <div className="px-3 rounded-xl bg-sky-50 border border-sky-200 flex items-center justify-center text-[19.5px] font-black text-[#0369A1]">
            2. 顺墙面定左右朝向
          </div>
        </div>

        <div className="py-2 px-4 rounded-xl bg-[#225CAF] text-white text-center text-[19px] font-black shrink-0">
          ⬇ 按空间位置关系自动认出部件角色
        </div>

        <div className="flex-1 grid grid-cols-3 gap-2">
          <div className="rounded-xl bg-blue-50 border border-blue-200 flex items-center justify-center text-[18px] font-black text-blue-900">
            嵌在墙洞 = 窗
          </div>
          <div className="rounded-xl bg-purple-50 border border-purple-200 flex items-center justify-center text-[18px] font-black text-purple-900">
            贴地能转 = 门
          </div>
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-[18px] font-black text-emerald-900">
            摆在地面 = 椅
          </div>
        </div>
      </div>
    );
  }

  if (idx === 2) {
    return (
      <div className="h-full rounded-2xl bg-white border-2 border-purple-200 p-3 flex flex-col gap-2.5">
        <div className="flex-1 rounded-xl bg-purple-50 border border-purple-200 px-4 flex items-center justify-between">
          <span className="text-[20px] font-black text-[#513F9D]">大模型 (LLM)</span>
          <span className="text-[18.5px] font-extrabold text-slate-800">
            读懂指令 · 规划操作先后顺序
          </span>
        </div>

        <div className="flex-1 rounded-xl bg-sky-50 border border-sky-200 px-4 flex items-center justify-between">
          <span className="text-[20px] font-black text-[#0369A1]">几何引擎</span>
          <span className="text-[18.5px] font-extrabold text-slate-800">
            测距离 · 查开门碰撞 · 对孔位 · 改窗
          </span>
        </div>

        <div className="py-2 px-4 rounded-xl bg-emerald-600 text-white text-center text-[19px] font-black shrink-0">
          ✓ 先在沙盒副本试算，零碰撞才正式保存
        </div>
      </div>
    );
  }

  if (idx === 3) {
    return (
      <div className="h-full rounded-2xl bg-white border-2 border-amber-200 p-3 flex flex-col gap-2.5">
        <div className="flex-1 grid grid-cols-2 gap-3">
          <div className="px-3 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center text-[19px] font-black text-amber-900">
            屏蔽前文聊天记录
          </div>
          <div className="px-3 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center text-[19px] font-black text-amber-900">
            单看灰白渲染图检查
          </div>
        </div>

        <div className="flex-1 grid grid-cols-2 gap-3">
          <div className="px-3 rounded-xl bg-emerald-50 border-2 border-emerald-400 flex items-center justify-center text-[19px] font-black text-emerald-800">
            ✓ 布局正常 ➔ 直接放行
          </div>
          <div className="px-3 rounded-xl bg-rose-50 border-2 border-rose-300 flex items-center justify-center text-[19px] font-black text-rose-800">
            ↺ 方向存疑 ➔ 退回重算
          </div>
        </div>

        <div className="py-2 px-4 rounded-xl bg-[#C2410C] text-white text-center text-[18.5px] font-black shrink-0">
          只把关大方向 · 绝不用肉眼改写精确坐标
        </div>
      </div>
    );
  }

  return (
    <div className="h-full rounded-2xl bg-white border-2 border-emerald-300 p-3 flex flex-col gap-2.5">
      <div className="flex-1 rounded-xl bg-emerald-50 border border-emerald-200 px-4 flex items-center justify-between">
        <span className="text-[20px] font-black text-emerald-900">碰撞与边界核验</span>
        <span className="text-[18.5px] font-extrabold text-emerald-800">
          确认门扇轨迹与墙体净距全部合规 ✓
        </span>
      </div>

      <div className="flex-1 rounded-xl bg-sky-50 border border-sky-200 px-4 flex items-center justify-between">
        <span className="text-[20px] font-black text-[#0369A1]">三维模型体检</span>
        <span className="text-[18.5px] font-extrabold text-slate-800">
          自动重读检查表面闭合无破洞 ✓
        </span>
      </div>

      <div className="py-2 px-4 rounded-xl bg-emerald-600 text-white text-center text-[19px] font-black shrink-0">
        ✓ 导出完整可用三维模型 + 结构化几何参数
      </div>
    </div>
  );
};

const WORKFLOW_STAGES = [
  {
    num: '01',
    shortTitle: '统一读入拆件',
    subTag: 'GLB / USD / IFC',
    line1: '兼容主流三维格式',
    line2: '自动拆成独立零件',
    bottomPill: '无需人工命名',
    pillBg: 'bg-[#513F9D]',
    headerGrad: 'from-[#7030A0] via-[#5B21B6] to-[#4C1D95]',
    ring: 'ring-[#7030A0]',
    fullTitle: '兼容主流三维格式，自动拆成独立可操作零件',
    sceneBadge: '无名模型 ➔ 16 个独立零件',
    heroNum: '免命名',
    heroTitle: '自动拆出独立件',
    heroSub: 'GLB · USD · IFC 直接读入',
    heroBg: 'from-[#7030A0] to-[#4C1D95]',
  },
  {
    num: '02',
    shortTitle: '摆正与认部件',
    subTag: '自动看懂空间结构',
    line1: '自动对齐墙地方向',
    line2: '认出门 · 窗 · 桌椅',
    bottomPill: '怎么旋转都不乱',
    pillBg: 'bg-[#225CAF]',
    headerGrad: 'from-[#225CAF] via-[#0284C7] to-[#0369A1]',
    ring: 'ring-[#225CAF]',
    fullTitle: '自动对齐房间方向，按位置认清门窗与家具',
    sceneBadge: '自动建方向 + 认清部件角色',
    heroNum: '自建轴',
    heroTitle: '部件角色全认清',
    heroSub: '跨软件格式与旋转均一致',
    heroBg: 'from-[#225CAF] to-[#0369A1]',
  },
  {
    num: '03',
    shortTitle: 'AI规划×精算',
    subTag: '各司其职 · 沙盒试错',
    line1: 'AI 负责规划步骤',
    line2: '几何引擎算准毫米',
    bottomPill: '零碰撞才正式保存',
    pillBg: 'bg-[#6D28D9]',
    headerGrad: 'from-[#6D28D9] via-[#5B21B6] to-[#3B0764]',
    ring: 'ring-[#7030A0]',
    fullTitle: 'AI 负责规划操作步骤，几何引擎在沙盒精确计算',
    sceneBadge: '开门碰撞检测 + 安全移椅',
    heroNum: '毫米级',
    heroTitle: '沙盒安全精算',
    heroSub: '不撞门 · 不穿墙 · 原图无损',
    heroBg: 'from-[#6D28D9] to-[#4C1D95]',
  },
  {
    num: '04',
    shortTitle: '独立视觉复核',
    subTag: '屏蔽前文防顺从',
    line1: '不看历史聊天记录',
    line2: '独立检查空间布局',
    bottomPill: '存疑自动退回重算',
    pillBg: 'bg-[#C2410C]',
    headerGrad: 'from-[#D97706] via-[#EA580C] to-[#C2410C]',
    ring: 'ring-amber-600',
    fullTitle: '屏蔽前文聊天记录独立看图，交叉把关整体布局',
    sceneBadge: '灰白渲染图 · 独立复核',
    heroNum: '防附和',
    heroTitle: '异常方位打回重算',
    heroSub: '只查大方向 · 不改精确坐标',
    heroBg: 'from-[#EA580C] to-[#C2410C]',
  },
  {
    num: '05',
    shortTitle: '几何校验导出',
    subTag: '零干涉 · 闭合网格',
    line1: '逐项确认安全净距',
    line2: '检查模型完整无洞',
    bottomPill: '标准三维文件交付',
    pillBg: 'bg-[#059669]',
    headerGrad: 'from-[#059669] via-[#0D9488] to-[#047857]',
    ring: 'ring-emerald-600',
    fullTitle: '重读核验表面闭合与安全净距，导出可用三维模型',
    sceneBadge: '零碰撞 + 闭合网格导出',
    heroNum: '零破损',
    heroTitle: '完整闭合网格交付',
    heroSub: '可直接接入下游仿真与制造',
    heroBg: 'from-[#059669] to-[#047857]',
  },
];

export const SystemWorkflowDiagram: React.FC<SystemWorkflowDiagramProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const cur = Math.min(Math.max(activeStep, 0), WORKFLOW_STAGES.length - 1);
  const activeStage = WORKFLOW_STAGES[cur];

  return (
    <div className="flex flex-col h-full justify-between gap-4 min-h-0">
      {/* =====================================================================
          HERO WORKFLOW ZONE: 5 LARGE-FONT CARDS + DUAL SELF-CORRECTION LOOPS
      ===================================================================== */}
      <div className="rounded-2xl p-4 bg-white border-2 border-slate-200 shadow-md flex flex-col justify-between shrink-0">
        <div className="grid grid-cols-5 gap-3.5 items-stretch">
          {WORKFLOW_STAGES.map((s, idx) => {
            const active = idx === cur;
            return (
              <div key={s.num} className="relative flex items-stretch">
                <div
                  onClick={() => onSelectStep(idx)}
                  className={`w-full rounded-2xl overflow-hidden bg-[#F6F4FC] border-2 flex flex-col justify-between cursor-pointer transition-all ${
                    active
                      ? `border-transparent ring-4 ${s.ring} shadow-xl -translate-y-0.5`
                      : 'border-slate-200/90 hover:border-slate-300 shadow-xs'
                  }`}
                >
                  <div
                    className={`bg-gradient-to-r ${s.headerGrad} px-4 py-3 text-white flex items-center justify-between shrink-0`}
                  >
                    <div>
                      <div className="text-[24px] font-black tracking-tight leading-none whitespace-nowrap">
                        {s.shortTitle}
                      </div>
                      <div className="text-[14px] font-extrabold text-white/90 mt-1 whitespace-nowrap">
                        {s.subTag}
                      </div>
                    </div>
                    <span className="font-mono-num text-[36px] font-black text-white/35 leading-none select-none">
                      {s.num}
                    </span>
                  </div>

                  <div className="p-3 flex-1 flex flex-col justify-between gap-2">
                    <div className="bg-white rounded-xl border border-slate-200/90 px-2.5 py-2 text-center space-y-1">
                      <div className="text-[18.5px] font-black text-slate-900 whitespace-nowrap">
                        {s.line1}
                      </div>
                      <div className="text-[18.5px] font-black text-[#513F9D] whitespace-nowrap">
                        {s.line2}
                      </div>
                    </div>

                    <div
                      className={`py-1.5 px-2.5 rounded-xl text-white text-[16px] font-black text-center whitespace-nowrap ${s.pillBg}`}
                    >
                      {s.bottomPill}
                    </div>
                  </div>
                </div>

                {idx < WORKFLOW_STAGES.length - 1 && (
                  <div className="absolute -right-3 top-1/2 -translate-y-1/2 z-20 w-6 h-6 rounded-full bg-white border-2 border-[#513F9D] flex items-center justify-center shadow-sm">
                    <ArrowRight className="w-3.5 h-3.5 text-[#513F9D]" />
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Dual Closed-Loop Return Arrows */}
        <div className="mt-2.5 px-1">
          <svg viewBox="0 0 1420 54" className="w-full h-[48px] overflow-visible">
            <rect x="4" y="16" width="452" height="36" rx="10" fill="#EEF2FF" stroke="#513F9D" strokeWidth="2" />
            <text x="230" y="40" textAnchor="middle" fill="#31105E" fontSize="17.5" fontWeight="900">
              核心分工：AI 负责想步骤 · 几何引擎负责算毫厘
            </text>

            <path d="M 600 0 L 600 16 M 820 16 L 820 5" fill="none" stroke="#7030A0" strokeWidth="3.5" strokeDasharray="5 3" />
            <polygon points="820,-2 813,9 827,9" fill="#7030A0" />
            <rect x="484" y="16" width="430" height="36" rx="10" fill="#F3E8FF" stroke="#7030A0" strokeWidth="2" />
            <text x="699" y="40" textAnchor="middle" fill="#513F9D" fontSize="17.5" fontWeight="900">
              ↻ 沙盒自纠错：试改撞门或越界 ➔ 自动撤回重找
            </text>

            <path d="M 1140 0 L 1140 16 M 968 16 L 968 5" fill="none" stroke="#D97706" strokeWidth="3.5" />
            <polygon points="968,-2 961,9 975,9" fill="#D97706" />
            <rect x="940" y="16" width="474" height="36" rx="10" fill="#FEF3C7" stroke="#D97706" strokeWidth="2" />
            <text x="1177" y="40" textAnchor="middle" fill="#92400E" fontSize="17.5" fontWeight="900">
              ↶ 视觉交叉复核：发现方位异常 ➔ 退回 03 重新计算
            </text>
          </svg>
        </div>
      </div>

      {/* =====================================================================
          BOTTOM DENSE ZONE: 4-COL 3D + 5-COL VISUAL FLOW + 3-COL GIANT HERO KPI
      ===================================================================== */}
      <div className="rounded-2xl overflow-hidden border-2 border-[#513F9D]/30 shadow-lg bg-[#F6F4FC] flex-1 min-h-0 flex flex-col">
        <div
          className={`bg-gradient-to-r ${activeStage.headerGrad} px-6 py-2.5 text-white flex items-center justify-between shrink-0`}
        >
          <div className="flex items-center gap-3">
            <span className="px-3 py-0.5 rounded-lg bg-white/20 text-[18px] font-black">
              STEP {activeStage.num}
            </span>
            <span className="text-[26px] font-black tracking-tight">
              {activeStage.fullTitle}
            </span>
          </div>
          <CheckCircle2 className="w-7 h-7 text-white/80" />
        </div>

        <div className="p-3.5 flex-1 min-h-0 grid grid-cols-12 gap-4 items-stretch">
          {/* Left 4 Cols: Compact Live 3D Room */}
          <div className="col-span-4 studio-3d-stage relative overflow-hidden flex flex-col min-h-0">
            <div className="absolute top-2.5 left-2.5 right-2.5 z-20 flex justify-center pointer-events-none">
              <span className="px-3.5 py-1 rounded-xl bg-white/95 border border-slate-200 shadow-xs text-[16px] font-black text-[#513F9D] whitespace-nowrap">
                {activeStage.sceneBadge}
              </span>
            </div>

            <div className="flex-1 w-full min-h-0">
              <CadStudioCanvas
                cameraPosition={[11.2, 5.6, 5.2]}
                target={[7.0, 1.3, -0.2]}
                fov={36}
                gridY={-0.14}
              >
                <Workflow3DRoomScene stageIdx={cur} />
              </CadStudioCanvas>
            </div>
          </div>

          {/* Center 5 Cols: Dense Visual Flow Chips (Zero Empty Air, Zero Paragraphs!) */}
          <div className="col-span-5 min-h-0">
            <StageVisualFlowBoard idx={cur} />
          </div>

          {/* Right 3 Cols: Full-Bleed Giant Hero Metric Tile */}
          <div
            className={`col-span-3 rounded-2xl bg-gradient-to-br ${activeStage.heroBg} text-white p-4 flex flex-col items-center justify-center text-center shadow-md`}
          >
            <div className="font-mono-num text-[44px] font-black leading-none tracking-tight whitespace-nowrap">
              {activeStage.heroNum}
            </div>
            <div className="text-[24px] font-black mt-3 whitespace-nowrap">{activeStage.heroTitle}</div>
            <div className="mt-2.5 px-3 py-1.5 rounded-xl bg-white/18 text-[15.5px] font-extrabold text-white/95 whitespace-nowrap">
              {activeStage.heroSub}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
