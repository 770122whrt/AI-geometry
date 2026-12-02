import React from 'react';
import { SlideShell } from '../components/layout/SlideShell';
import { CommonSlideProps } from './SlidesPart1Intro';
import { UnifiedLayer3DXRayStage } from '../components/three/UnifiedLayer3DXRayStage';
import { SystemWorkflowDiagram } from '../components/diagrams/SystemWorkflowDiagram';
import { RoomSemanticAndCascadeStage, CASCADE_MODELS } from '../components/three/RoomSemanticAndCascadeStage';

// ============================================================================
// P04 · Design Philosophy — Deterministic Geometry Layer Between AI and 3D Mesh
// ============================================================================

export const Slide04FourPillars: React.FC<CommonSlideProps> = (props) => {
  return (
    <SlideShell
      {...props}
      sectionNum="02"
      title="核心思想：AI 规划步骤 × 几何引擎精算毫厘"
      maxSteps={3}
      takeaway="三大设计原则：顺着物体自身建方向、AI 规划与几何精算解耦、沙盒试跑配合闭环自检。"
    >
      <UnifiedLayer3DXRayStage activeStep={props.step} onSelectStep={props.onStepSelect} />
    </SlideShell>
  );
};

// ============================================================================
// P05 · System Closed-Loop Workflow
// ============================================================================

export const Slide05SystemWorkflow: React.FC<CommonSlideProps> = (props) => {
  return (
    <SlideShell
      {...props}
      sectionNum="02"
      title="系统工作流：AI 与几何引擎协同的五步闭环"
      maxSteps={5}
      takeaway="五步闭环：统一读入拆件 ➔ 自动摆正认件 ➔ AI 规划×沙盒精算 ⇄ 独立视觉复核 ➔ 几何校验导出。"
    >
      <SystemWorkflowDiagram activeStep={props.step} onSelectStep={props.onStepSelect} />
    </SlideShell>
  );
};

// ============================================================================
// P06 · Core Technology I — Neuro-Symbolic Spatial Reasoning & Multi-Part Relational Edit
// ============================================================================

