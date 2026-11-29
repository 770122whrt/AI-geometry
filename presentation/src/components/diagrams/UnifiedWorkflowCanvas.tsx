import React from 'react';
import { motion } from 'framer-motion';

interface UnifiedWorkflowCanvasProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

const PIPELINE_STEPS = [
  { num: '1', title: '分离粘连构件', color: '#7030A0' },
  { num: '2', title: '射线识别门窗', color: '#513F9D' },
  { num: '3', title: '扫掠检出碰撞', color: '#E11D48' },
  { num: '4', title: '沙盒规划避让', color: '#225CAF' },
  { num: '5', title: '真值校验导出', color: '#059669' },
];

export const UnifiedWorkflowCanvas: React.FC<UnifiedWorkflowCanvasProps> = ({
  onSelectStep,
}) => {
  return (
    <div className="flex flex-col h-full gap-5 min-h-0">
      {/* Top Concrete Input & Instruction Banner */}
      <div className="ref4-card px-6 py-3.5 flex items-center justify-between bg-gradient-to-r from-purple-50 via-white to-emerald-50 shrink-0">
        <div className="flex items-center gap-3 text-[21px] font-black text-slate-900">
          <span className="px-3 py-1 rounded-lg bg-slate-200 text-slate-800 text-[16px] font-extrabold">
            输入：无标签原始网格
          </span>
          <span>指令：</span>
          <span className="text-[#7030A0]">“把挡门的推车挪开，留足 1.2 米安全通道”</span>
        </div>
        <span className="px-4 py-1.5 rounded-xl bg-[#513F9D] text-white text-[17px] font-extrabold shrink-0">
          零人工干预 · 5 步自动闭环
        </span>
      </div>

      {/* 5 Uniformly Styled Connected Light-CAD Floorplan Cards (100% Consistent Room & Parts!) */}
      <div className="grid grid-cols-5 gap-4 flex-1 min-h-0">
        {PIPELINE_STEPS.map((p, i) => (
          <div
            key={p.num}
            onClick={() => onSelectStep(i)}
            className="ref4-card overflow-hidden flex flex-col cursor-pointer shadow-md hover:shadow-xl transition-shadow"
          >
            {/* Card Header */}
            <div
              className="px-4 py-3 text-white flex items-center gap-2.5 shrink-0"
              style={{ backgroundColor: p.color }}
            >
              <span className="w-7 h-7 rounded-full bg-white/25 flex items-center justify-center text-[18px] font-black shrink-0">
                {p.num}
              </span>
              <span className="text-[20px] font-black whitespace-nowrap">{p.title}</span>
            </div>

            {/* Consistent Same-Room Architectural CAD Floorplan Across All 5 Steps */}
            <div className="flex-1 bg-[#F8FAFC] p-3 flex items-center justify-center min-h-0">
              <svg viewBox="0 0 220 340" className="w-full h-full">
                <defs>
                  <pattern id={`cadGridP5-${i}`} width="20" height="20" patternUnits="userSpaceOnUse">
                    <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#E2E8F0" strokeWidth="1" />
                  </pattern>
                </defs>
                <rect width="220" height="340" rx="10" fill={`url(#cadGridP5-${i})`} stroke="#E2E8F0" />

                {/* Base Identical Room Shell (x=24..196, y=52..262) */}
                <rect
                  x="24"
                  y="52"
                  width="172"
                  height="210"
                  rx="6"
                  fill="#FFFFFF"
                  stroke={i === 0 ? '#94A3B8' : '#475569'}
                  strokeWidth="6"
                />

                {/* Persistent Right-Wall Control Box (Present in ALL 5 Steps for 100% Continuity!) */}
                {i > 0 && (
                  <rect x="178" y="64" width="14" height="28" rx="2" fill="#FED7AA" stroke="#EA580C" strokeWidth="2" />
                )}

                {/* STEP 1: Fused Grey Mesh Splitting Into Distinct Sub-Parts */}
                {i === 0 && (
                  <g>
                    <rect x="76" y="48" width="58" height="10" rx="2" fill="#38BDF8" />
                    <motion.rect
                      x="176"
                      y="64"
                      width="16"
                      height="28"
                      rx="2"
                      fill="#FB923C"
                      animate={{ x: [-8, 0, -8] }}
                      transition={{ duration: 2.2, repeat: Infinity }}
                    />
                    <path d="M 134 54 L 174 74" stroke="#7030A0" strokeWidth="2.5" strokeDasharray="4 3" />
                    <rect x="130" y="108" width="52" height="76" rx="5" fill="#CBD5E1" stroke="#64748B" strokeWidth="2" />
                    <rect x="44" y="162" width="48" height="42" rx="6" fill="#CBD5E1" stroke="#64748B" strokeWidth="2" />
                    <line x1="24" y1="218" x2="72" y2="188" stroke="#94A3B8" strokeWidth="5" />
                    <line x1="118" y1="262" x2="152" y2="218" stroke="#94A3B8" strokeWidth="5" />
                    <text x="110" y="308" textAnchor="middle" fill="#513F9D" fontSize="17" fontWeight="900">
                      粘连网格拆为 18 构件
                    </text>
                  </g>
                )}

                {/* STEP 2: Ray Piercing Window + Hinge Detection on Both Doors */}
                {i === 1 && (
                  <g>
                    <rect x="76" y="48" width="58" height="10" rx="2" fill="#0284C7" />
                    <motion.line
                      x1="105"
                      y1="14"
                      x2="105"
                      y2="92"
                      stroke="#0284C7"
                      strokeWidth="4.5"
                      strokeDasharray="8 5"
                      animate={{ strokeDashoffset: [26, 0] }}
                      transition={{ duration: 0.9, repeat: Infinity, ease: 'linear' }}
                    />
                    <text x="105" y="110" textAnchor="middle" fill="#0369A1" fontSize="15" fontWeight="900">贯通窗</text>

                    <circle cx="24" cy="218" r="6" fill="#7030A0" />
                    <line x1="24" y1="218" x2="74" y2="186" stroke="#7030A0" strokeWidth="5.5" />
                    <circle cx="118" cy="262" r="6" fill="#7030A0" />
                    <line x1="118" y1="262" x2="154" y2="218" stroke="#7030A0" strokeWidth="5.5" />

                    <rect x="130" y="108" width="52" height="76" rx="5" fill="#BAE6FD" stroke="#0284C7" strokeWidth="2.5" />
                    <text x="156" y="143" textAnchor="middle" fill="#0C4A6E" fontSize="14" fontWeight="900">实验</text>
                    <text x="156" y="161" textAnchor="middle" fill="#0C4A6E" fontSize="14" fontWeight="900">台</text>

                    <rect x="44" y="162" width="48" height="42" rx="6" fill="#FDE68A" stroke="#D97706" strokeWidth="2.5" />
                    <text x="68" y="188" textAnchor="middle" fill="#78350F" fontSize="15" fontWeight="900">推车</text>

                    <text x="110" y="308" textAnchor="middle" fill="#513F9D" fontSize="17" fontWeight="900">
                      识别双门、窗与家具
                    </text>
                  </g>
                )}

                {/* STEP 3: Badge Placed Cleanly Above Room + 28.5 deg Sweep Crash */}
                {i === 2 && (
                  <g>
                    <rect x="18" y="12" width="184" height="28" rx="7" fill="#FFE4E6" stroke="#E11D48" strokeWidth="1.5" />
                    <text x="110" y="31" textAnchor="middle" fill="#BE123C" fontSize="14" fontWeight="900">
                      28.5° 撞车 · 门距 0.48m
                    </text>

                    <rect x="76" y="48" width="58" height="10" rx="2" fill="#0284C7" />
                    <path d="M 26 218 A 74 74 0 0 1 100 144 L 26 218 Z" fill="rgba(225,29,72,0.22)" stroke="#E11D48" strokeWidth="2.5" />
                    <rect x="44" y="162" width="48" height="42" rx="6" fill="#FECDD3" stroke="#E11D48" strokeWidth="3.5" />
                    <text x="68" y="188" textAnchor="middle" fill="#9F1239" fontSize="14" fontWeight="900">推车✗</text>

                    <motion.line
                      x1="26"
                      y1="218"
                      x2="100"
                      y2="218"
                      stroke="#E11D48"
                      strokeWidth="6"
                      style={{ originX: '26px', originY: '218px' }}
                      animate={{ rotate: [0, -75, 0] }}
                      transition={{ duration: 2.0, repeat: Infinity }}
                    />
                    <line x1="118" y1="262" x2="154" y2="218" stroke="#7030A0" strokeWidth="5" />
                    <rect x="130" y="108" width="52" height="76" rx="5" fill="#BAE6FD" stroke="#0284C7" strokeWidth="2" />

                    <text x="110" y="308" textAnchor="middle" fill="#BE123C" fontSize="17" fontWeight="900">
                      精确定位开门碰撞角
                    </text>
                  </g>
                )}

                {/* STEP 4: Safe Relocation With Clear Stacked Bench Label */}
                {i === 3 && (
                  <g>
                    <rect x="76" y="48" width="58" height="10" rx="2" fill="#0284C7" />
                    <path d="M 26 218 A 70 70 0 0 1 96 148 L 26 218 Z" fill="rgba(16,185,129,0.28)" stroke="#059669" strokeWidth="2" />
                    <path d="M 118 260 A 64 64 0 0 0 182 196 L 118 260 Z" fill="rgba(16,185,129,0.28)" stroke="#059669" strokeWidth="2" />

                    <rect x="130" y="108" width="52" height="76" rx="5" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2.5" />
                    <text x="156" y="143" textAnchor="middle" fill="#0369A1" fontSize="14" fontWeight="900">台体</text>
                    <text x="156" y="161" textAnchor="middle" fill="#0369A1" fontSize="14" fontWeight="900">锁定</text>

                    <rect x="44" y="162" width="48" height="42" rx="6" fill="none" stroke="#94A3B8" strokeWidth="2" strokeDasharray="4 3" />
                    <line x1="68" y1="158" x2="68" y2="118" stroke="#059669" strokeWidth="4" strokeDasharray="5 3" />

                    <motion.g
                      animate={{ y: [90, 0, 0, 90] }}
                      transition={{ duration: 2.8, repeat: Infinity, ease: 'easeInOut' }}
                    >
                      <rect x="44" y="70" width="48" height="42" rx="6" fill="#10B981" stroke="#065F46" strokeWidth="3" />
                      <text x="68" y="96" textAnchor="middle" fill="#FFFFFF" fontSize="14" fontWeight="900">推车✓</text>
                    </motion.g>

                    <text x="110" y="308" textAnchor="middle" fill="#1D4ED8" fontSize="17" fontWeight="900">
                      退避安全区 · 双门畅通
                    </text>
                  </g>
                )}

                {/* STEP 5: Verified Room With Proper Caliper End-Ticks */}
                {i === 4 && (
                  <g>
                    <rect x="76" y="48" width="58" height="10" rx="2" fill="#059669" />
                    <path d="M 26 218 A 70 70 0 0 1 96 148 L 26 218 Z" fill="rgba(16,185,129,0.22)" stroke="#059669" strokeWidth="2" />
                    <path d="M 118 260 A 64 64 0 0 0 182 196 L 118 260 Z" fill="rgba(16,185,129,0.22)" stroke="#059669" strokeWidth="2" />
                    <rect x="130" y="108" width="52" height="76" rx="5" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2" />
                    <rect x="44" y="70" width="48" height="42" rx="6" fill="#10B981" stroke="#065F46" strokeWidth="3" />

                    {/* Caliper Line With Top & Bottom End-Ticks */}
                    <line x1="68" y1="116" x2="68" y2="188" stroke="#059669" strokeWidth="3.5" />
                    <line x1="58" y1="116" x2="78" y2="116" stroke="#059669" strokeWidth="3" />
                    <line x1="58" y1="188" x2="78" y2="188" stroke="#059669" strokeWidth="3" />
                    <rect x="34" y="136" width="112" height="28" rx="7" fill="#ECFDF5" stroke="#059669" strokeWidth="2" />
                    <text x="90" y="155" textAnchor="middle" fill="#065F46" fontSize="14" fontWeight="900">
                      净距 1.27m ✓
                    </text>

                    <text x="110" y="308" textAnchor="middle" fill="#047857" fontSize="17" fontWeight="900">
                      261 项真值校验导出
                    </text>
                  </g>
                )}
              </svg>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
