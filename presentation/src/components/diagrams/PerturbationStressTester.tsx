import React from 'react';
import { motion } from 'framer-motion';
import { XCircle, AlertTriangle, CheckCircle2 } from 'lucide-react';

interface PerturbationStressTesterProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const PerturbationStressTester: React.FC<PerturbationStressTesterProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const idx = activeStep % 3;

  return (
    <div className="flex flex-col h-full gap-5 min-h-0">
      {/* Top Unified Benchmark Condition Bar Explaining All 7 Variations Clearly */}
      <div className="ref4-card px-6 py-3.5 flex items-center justify-between shrink-0">
        <div className="text-[20px] font-black text-slate-900">
          统一测试任务：<span className="text-[#7030A0]">“移开挡门座椅，确保 0°–90° 开门畅通且不越界”</span>
        </div>

        <div className="flex items-center gap-2">
          {[
            '变体 1：缩窄至 1.2m',
            '变体 2：整体旋转 33°',
            '变体 3：口语改写 ×3',
          ].map((label, i) => (
            <button
              key={label}
              onClick={() => onSelectStep(i)}
              className={`px-3 py-1.5 rounded-xl text-[16px] font-extrabold transition-all cursor-pointer ${
                idx === i
                  ? 'bg-[#513F9D] text-white shadow-sm'
                  : 'bg-purple-50 text-[#513F9D] border border-purple-200 hover:bg-purple-100'
              }`}
            >
              {label}
            </button>
          ))}
          <span className="px-3 py-1.5 rounded-xl bg-slate-100 text-slate-600 text-[15px] font-bold">
            + 粘连/悬空共 7 组变体
          </span>
        </div>
      </div>

      {/* 3 Apples-to-Apples Light Architectural Floorplans (Badges Placed Cleanly Above Room!) */}
      <div className="grid grid-cols-3 gap-6 flex-1 min-h-0">
        {/* =================================================================
            COLUMN 1: 纯多模态大模型（视觉估算坐标）
        ================================================================= */}
        <div className="ref4-card overflow-hidden flex flex-col border-rose-200">
          <div className="px-5 py-3.5 bg-rose-600 text-white flex items-center justify-between shrink-0">
            <span className="text-[22px] font-black">① 纯多模态大模型（视觉估算）</span>
            <XCircle className="w-6 h-6 text-rose-100 shrink-0" />
          </div>

          <div className="p-4 flex-1 bg-[#F8FAFC] flex flex-col justify-between min-h-0">
            <svg viewBox="0 0 360 300" className="w-full flex-1 min-h-0">
              <defs>
                <pattern id="cadGridP3" width="22" height="22" patternUnits="userSpaceOnUse">
                  <path d="M 22 0 L 0 0 0 22" fill="none" stroke="#E2E8F0" strokeWidth="1" />
                </pattern>
              </defs>
              <rect width="360" height="300" rx="12" fill="url(#cadGridP3)" stroke="#E2E8F0" />

              {/* Clean Top Status Badge Outside Room Geometry */}
              <rect x="40" y="14" width="280" height="32" rx="8" fill="#FFE4E6" stroke="#E11D48" strokeWidth="1.5" />
              <text x="180" y="36" textAnchor="middle" fill="#BE123C" fontSize="15" fontWeight="900">
                坐标估算失准穿墙 + 编造报告小数 ✗
              </text>

              <g transform={`translate(180, 174) rotate(${idx === 1 ? 33 : 0})`}>
                <line x1="-76" y1="-96" x2="76" y2="-96" stroke="#64748B" strokeWidth="2" />
                <line x1="-76" y1="-103" x2="-76" y2="-89" stroke="#64748B" strokeWidth="2" />
                <line x1="76" y1="-103" x2="76" y2="-89" stroke="#64748B" strokeWidth="2" />
                <rect x="-36" y="-108" width="72" height="22" rx="5" fill="#F8FAFC" />
                <text x="0" y="-92" textAnchor="middle" fill="#475569" fontSize="15" fontWeight="900">
                  1.20 m
                </text>

                <rect x="-76" y="-78" width="152" height="168" rx="6" fill="#FFFFFF" stroke="#475569" strokeWidth="7" />
                <path d="M -72 82 A 78 78 0 0 1 6 4 L -72 82 Z" fill="rgba(225,29,72,0.14)" stroke="#E11D48" strokeWidth="2" strokeDasharray="5 4" />

                {/* Hallucinated Chair Visibly Embedded Halfway Across Right Wall */}
                <motion.g
                  animate={{ x: [0, 8, -4, 0], y: [0, -5, 4, 0] }}
                  transition={{ duration: 2.8, repeat: Infinity }}
                >
                  <rect x="48" y="-18" width="52" height="46" rx="7" fill="#FECDD3" stroke="#E11D48" strokeWidth="3.5" strokeDasharray="5 3" />
                  <text x="74" y="10" textAnchor="middle" fill="#9F1239" fontSize="15" fontWeight="900">座椅?</text>
                </motion.g>
              </g>
            </svg>

            <div className="mt-3 py-3 px-5 rounded-2xl bg-rose-50 border border-rose-200 flex items-center justify-between shrink-0">
              <span className="text-[20px] font-extrabold text-rose-950">懂语义 · 缺几何算力</span>
              <span className="text-[25px] font-black text-rose-600">穿模 + 幻觉</span>
            </div>
          </div>
        </div>

        {/* =================================================================
            COLUMN 2: 传统规则脚本（硬编码位移）
        ================================================================= */}
        <div className="ref4-card overflow-hidden flex flex-col border-amber-200">
          <div className="px-5 py-3.5 bg-amber-600 text-white flex items-center justify-between shrink-0">
            <span className="text-[22px] font-black">② 传统规则脚本（硬编码位移）</span>
            <AlertTriangle className="w-6 h-6 text-amber-100 shrink-0" />
          </div>

          <div className="p-4 flex-1 bg-[#F8FAFC] flex flex-col justify-between min-h-0">
            <svg viewBox="0 0 360 300" className="w-full flex-1 min-h-0">
              <rect width="360" height="300" rx="12" fill="url(#cadGridP3)" stroke="#E2E8F0" />

              <rect x="40" y="14" width="280" height="32" rx="8" fill="#FEF3C7" stroke="#D97706" strokeWidth="1.5" />
              <text x="180" y="36" textAnchor="middle" fill="#92400E" fontSize="15" fontWeight="900">
                {idx === 0 && '死推向右 +1.0m ➔ 直接穿墙越界 ✗'}
                {idx === 1 && '绑定世界轴 ➔ 旋转后门距错算 4.72m ✗'}
                {idx === 2 && '正则模板匹配失败 ➔ 直接报错退出 ✗'}
              </text>

              <g transform={`translate(172, 174) rotate(${idx === 1 ? 33 : 0})`}>
                <line x1="-76" y1="-96" x2="76" y2="-96" stroke="#64748B" strokeWidth="2" />
                <line x1="-76" y1="-103" x2="-76" y2="-89" stroke="#64748B" strokeWidth="2" />
                <line x1="76" y1="-103" x2="76" y2="-89" stroke="#64748B" strokeWidth="2" />
                <rect x="-36" y="-108" width="72" height="22" rx="5" fill="#F8FAFC" />
                <text x="0" y="-92" textAnchor="middle" fill="#475569" fontSize="15" fontWeight="900">
                  1.20 m
                </text>

                <rect x="-76" y="-78" width="152" height="168" rx="6" fill="#FFFFFF" stroke="#475569" strokeWidth="7" />
                <path d="M -72 82 A 78 78 0 0 1 6 4 L -72 82 Z" fill="rgba(245,158,11,0.16)" stroke="#D97706" strokeWidth="2" strokeDasharray="5 4" />

                {/* Faint Ghost Chair Sticking Outside Right Wall Showing Hardcoded +1.0m Overshoot! */}
                <rect x="64" y="6" width="48" height="42" rx="7" fill="rgba(245,158,11,0.22)" stroke="#E11D48" strokeWidth="2.5" strokeDasharray="5 3" />
                <line x1="-10" y1="27" x2="88" y2="27" stroke="#D97706" strokeWidth="4.5" strokeDasharray="6 4" />

                <motion.g
                  animate={{ x: [0, 88, 88, 0] }}
                  transition={{ duration: 2.6, repeat: Infinity, ease: 'easeInOut' }}
                >
                  <rect x="-24" y="6" width="48" height="42" rx="7" fill="#FDE68A" stroke="#D97706" strokeWidth="3" />
                  <text x="0" y="32" textAnchor="middle" fill="#78350F" fontSize="15" fontWeight="900">座椅</text>
                </motion.g>
                <circle cx="76" cy="27" r="12" fill="#E11D48" />
                <text x="76" y="32" textAnchor="middle" fill="#FFF" fontSize="15" fontWeight="900">✗</text>
              </g>
            </svg>

            <div className="mt-3 py-3 px-5 rounded-2xl bg-amber-50 border border-amber-200 flex items-center justify-between shrink-0">
              <span className="text-[20px] font-extrabold text-amber-950">7 组严苛变体测试</span>
              <span className="text-[30px] font-black text-amber-700 leading-none">仅 1 / 7 通过</span>
            </div>
          </div>
        </div>

        {/* =================================================================
            COLUMN 3: 我方路线（AI 语义规划 × 统一几何引擎）
        ================================================================= */}
        <div className="ref4-card overflow-hidden flex flex-col ring-3 ring-[#7030A0]/55">
          <div className="px-5 py-3.5 ref4-card-header flex items-center justify-between shrink-0">
            <span className="text-[22px] font-black">③ 我方：AI × 统一几何引擎</span>
            <CheckCircle2 className="w-6 h-6 text-emerald-300 shrink-0" />
          </div>

          <div className="p-4 flex-1 bg-[#F8FAFC] flex flex-col justify-between min-h-0">
            <svg viewBox="0 0 360 300" className="w-full flex-1 min-h-0">
              <rect width="360" height="300" rx="12" fill="url(#cadGridP3)" stroke="#E2E8F0" />

              <rect x="26" y="14" width="308" height="32" rx="8" fill="#ECFDF5" stroke="#059669" strokeWidth="1.5" />
              <text x="180" y="36" textAnchor="middle" fill="#065F46" fontSize="14.5" fontWeight="900">
                求解四墙可行域 ➔ 自动移入上方安全区 ✓
              </text>

              <g transform={`translate(180, 174) rotate(${idx === 1 ? 33 : 0})`}>
                <line x1="-76" y1="-96" x2="76" y2="-96" stroke="#059669" strokeWidth="2" />
                <line x1="-76" y1="-103" x2="-76" y2="-89" stroke="#059669" strokeWidth="2" />
                <line x1="76" y1="-103" x2="76" y2="-89" stroke="#059669" strokeWidth="2" />
                <rect x="-36" y="-108" width="72" height="22" rx="5" fill="#F8FAFC" />
                <text x="0" y="-92" textAnchor="middle" fill="#047857" fontSize="15" fontWeight="900">
                  1.20 m
                </text>

                <rect x="-76" y="-78" width="152" height="168" rx="6" fill="#FFFFFF" stroke="#513F9D" strokeWidth="7" />

                {/* Upper Safe Indoor Clearance Zone */}
                <rect x="-62" y="-68" width="124" height="58" rx="8" fill="#ECFDF5" stroke="#10B981" strokeWidth="2" strokeDasharray="5 4" />
                {/* Clear Door Sweep Arc */}
                <path d="M -72 82 A 78 78 0 0 1 6 4 L -72 82 Z" fill="rgba(16,185,129,0.16)" stroke="#059669" strokeWidth="2" />

                {/* Faint Old Chair Outline + Upward Arrow + Solid Green Chair INSIDE Safe Zone! */}
                <rect x="-24" y="14" width="48" height="40" rx="7" fill="none" stroke="#94A3B8" strokeWidth="2" strokeDasharray="4 3" />
                <line x1="0" y1="12" x2="0" y2="-14" stroke="#059669" strokeWidth="4" />
                <polygon points="0,-20 -7,-8 7,-8" fill="#059669" />

                <rect x="-24" y="-60" width="48" height="42" rx="7" fill="#10B981" stroke="#065F46" strokeWidth="3" />
                <text x="0" y="-34" textAnchor="middle" fill="#FFFFFF" fontSize="15" fontWeight="900">座椅✓</text>
              </g>
            </svg>

            <div className="mt-3 py-3 px-5 rounded-2xl bg-emerald-50 border border-emerald-300 flex items-center justify-between shrink-0">
              <span className="text-[20px] font-extrabold text-emerald-950">7 组严苛变体测试</span>
              <span className="text-[30px] font-black text-emerald-600 leading-none">7 / 7 全过</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