export const Slide06RoomAlgorithms: React.FC<CommonSlideProps> = (props) => {
  const activeCard = props.step === 0 ? 0 : props.step === 1 ? 1 : 2;
  const curCascadeIdx = props.step >= 2 ? Math.min(props.step - 2, 3) : 2;

  return (
    <SlideShell
      {...props}
      sectionNum="03"
      title="核心技术 ①：多模态推理识件与墙-窗-地联动改模"
      maxSteps={6}
      takeaway="从看懂结构到联动改模：大模型结合几何证据推理构件角色，并按「墙-地-洞-窗」父子约束同步重塑。"
    >
      <div className="grid grid-cols-12 gap-5 h-full min-h-0">
        {/* Left 5 Cols: Aligned & Animated 3D Room Stage */}
        <div className="col-span-5 h-full min-h-0">
          <RoomSemanticAndCascadeStage activeStep={props.step} onSelectStep={props.onStepSelect} />
        </div>

        {/* Right 7 Cols: Giant-Font, Zero-Whitespace 3-Card Bento Stack */}
        <div className="col-span-7 flex flex-col justify-between gap-3.5 h-full min-h-0">
          {/* =================================================================
              MODULE 01: AI Hypothesis-Verification Spatial Reasoning (NOT Low Heuristic!)
          ================================================================= */}
          <div
            onClick={() => props.onStepSelect(0)}
            className={`rounded-2xl overflow-hidden border-2 flex-1 flex flex-col justify-between cursor-pointer transition-all min-h-0 bg-[#EEF5FC] ${
              activeCard === 0
                ? 'border-transparent ring-4 ring-[#0284C7] shadow-xl'
                : 'border-slate-200/90 shadow-sm hover:shadow-md'
            }`}
          >
            <div className="bg-gradient-to-r from-[#0284C7] to-[#225CAF] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <div className="flex items-baseline gap-3">
                <span className="text-[29px] font-black tracking-tight leading-none">
                  无名构件识别：几何取证 × AI 假设求证
                </span>
              </div>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                01
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-sky-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[24px] font-black text-[#0369A1] pt-0.5">① 客观几何取证</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-sky-100/80 flex items-center justify-center px-2 text-[19px] font-black text-slate-900">
                  提取洞口穿透与贴合拓扑
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-[#7030A0]/40 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[24px] font-black text-[#7030A0] pt-0.5">② AI 推理求证</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-purple-100/80 flex items-center justify-center px-2 text-[18.5px] font-black text-slate-900 whitespace-nowrap">
                  辨析同形窗画 · 归组门部件
                </div>
              </div>

              <div className="rounded-xl bg-[#0284C7] text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[24px] font-black pt-0.5">③ 空间场景建图</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[19px] font-black text-white">
                  生成拓扑图 · 未知项拒答
                </div>
              </div>
            </div>
          </div>

          {/* =================================================================
              MODULE 02: Continuous Motion Sweep & Feasible Space Solving
          ================================================================= */}
          <div
            onClick={() => props.onStepSelect(1)}
            className={`rounded-2xl overflow-hidden border-2 flex-1 flex flex-col justify-between cursor-pointer transition-all min-h-0 bg-[#F3EFFC] ${
              activeCard === 1
                ? 'border-transparent ring-4 ring-[#7030A0] shadow-xl'
                : 'border-slate-200/90 shadow-sm hover:shadow-md'
            }`}
          >
            <div className="bg-gradient-to-r from-[#7030A0] to-[#513F9D] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <div className="flex items-baseline gap-3">
                <span className="text-[29px] font-black tracking-tight leading-none">
                  动态避障求解：门扇连续扫掠 × 室内可行域
                </span>
              </div>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                02
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-purple-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[24px] font-black text-[#513F9D] pt-0.5">① 拓扑反推门轴</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-purple-100/80 flex items-center justify-center px-2 text-[19px] font-black text-slate-900">
                  由把手对侧锁定旋转轴
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-rose-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[24px] font-black text-rose-600 pt-0.5">② 0°–90° 连续扫掠</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-rose-100/80 flex items-center justify-center px-2 text-[19px] font-black text-rose-950">
                  检出 20.9°–77.1° 干涉区
                </div>
              </div>

              <div className="rounded-xl bg-[#513F9D] text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[24px] font-black pt-0.5">③ 求解安全新位</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[19px] font-black text-white">
                  四壁内扣禁区 · 零碰不越墙
                </div>
              </div>
            </div>
          </div>

          {/* =================================================================
              MODULE 03: Wall-Window-Floor Relational Constraint Propagation
          ================================================================= */}
          <div
            onClick={() => props.onStepSelect(4)}
            className={`rounded-2xl overflow-hidden border-2 flex-1 flex flex-col justify-between cursor-pointer transition-all min-h-0 bg-[#EBFBF3] ${
              activeCard === 2
                ? 'border-transparent ring-4 ring-emerald-600 shadow-xl'
                : 'border-slate-200/90 shadow-sm hover:shadow-md'
            }`}
          >
            <div className="bg-gradient-to-r from-[#059669] to-[#0D9488] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <div className="flex items-baseline gap-3">
                <span className="text-[29px] font-black tracking-tight leading-none">
                  墙-窗-地联动改模：父子约束同步重塑
                </span>
              </div>
              <div className="flex items-center gap-3">
                <span className="px-3 py-1 rounded-xl bg-white/20 text-[17px] font-black">
                  当前：{CASCADE_MODELS[curCascadeIdx].tag}
                </span>
                <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                  03
                </span>
              </div>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-emerald-300 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[24px] font-black text-emerald-800 pt-0.5">① 墙地挂件联动</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-emerald-100/80 flex items-center justify-center px-2 text-[19px] font-black text-slate-900">
                  右墙携画平移 · 墙地同伸缩
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-sky-300 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[24px] font-black text-[#0284C7] pt-0.5">② 墙洞正中跟随</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-sky-100/80 flex items-center justify-center px-2 text-[19px] font-black text-slate-900">
                  锁死左右等距重开正圆洞
                </div>
              </div>

              <div className="rounded-xl bg-emerald-600 text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[24px] font-black pt-0.5">③ 窗框玻璃嵌合</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[19px] font-black text-white">
                  随新墙洞同步生成零破面
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </SlideShell>
  );
};
