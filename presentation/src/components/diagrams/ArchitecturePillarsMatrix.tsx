import React from 'react';
import { motion } from 'framer-motion';
import { Brain, Cpu, CheckCircle2, ArrowRight } from 'lucide-react';

interface ArchitecturePillarsMatrixProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const ArchitecturePillarsMatrix: React.FC<ArchitecturePillarsMatrixProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const focus = activeStep % 4;

  return (
    <div className="flex flex-col h-full gap-4 min-h-0">
      {/* Clean Left -> Center -> Right Architectural Pipeline Bar */}
      <div className="ref4-card px-6 py-3 flex items-center justify-between bg-gradient-to-r from-purple-50 via-white to-emerald-50 shrink-0">
        <div className="px-4 py-1.5 rounded-xl bg-slate-800 text-white text-[18px] font-extrabold flex items-center gap-2">
          <Brain className="w-5 h-5 text-amber-300" />
          自然语言指令 + LLM 语义规划
        </div>
        <ArrowRight className="w-6 h-6 text-[#7030A0]" />
        <div className="px-5 py-1.5 rounded-xl bg-[#7030A0] text-white text-[19px] font-black flex items-center gap-2 shadow-sm">
          <Cpu className="w-5 h-5 text-emerald-300" />
          核心底座：AI-Geometry (aigeo) 统一几何引擎
        </div>
        <ArrowRight className="w-6 h-6 text-emerald-600" />
        <div className="px-4 py-1.5 rounded-xl bg-emerald-600 text-white text-[18px] font-extrabold flex items-center gap-2">
          <CheckCircle2 className="w-5 h-5" />
          水密校验三维模型 (GLB / USD / IFC)
        </div>
      </div>

      {/* 2x2 Light Studio CAD Engineering Cards (Real Geometric Drawings, Zero Text-Flowcharts!) */}
      <div className="grid grid-cols-2 grid-rows-2 gap-5 flex-1 min-h-0">
        {/* =================================================================
            机制 ①：局部贴合坐标系（任意旋转不失真）
        ================================================================= */}
        <div
          onClick={() => onSelectStep(0)}
          className={`ref4-card overflow-hidden flex flex-col cursor-pointer transition-shadow ${
            focus === 0 ? 'ring-3 ring-[#7030A0] shadow-xl' : 'shadow-md hover:shadow-lg'
          }`}
        >
          <div className="ref4-card-header px-5 py-2.5 flex items-center justify-between shrink-0">
            <span className="text-[21px] font-black">机制 ①：局部贴合坐标系</span>
            <span className="text-[16px] font-extrabold bg-white/20 px-3 py-0.5 rounded-xl">
              任意旋转与跨格式不失真
            </span>
          </div>

          <div className="flex-1 bg-[#F8FAFC] p-3 flex items-center justify-center min-h-0">
            <svg viewBox="0 0 640 205" className="w-full h-full">
              <defs>
                <pattern id="cadGridP4" width="22" height="22" patternUnits="userSpaceOnUse">
                  <path d="M 22 0 L 0 0 0 22" fill="none" stroke="#E2E8F0" strokeWidth="1" />
                </pattern>
              </defs>
              <rect width="640" height="205" rx="10" fill="url(#cadGridP4)" />

              {/* Left: Bloated Global X/Y Box Around Tilted 33 deg Room */}
              <g transform="translate(158, 88)">
                <rect x="-96" y="-62" width="192" height="118" fill="rgba(225,29,72,0.06)" stroke="#E11D48" strokeWidth="2.5" strokeDasharray="6 4" />
                {/* Red Misaligned Global Span Arrow */}
                <line x1="-96" y1="66" x2="96" y2="66" stroke="#E11D48" strokeWidth="3" />
                <text x="0" y="-44" textAnchor="middle" fill="#BE123C" fontSize="13" fontWeight="900">
                  全局框宽 4.72m
                </text>
                <g transform="rotate(33)">
                  <rect x="-66" y="-34" width="132" height="68" rx="5" fill="#FFFFFF" stroke="#64748B" strokeWidth="3.5" />
                  <circle cx="-38" cy="12" r="7" fill="#D97706" />
                  <rect x="-12" y="2" width="22" height="18" rx="4" fill="#0284C7" />
                </g>
                <text x="0" y="92" textAnchor="middle" fill="#BE123C" fontSize="16" fontWeight="900">
                  ✗ 全局框虚胖：0.47m 误算成 4.72m
                </text>
              </g>

              <line x1="318" y1="18" x2="318" y2="188" stroke="#CBD5E1" strokeWidth="2" strokeDasharray="6 6" />

              {/* Right: Wall-Attached Intrinsic (u, v) Axis Spinning Together */}
              <g transform="translate(480, 88)">
                <motion.g
                  animate={{ rotate: [0, 33, -20, 0] }}
                  transition={{ duration: 4.5, repeat: Infinity, ease: 'easeInOut' }}
                >
                  <rect x="-76" y="-42" width="152" height="84" rx="5" fill="#FFFFFF" stroke="#513F9D" strokeWidth="3.5" />
                  <line x1="-76" y1="42" x2="76" y2="42" stroke="#059669" strokeWidth="6" />
                  <line x1="-76" y1="42" x2="-76" y2="-36" stroke="#0284C7" strokeWidth="6" />
                  {[-50, -25, 0, 25, 50].map((tx) => (
                    <line key={tx} x1={tx} y1="33" x2={tx} y2="42" stroke="#059669" strokeWidth="2.5" />
                  ))}
                  <circle cx="-42" cy="14" r="7" fill="#D97706" />
                  <rect x="-6" y="4" width="24" height="20" rx="4" fill="#0284C7" />
                  {/* Green Local Door-to-Chair Caliper Line */}
                  <line x1="-35" y1="14" x2="-6" y2="14" stroke="#059669" strokeWidth="3" />
                  <text x="-18" y="-4" textAnchor="middle" fill="#047857" fontSize="13" fontWeight="900">
                    0.47m
                  </text>
                </motion.g>
                <text x="0" y="92" textAnchor="middle" fill="#047857" fontSize="16" fontWeight="900">
                  ✓ 贴墙局部轴：稳锁真实净距 0.470 m
                </text>
              </g>
            </svg>
          </div>
        </div>

        {/* =================================================================
            机制 ②：21 个原子几何算子（跨行业零改代码）
        ================================================================= */}
        <div
          onClick={() => onSelectStep(1)}
          className={`ref4-card overflow-hidden flex flex-col cursor-pointer transition-shadow ${
            focus === 1 ? 'ring-3 ring-[#225CAF] shadow-xl' : 'shadow-md hover:shadow-lg'
          }`}
        >
          <div className="px-5 py-2.5 bg-gradient-to-r from-[#225CAF] to-[#161F62] text-white flex items-center justify-between shrink-0">
            <span className="text-[21px] font-black">机制 ②：21 个通用几何算子</span>
            <span className="text-[16px] font-extrabold bg-white/20 px-3 py-0.5 rounded-xl">
              无题目专属分支 · 跨场景复用
            </span>
          </div>

          <div className="flex-1 bg-[#F8FAFC] p-3 flex items-center justify-center min-h-0">
            <svg viewBox="0 0 640 205" className="w-full h-full">
              <rect width="640" height="205" rx="10" fill="url(#cadGridP4)" />

              {/* Left: 4 Visual Geometric Operator Tiles (With Real Mini Geometry Icons!) */}
              <g transform="translate(20, 18)">
                {/* Tile 1: Ray Pierce */}
                <rect x="0" y="0" width="112" height="78" rx="10" fill="#FFFFFF" stroke="#0284C7" strokeWidth="2.5" />
                <line x1="56" y1="10" x2="56" y2="24" stroke="#475569" strokeWidth="5" />
                <line x1="56" y1="40" x2="56" y2="54" stroke="#475569" strokeWidth="5" />
                <line x1="18" y1="32" x2="94" y2="32" stroke="#0284C7" strokeWidth="4" strokeDasharray="6 4" />
                <text x="56" y="71" textAnchor="middle" fill="#0369A1" fontSize="14" fontWeight="900">穿洞射线</text>

                {/* Tile 2: 2D Slice */}
                <rect x="122" y="0" width="112" height="78" rx="10" fill="#FFFFFF" stroke="#7C3AED" strokeWidth="2.5" />
                <circle cx="178" cy="31" r="18" fill="#EDE9FE" stroke="#7C3AED" strokeWidth="2.5" />
                <line x1="146" y1="31" x2="210" y2="31" stroke="#D97706" strokeWidth="3.5" strokeDasharray="5 3" />
                <text x="178" y="71" textAnchor="middle" fill="#5B21B6" fontSize="14" fontWeight="900">截面切片</text>

                {/* Tile 3: Pin-Socket Mating */}
                <rect x="0" y="90" width="112" height="78" rx="10" fill="#FFFFFF" stroke="#D97706" strokeWidth="2.5" />
                <path d="M 30 132 L 44 132 L 44 144 L 68 144 L 68 132 L 82 132" fill="none" stroke="#475569" strokeWidth="3.5" />
                <rect x="48" y="108" width="16" height="22" fill="#10B981" />
                <text x="56" y="162" textAnchor="middle" fill="#B45309" fontSize="14" fontWeight="900">凹凸配准</text>

                {/* Tile 4: Boolean Cut & Seal */}
                <rect x="122" y="90" width="112" height="78" rx="10" fill="#FFFFFF" stroke="#059669" strokeWidth="2.5" />
                <rect x="150" y="106" width="34" height="34" rx="4" fill="#D1FAE5" stroke="#059669" strokeWidth="2.5" />
                <circle cx="188" cy="123" r="16" fill="#FFFFFF" stroke="#0284C7" strokeWidth="2.5" />
                <text x="178" y="162" textAnchor="middle" fill="#047857" fontSize="14" fontWeight="900">水密布尔</text>
              </g>

              {/* Converging & Fanning CAD Connectors */}
              <path d="M 262 102 L 326 42" stroke="#0284C7" strokeWidth="3.5" />
              <path d="M 262 102 L 326 102" stroke="#7C3AED" strokeWidth="3.5" />
              <path d="M 262 102 L 326 162" stroke="#059669" strokeWidth="3.5" />

              {/* Right: 3 Concrete Visual Domain Miniatures */}
              {/* Domain 1: Building Room */}
              <g transform="translate(332, 16)">
                <rect x="0" y="0" width="286" height="50" rx="10" fill="#FFFFFF" stroke="#0284C7" strokeWidth="2.5" />
                <rect x="16" y="10" width="46" height="30" rx="3" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2.5" />
                <circle cx="39" cy="25" r="9" fill="#FFFFFF" stroke="#0284C7" strokeWidth="2.5" />
                <text x="78" y="32" fill="#0F172A" fontSize="18" fontWeight="900">建筑门窗识别与改圆窗</text>
              </g>

              {/* Domain 2: Rocket Docking */}
              <g transform="translate(332, 78)">
                <rect x="0" y="0" width="286" height="50" rx="10" fill="#FFFFFF" stroke="#7C3AED" strokeWidth="2.5" />
                <polygon points="39,8 54,28 24,28" fill="#DDD6FE" stroke="#7C3AED" strokeWidth="2" />
                <rect x="22" y="33" width="34" height="9" rx="2" fill="#64748B" />
                <text x="78" y="32" fill="#0F172A" fontSize="18" fontWeight="900">航天异形三销零穿插对接</text>
              </g>

              {/* Domain 3: 8-Socket Industrial Jig */}
              <g transform="translate(332, 140)">
                <rect x="0" y="0" width="286" height="50" rx="10" fill="#FFFFFF" stroke="#059669" strokeWidth="2.5" />
                <rect x="16" y="11" width="46" height="28" rx="4" fill="#ECFDF5" stroke="#059669" strokeWidth="2.5" />
                <circle cx="29" cy="25" r="4" fill="#059669" />
                <circle cx="49" cy="25" r="4" fill="#059669" />
                <text x="78" y="32" fill="#0F172A" fontSize="18" fontWeight="900">工业 8 孔工装质检与盲装</text>
              </g>
            </svg>
          </div>
        </div>

        {/* =================================================================
            机制 ③：沙盒预演与事务回滚（原模型零破坏）
        ================================================================= */}
        <div
          onClick={() => onSelectStep(2)}
          className={`ref4-card overflow-hidden flex flex-col cursor-pointer transition-shadow ${
            focus === 2 ? 'ring-3 ring-amber-500 shadow-xl' : 'shadow-md hover:shadow-lg'
          }`}
        >
          <div className="px-5 py-2.5 bg-gradient-to-r from-amber-600 to-[#7030A0] text-white flex items-center justify-between shrink-0">
            <span className="text-[21px] font-black">机制 ③：沙盒预演与事务回滚</span>
            <span className="text-[16px] font-extrabold bg-white/20 px-3 py-0.5 rounded-xl">
              并行试错 · 原模型零破坏
            </span>
          </div>

          <div className="flex-1 bg-[#F8FAFC] p-3 flex items-center justify-center min-h-0">
            <svg viewBox="0 0 640 205" className="w-full h-full">
              <rect width="640" height="205" rx="10" fill="url(#cadGridP4)" />

              {/* Left Locked Original CAD Floorplan */}
              <g transform="translate(24, 42)">
                <rect x="0" y="0" width="150" height="120" rx="14" fill="#FFFFFF" stroke="#513F9D" strokeWidth="3" />
                <rect x="42" y="16" width="66" height="52" rx="4" fill="#F1F5F9" stroke="#475569" strokeWidth="3" />
                <rect x="62" y="32" width="22" height="20" rx="3" fill="#94A3B8" />
                <text x="75" y="98" textAnchor="middle" fill="#513F9D" fontSize="17" fontWeight="900">
                  原模型只读锁定
                </text>
              </g>

              <path d="M 176 102 C 216 102, 216 50, 254 50" fill="none" stroke="#E11D48" strokeWidth="3.5" strokeDasharray="6 4" />
              <path d="M 176 102 C 216 102, 216 154, 254 154" fill="none" stroke="#059669" strokeWidth="4.5" />

              {/* Top Branch A: Mini CAD Floorplan With Red Wall Collision -> Rolled Back */}
              <g transform="translate(250, 16)">
                <rect x="0" y="0" width="372" height="68" rx="12" fill="#FFF1F2" stroke="#E11D48" strokeWidth="2.5" />
                <rect x="16" y="12" width="50" height="44" rx="4" fill="#FFFFFF" stroke="#64748B" strokeWidth="3" />
                <rect x="52" y="22" width="20" height="22" rx="4" fill="#E11D48" />
                <text x="84" y="41" fill="#9F1239" fontSize="17" fontWeight="900">
                  分支 A：撞墙越界 ➔ 自动回滚 ✗
                </text>
              </g>

              {/* Bottom Branch B: Mini CAD Floorplan With Green Clear Door Arc -> Committed */}
              <g transform="translate(250, 118)">
                <rect x="0" y="0" width="372" height="70" rx="12" fill="#ECFDF5" stroke="#059669" strokeWidth="3" />
                <rect x="16" y="13" width="50" height="44" rx="4" fill="#FFFFFF" stroke="#059669" strokeWidth="3" />
                <path d="M 18 55 A 24 24 0 0 1 42 31 L 18 55 Z" fill="rgba(16,185,129,0.28)" />
                <rect x="34" y="18" width="20" height="18" rx="3" fill="#10B981" />
                <text x="84" y="42" fill="#065F46" fontSize="17" fontWeight="900">
                  分支 B：全检通过 ➔ 正式提交 ✓
                </text>
              </g>
            </svg>
          </div>
        </div>

        {/* =================================================================
            机制 ④：几何数值溯源锁（2,152 项小数绑定工具记录）
        ================================================================= */}
        <div
          onClick={() => onSelectStep(3)}
          className={`ref4-card overflow-hidden flex flex-col cursor-pointer transition-shadow ${
            focus === 3 ? 'ring-3 ring-emerald-600 shadow-xl' : 'shadow-md hover:shadow-lg'
          }`}
        >
          <div className="px-5 py-2.5 bg-gradient-to-r from-emerald-600 to-[#225CAF] text-white flex items-center justify-between shrink-0">
            <span className="text-[21px] font-black">机制 ④：几何数值溯源锁</span>
            <span className="text-[16px] font-extrabold bg-white/20 px-3 py-0.5 rounded-xl">
              16 组实盘共 2,152 项小数溯源
            </span>
          </div>

          <div className="flex-1 bg-[#F8FAFC] p-3 flex items-center justify-center min-h-0">
            <svg viewBox="0 0 640 205" className="w-full h-full">
              <rect width="640" height="205" rx="10" fill="url(#cadGridP4)" />

              {/* Left: Real CAD Caliper Measurement Producing Ground-Truth 1.270m */}
              <g transform="translate(22, 22)">
                <rect x="0" y="0" width="222" height="160" rx="14" fill="#FFFFFF" stroke="#059669" strokeWidth="3" />
                <text x="111" y="32" textAnchor="middle" fill="#065F46" fontSize="18" fontWeight="900">
                  内核实测几何真值
                </text>
                {/* Mini Door-to-Cart CAD Caliper Drawing */}
                <rect x="30" y="54" width="20" height="44" rx="3" fill="#7C3AED" />
                <rect x="170" y="54" width="24" height="44" rx="4" fill="#10B981" />
                <line x1="52" y1="76" x2="168" y2="76" stroke="#059669" strokeWidth="3.5" />
                <line x1="52" y1="64" x2="52" y2="88" stroke="#059669" strokeWidth="3" />
                <line x1="168" y1="64" x2="168" y2="88" stroke="#059669" strokeWidth="3" />
                <rect x="44" y="110" width="134" height="34" rx="8" fill="#ECFDF5" stroke="#10B981" strokeWidth="2" />
                <text x="111" y="133" textAnchor="middle" fill="#047857" fontSize="18" fontWeight="900">
                  d = 1.270 m
                </text>
              </g>

              <line x1="246" y1="92" x2="312" y2="58" stroke="#059669" strokeWidth="4.5" />
              <line x1="246" y1="118" x2="312" y2="148" stroke="#E11D48" strokeWidth="3.5" strokeDasharray="6 4" />

              {/* Right Top: Matching Number Passes Verification */}
              <g transform="translate(316, 24)">
                <rect x="0" y="0" width="302" height="68" rx="12" fill="#ECFDF5" stroke="#059669" strokeWidth="3" />
                <text x="151" y="41" textAnchor="middle" fill="#065F46" fontSize="17.5" fontWeight="900">
                  报告引用 1.270 m ➔ 真值放行 ✓
                </text>
              </g>

              {/* Right Bottom: Unverified / Hallucinated Number Blocked */}
              <g transform="translate(316, 114)">
                <rect x="0" y="0" width="302" height="68" rx="12" fill="#FFF1F2" stroke="#E11D48" strokeWidth="2.5" />
                <text x="151" y="41" textAnchor="middle" fill="#9F1239" fontSize="18" fontWeight="900">
                  臆造数值 0.850 m ➔ 自动拦截 ✗
                </text>
              </g>
            </svg>
          </div>
        </div>
      </div>
    </div>
  );
};
