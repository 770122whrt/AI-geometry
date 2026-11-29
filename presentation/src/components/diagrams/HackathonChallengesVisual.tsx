import React from 'react';
import { motion } from 'framer-motion';

interface HackathonChallengesVisualProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const HackathonChallengesVisual: React.FC<HackathonChallengesVisualProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const focus = activeStep % 3;

  return (
    <div className="grid grid-cols-3 gap-6 h-full min-h-0">
      {/* =====================================================================
          CARD 1: 无标签难辨语义 —— 同样是贴墙薄框，靠墙体通孔区分窗与画
      ===================================================================== */}
      <div
        onClick={() => onSelectStep(0)}
        className={`ref4-card overflow-hidden flex flex-col cursor-pointer transition-shadow ${
          focus === 0 ? 'ring-3 ring-[#7030A0] shadow-xl' : 'shadow-md hover:shadow-lg'
        }`}
      >
        <div className="ref4-card-header px-5 py-3.5 flex items-center justify-between shrink-0">
          <span className="text-[22px] font-black whitespace-nowrap">痛点 ①：无标签难辨语义</span>
          <span className="px-3 py-0.5 rounded-xl bg-white/20 text-[16px] font-extrabold whitespace-nowrap">
            窗 vs 画
          </span>
        </div>

        <div className="flex-1 bg-[#F8FAFC] p-4 flex items-center justify-center min-h-0">
          <svg viewBox="0 0 400 440" className="w-full h-full">
            <defs>
              <pattern id="cadGridP2a" width="24" height="24" patternUnits="userSpaceOnUse">
                <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#E2E8F0" strokeWidth="1" />
              </pattern>
              <pattern id="wallHatch" width="8" height="8" patternTransform="rotate(45)" patternUnits="userSpaceOnUse">
                <line x1="0" y1="0" x2="0" y2="8" stroke="#94A3B8" strokeWidth="2" />
              </pattern>
            </defs>
            <rect width="400" height="440" rx="14" fill="url(#cadGridP2a)" stroke="#E2E8F0" strokeWidth="1.5" />

            {/* Top Section: Window Sitting Inside Through-Wall Opening (Left-to-Right Ray) */}
            <text x="200" y="34" textAnchor="middle" fill="#1E293B" fontSize="19" fontWeight="900">
              构件 A：嵌入贯通墙洞 ➔ 真实窗户
            </text>
            {/* Upper & Lower Hatched Wall Cross-Sections */}
            <rect x="172" y="50" width="34" height="44" fill="url(#wallHatch)" stroke="#475569" strokeWidth="2.5" />
            <rect x="172" y="156" width="34" height="44" fill="url(#wallHatch)" stroke="#475569" strokeWidth="2.5" />
            {/* Window Frame Seated Inside Opening */}
            <rect x="181" y="94" width="16" height="62" rx="3" fill="#BAE6FD" stroke="#0284C7" strokeWidth="3" />
            {/* Left-to-Right Animated Sight Ray */}
            <motion.line
              x1="36"
              y1="125"
              x2="346"
              y2="125"
              stroke="#0284C7"
              strokeWidth="6"
              strokeDasharray="14 9"
              animate={{ strokeDashoffset: [46, 0] }}
              transition={{ duration: 0.9, repeat: Infinity, ease: 'linear' }}
            />
            <polygon points="360,125 340,114 340,136" fill="#0284C7" />
            <rect x="242" y="84" width="128" height="30" rx="8" fill="#E0F2FE" stroke="#0284C7" strokeWidth="1.5" />
            <text x="306" y="105" textAnchor="middle" fill="#0369A1" fontSize="17" fontWeight="900">
              射线穿透 ✓
            </text>

            <line x1="24" y1="222" x2="376" y2="222" stroke="#CBD5E1" strokeWidth="2" strokeDasharray="6 6" />

            {/* Bottom Section: Identical Frame Mounted on Unbroken Solid Wall (Same Left-to-Right Ray!) */}
            <text x="200" y="258" textAnchor="middle" fill="#1E293B" fontSize="19" fontWeight="900">
              构件 B：同尺寸薄框贴实墙 ➔ 装饰画框
            </text>
            {/* Continuous Hatched Solid Wall */}
            <rect x="172" y="274" width="34" height="146" fill="url(#wallHatch)" stroke="#475569" strokeWidth="2.5" />
            {/* Thin Picture Frame Mounted on Left Surface of Wall */}
            <rect x="154" y="316" width="16" height="62" rx="3" fill="#FED7AA" stroke="#EA580C" strokeWidth="3" />
            {/* Left-to-Right Ray Blocked by Solid Wall */}
            <line x1="36" y1="347" x2="152" y2="347" stroke="#E11D48" strokeWidth="6" />
            <motion.circle
              cx={154}
              cy={347}
              r="11"
              fill="rgba(225,29,72,0.35)"
              animate={{ scale: [0.85, 1.4, 0.85] }}
              transition={{ duration: 1.1, repeat: Infinity }}
            />
            <rect x="224" y="330" width="146" height="34" rx="8" fill="#FFE4E6" stroke="#E11D48" strokeWidth="1.5" />
            <text x="297" y="353" textAnchor="middle" fill="#BE123C" fontSize="17" fontWeight="900">
              实墙阻挡 ✗
            </text>
          </svg>
        </div>
      </div>

      {/* =====================================================================
          CARD 2: 局部改动易撞易破面 —— 35° 半途撞椅 + 改圆窗残留方洞
      ===================================================================== */}
      <div
        onClick={() => onSelectStep(1)}
        className={`ref4-card overflow-hidden flex flex-col cursor-pointer transition-shadow ${
          focus === 1 ? 'ring-3 ring-[#225CAF] shadow-xl' : 'shadow-md hover:shadow-lg'
        }`}
      >
        <div className="px-5 py-3.5 bg-gradient-to-r from-[#225CAF] to-[#161F62] text-white flex items-center justify-between shrink-0">
          <span className="text-[22px] font-black whitespace-nowrap">痛点 ②：局部改动易撞破面</span>
          <span className="px-3 py-0.5 rounded-xl bg-white/20 text-[16px] font-extrabold whitespace-nowrap">
            开门 &amp; 改窗
          </span>
        </div>

        <div className="flex-1 bg-[#F8FAFC] p-4 flex items-center justify-center min-h-0">
          <svg viewBox="0 0 400 440" className="w-full h-full">
            <rect width="400" height="440" rx="14" fill="url(#cadGridP2a)" stroke="#E2E8F0" strokeWidth="1.5" />

            {/* Top Half: Door Safe at 0° & 90°, Collides Mid-Arc at 35° */}
            <text x="200" y="34" textAnchor="middle" fill="#1E293B" fontSize="19" fontWeight="900">
              运动陷阱：0° 与 90° 均未碰，35° 弧线撞椅
            </text>
            <g transform="translate(54, 48)">
              <path d="M 24 142 A 112 112 0 0 1 136 30 L 24 142 Z" fill="rgba(225,29,72,0.12)" stroke="#E11D48" strokeWidth="2" strokeDasharray="6 4" />
              <line x1="24" y1="16" x2="24" y2="152" stroke="#334155" strokeWidth="8" strokeLinecap="round" />
              {/* 0 deg & 90 deg Safe Ghost Positions */}
              <line x1="24" y1="142" x2="24" y2="30" stroke="#059669" strokeWidth="3.5" strokeDasharray="5 4" />
              <line x1="24" y1="142" x2="136" y2="142" stroke="#059669" strokeWidth="3.5" strokeDasharray="5 4" />
              {/* Chair */}
              <rect x="82" y="54" width="46" height="44" rx="7" fill="#FEE2E2" stroke="#E11D48" strokeWidth="3" />
              <text x="105" y="82" textAnchor="middle" fill="#BE123C" fontSize="17" fontWeight="900">座椅</text>
              {/* Animated Door Leaf */}
              <motion.line
                x1="24"
                y1="142"
                x2="136"
                y2="142"
                stroke="#7030A0"
                strokeWidth="7"
                strokeLinecap="round"
                style={{ originX: '24px', originY: '142px' }}
                animate={{ rotate: [0, -90, 0] }}
                transition={{ duration: 2.6, repeat: Infinity, ease: 'easeInOut' }}
              />
              <text x="236" y="68" textAnchor="middle" fill="#047857" fontSize="17" fontWeight="900">静态测首尾：安全</text>
              <rect x="160" y="86" width="154" height="34" rx="8" fill="#FFE4E6" stroke="#E11D48" strokeWidth="1.5" />
              <text x="237" y="109" textAnchor="middle" fill="#BE123C" fontSize="17" fontWeight="900">中途扫掠碰撞 ✗</text>
            </g>

            <line x1="24" y1="222" x2="376" y2="222" stroke="#CBD5E1" strokeWidth="2" strokeDasharray="6 6" />

            {/* Bottom Half: Resizing Wall + Changing Square Window to Round Leaves Broken Gap */}
            <text x="200" y="258" textAnchor="middle" fill="#1E293B" fontSize="19" fontWeight="900">
              拓扑陷阱：改圆窗未重切墙体 ➔ 残留破洞
            </text>
            <g transform="translate(36, 276)">
              <rect x="0" y="0" width="328" height="136" rx="8" fill="#E2E8F0" stroke="#475569" strokeWidth="3" />
              {/* Old Square Cutout Gap Left Open */}
              <rect x="34" y="24" width="96" height="88" fill="#FFE4E6" stroke="#E11D48" strokeWidth="3" strokeDasharray="6 4" />
              {/* Shifted New Round Window */}
              <circle cx="150" cy="68" r="42" fill="#BAE6FD" stroke="#0284C7" strokeWidth="4.5" />
              <text x="71" y="73" textAnchor="middle" fill="#BE123C" fontSize="15" fontWeight="900">旧方洞</text>
              {/* Clean Callout Inside Right Wall Area With Generous Padding */}
              <rect x="206" y="42" width="108" height="52" rx="8" fill="#FFFFFF" stroke="#E11D48" strokeWidth="2" />
              <text x="260" y="65" textAnchor="middle" fill="#BE123C" fontSize="16" fontWeight="900">非封闭破面</text>
              <text x="260" y="85" textAnchor="middle" fill="#64748B" fontSize="14" fontWeight="bold">须布尔重切</text>
            </g>
          </svg>
        </div>
      </div>

      {/* =====================================================================
          CARD 3: 毫米级公差难盲装 —— 8 孔非对称底板 + 0.5° 偏角卡死放大图
      ===================================================================== */}
      <div
        onClick={() => onSelectStep(2)}
        className={`ref4-card overflow-hidden flex flex-col cursor-pointer transition-shadow ${
          focus === 2 ? 'ring-3 ring-rose-600 shadow-xl' : 'shadow-md hover:shadow-lg'
        }`}
      >
        <div className="px-5 py-3.5 bg-gradient-to-r from-rose-600 to-[#7030A0] text-white flex items-center justify-between shrink-0">
          <span className="text-[22px] font-black whitespace-nowrap">痛点 ③：毫米级公差难盲装</span>
          <span className="px-3 py-0.5 rounded-xl bg-white/20 text-[16px] font-extrabold whitespace-nowrap">
            8 孔插 6 销
          </span>
        </div>

        <div className="flex-1 bg-[#F8FAFC] p-4 flex items-center justify-center min-h-0">
          <svg viewBox="0 0 400 440" className="w-full h-full">
            <rect width="400" height="440" rx="14" fill="url(#cadGridP2a)" stroke="#E2E8F0" strokeWidth="1.5" />

            {/* Top Half: Rectangular 8-Slot Industrial Plate (6 Seated Green Pins + 2 Empty Dashed Slots!) */}
            <text x="200" y="34" textAnchor="middle" fill="#1E293B" fontSize="19" fontWeight="900">
              组合爆炸：8 异形槽配 6 销 = 20,160 种对应
            </text>
            <g transform="translate(52, 50)">
              <rect x="0" y="0" width="296" height="148" rx="14" fill="#E2E8F0" stroke="#475569" strokeWidth="3" />
              {[
                [28, 22, 34, 24, true],
                [102, 20, 28, 28, true],
                [174, 22, 38, 22, false],
                [244, 20, 26, 28, true],
                [28, 100, 28, 26, true],
                [102, 98, 36, 26, false],
                [176, 100, 26, 26, true],
                [242, 98, 32, 28, true],
              ].map(([x, y, w, h, hasPin], idx) => (
                <g key={idx}>
                  <rect
                    x={Number(x)}
                    y={Number(y)}
                    width={Number(w)}
                    height={Number(h)}
                    rx="4"
                    fill="#FFFFFF"
                    stroke="#0284C7"
                    strokeWidth="2"
                    strokeDasharray={hasPin ? undefined : '4 2'}
                  />
                  {hasPin && (
                    <rect
                      x={Number(x) + 5}
                      y={Number(y) + 5}
                      width={Number(w) - 10}
                      height={Number(h) - 10}
                      rx="2"
                      fill="#10B981"
                    />
                  )}
                </g>
              ))}
              <rect x="64" y="58" width="168" height="32" rx="8" fill="#513F9D" />
              <text x="148" y="80" textAnchor="middle" fill="#FFFFFF" fontSize="15" fontWeight="900">
                P(8, 6) = 20,160
              </text>
            </g>

            <line x1="24" y1="222" x2="376" y2="222" stroke="#CBD5E1" strokeWidth="2" strokeDasharray="6 6" />

            {/* Bottom Half: Symmetric CAD Magnified Pin-in-Socket Comparison */}
            <text x="200" y="258" textAnchor="middle" fill="#1E293B" fontSize="19" fontWeight="900">
              精度死穴：孔隙仅 4.0mm，偏转 0.5° 即卡死
            </text>
            <g transform="translate(32, 272)">
              {/* Left CAD Socket-Pin Aligned */}
              <rect x="14" y="10" width="124" height="114" rx="10" fill="#E2E8F0" stroke="#475569" strokeWidth="3" />
              <rect x="30" y="24" width="92" height="86" rx="6" fill="#FFFFFF" stroke="#0284C7" strokeWidth="2.5" />
              <rect x="44" y="38" width="64" height="58" rx="5" fill="#A7F3D0" stroke="#059669" strokeWidth="3" />
              <text x="76" y="73" textAnchor="middle" fill="#065F46" fontSize="17" fontWeight="900">销</text>
              <text x="76" y="148" textAnchor="middle" fill="#047857" fontSize="16" fontWeight="900">
                ✓ 4.0mm 均匀环隙
              </text>

              {/* Right CAD Socket-Pin Tilted Jamming Into Wall */}
              <rect x="198" y="10" width="124" height="114" rx="10" fill="#E2E8F0" stroke="#475569" strokeWidth="3" />
              <rect x="214" y="24" width="92" height="86" rx="6" fill="#FFFFFF" stroke="#64748B" strokeWidth="2.5" />
              <g transform="translate(260, 67) rotate(14)">
                <rect x="-34" y="-31" width="68" height="62" rx="5" fill="#FECDD3" stroke="#E11D48" strokeWidth="3.5" />
              </g>
              <circle cx="300" cy="44" r="9" fill="#E11D48" />
              <circle cx="220" cy="90" r="9" fill="#E11D48" />
              <text x="260" y="148" textAnchor="middle" fill="#BE123C" fontSize="16" fontWeight="900">
                ✗ 偏转 0.5° 卡死干涉
              </text>
            </g>
          </svg>
        </div>
      </div>
    </div>
  );
};
