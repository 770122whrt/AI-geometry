import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Sliders, XCircle, CheckCircle2 } from 'lucide-react';

interface SpringStressSimulatorProps {
  activeStep: number;
}

export const SpringStressSimulator: React.FC<SpringStressSimulatorProps> = ({ activeStep }) => {
  const [stretchPct, setStretchPct] = useState<number>(55);

  useEffect(() => {
    if (activeStep === 0) setStretchPct(12);
    else if (activeStep === 1) setStretchPct(55);
    else if (activeStep === 2) setStretchPct(70);
  }, [activeStep]);

  const baseW = 250;
  const curW = baseW + stretchPct * 2.4;
  const leftX = 70;
  const rightX = leftX + curW;
  const centerX = leftX + curW * 0.5;
  const marginOffset = 38;

  const naiveHoleRx = 15 + stretchPct * 0.24;
  const naiveRightHoleX = leftX + baseW - marginOffset + stretchPct * 2.75;
  const wallTorn = naiveRightHoleX + 16 >= rightX - 4;

  return (
    <div className="flex flex-col h-full gap-5 min-h-0">
      {/* Top Interactive Stretch Control Bar */}
      <div className="ref4-card px-8 py-4 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <Sliders className="w-7 h-7 text-[#7030A0]" />
          <span className="text-[23px] font-black text-slate-900">
            交互实验：拖动滑块拉长带孔工程底板，对比特征保形能力
          </span>
        </div>

        <div className="flex items-center gap-5">
          <input
            type="range"
            min={0}
            max={70}
            value={stretchPct}
            onChange={(e) => setStretchPct(Number(e.target.value))}
            className="w-64 h-3 accent-[#7030A0] cursor-pointer"
          />
          <span className="px-4 py-1.5 rounded-xl bg-[#513F9D] text-white text-[23px] font-black min-w-[135px] text-center">
            拉长 +{Math.round(stretchPct)} mm
          </span>
        </div>
      </div>

      {/* Light-CAD Side-by-Side Mechanical Plate Comparison */}
      <div className="grid grid-cols-2 gap-6 flex-1 min-h-0">
        {/* Left: Naive World-Coordinate Scaling */}
        <div className="ref4-card overflow-hidden flex flex-col border-rose-200">
          <div className="px-6 py-4 bg-rose-600 text-white flex items-center justify-between">
            <span className="text-[23px] font-black">常规三维生成：全局坐标直接拉伸</span>
            <span className="text-[18px] font-extrabold bg-white/20 px-3 py-0.5 rounded-xl flex items-center gap-1.5">
              <XCircle className="w-5 h-5" />
              圆孔畸变 · 边缘撕裂
            </span>
          </div>

          <div className="p-6 flex-1 bg-[#F8FAFC] flex flex-col justify-between items-center min-h-0">
            <svg viewBox="0 0 560 260" className="w-full flex-1 min-h-0">
              <defs>
                <pattern id="cadGridP10" width="22" height="22" patternUnits="userSpaceOnUse">
                  <path d="M 22 0 L 0 0 0 22" fill="none" stroke="#E2E8F0" strokeWidth="1" />
                </pattern>
              </defs>
              <rect width="560" height="260" rx="12" fill="url(#cadGridP10)" stroke="#E2E8F0" />

              <rect x={leftX} y="42" width={curW} height="176" rx="14" fill="#FFE4E6" stroke="#E11D48" strokeWidth="4" />
              <ellipse cx={leftX + baseW * 0.5 + stretchPct * 0.5} cy="130" rx={26 + stretchPct * 0.35} ry="22" fill="#FFFFFF" stroke="#E11D48" strokeWidth="4" strokeDasharray="6 4" />
              <ellipse cx={leftX + marginOffset} cy="78" rx={naiveHoleRx} ry="13" fill="#FFFFFF" stroke="#E11D48" strokeWidth="3.5" />
              <ellipse cx={leftX + marginOffset} cy="182" rx={naiveHoleRx} ry="13" fill="#FFFFFF" stroke="#E11D48" strokeWidth="3.5" />
              <ellipse cx={Math.min(naiveRightHoleX, rightX + 10)} cy="78" rx={naiveHoleRx} ry="13" fill="#FFFFFF" stroke="#BE123C" strokeWidth="4" />
              <ellipse cx={Math.min(naiveRightHoleX, rightX + 10)} cy="182" rx={naiveHoleRx} ry="13" fill="#FFFFFF" stroke="#BE123C" strokeWidth="4" />

              {wallTorn && (
                <motion.circle
                  cx={rightX}
                  cy={78}
                  r="26"
                  fill="rgba(225,29,72,0.35)"
                  animate={{ scale: [0.85, 1.4, 0.85] }}
                  transition={{ duration: 0.9, repeat: Infinity }}
                />
              )}
            </svg>

            <div className="w-full py-3 px-5 rounded-2xl bg-rose-50 border border-rose-200 text-center text-[20px] font-extrabold text-rose-900">
              圆孔拉成椭圆无法装配螺栓，右侧安装孔冲破零件边界
            </div>
          </div>
        </div>

        {/* Right: Engine-Guided Elastic Constraint Post-Training */}
        <div className="ref4-card overflow-hidden flex flex-col ring-3 ring-[#7030A0]/45">
          <div className="px-6 py-4 ref4-card-header flex items-center justify-between">
            <span className="text-[23px] font-black">下一代空间大模型：几何弹性奖励训练</span>
            <span className="text-[18px] font-extrabold bg-emerald-400/25 text-emerald-100 px-3 py-0.5 rounded-xl flex items-center gap-1.5">
              <CheckCircle2 className="w-5 h-5" />
              保圆居中 · 边距恒定
            </span>
          </div>

          <div className="p-6 flex-1 bg-[#F8FAFC] flex flex-col justify-between items-center min-h-0">
            <svg viewBox="0 0 560 260" className="w-full flex-1 min-h-0">
              <rect width="560" height="260" rx="12" fill="url(#cadGridP10)" stroke="#E2E8F0" />

              <rect x={leftX} y="42" width={curW} height="176" rx="14" fill="#F3E8FF" stroke="#7030A0" strokeWidth="4" />

              {[78, 182].map((hy) => (
                <g key={hy}>
                  <line x1={leftX} y1={hy} x2={leftX + marginOffset} y2={hy} stroke="#D97706" strokeWidth="4" strokeDasharray="5 4" />
                  <line x1={rightX - marginOffset} y1={hy} x2={rightX} y2={hy} stroke="#D97706" strokeWidth="4" strokeDasharray="5 4" />
                  <line x1={leftX + marginOffset} y1={hy} x2={centerX} y2="130" stroke="#059669" strokeWidth="2.5" strokeDasharray="6 5" />
                  <line x1={rightX - marginOffset} y1={hy} x2={centerX} y2="130" stroke="#059669" strokeWidth="2.5" strokeDasharray="6 5" />
                </g>
              ))}

              <line x1={centerX} y1="24" x2={centerX} y2="236" stroke="#0284C7" strokeWidth="3" strokeDasharray="6 4" />
              <circle cx={centerX} cy="130" r="26" fill="#FFFFFF" stroke="#059669" strokeWidth="5" />

              {[
                [leftX + marginOffset, 78],
                [leftX + marginOffset, 182],
                [rightX - marginOffset, 78],
                [rightX - marginOffset, 182],
              ].map(([hx, hy], idx) => (
                <circle key={idx} cx={hx} cy={hy} r="14" fill="#FFFFFF" stroke="#059669" strokeWidth="4.5" />
              ))}
            </svg>

            <div className="w-full py-3 px-5 rounded-2xl bg-emerald-50 border border-emerald-300 text-center text-[20px] font-extrabold text-emerald-950">
              以几何引擎算出的形变偏差作为精确奖励信号，训练模型自主保圆保边距
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
