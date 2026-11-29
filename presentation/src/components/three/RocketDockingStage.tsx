import React, { useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from './CadStudioCanvas';
import authenticData from '../../data/authenticData.json';
import { Play, Pause } from 'lucide-react';

// X-Ray Semi-Transparent Base + Highlighted Socket Rims So Pin-in-Hole Alignment Is 100% Obvious!
const AnimatedRocketAssembly: React.FC<{ phase: number; autoLoop: boolean }> = ({
  phase,
  autoLoop,
}) => {
  const parts = useExtractedGlbParts('/models/rocket_launchpad_docked.glb');
  const rocketGroupRef = useRef<THREE.Group>(null);

  const sorted = [...parts].sort((a, b) => b.center[1] - a.center[1]);
  const rocketPart = sorted[0];
  const padPart = sorted[1] ?? sorted[0];

  useFrame(({ clock }, delta) => {
    if (!rocketGroupRef.current) return;

    if (autoLoop) {
      const t = (clock.getElapsedTime() % 6.8) / 6.8;
      if (t < 0.3) {
        const k = THREE.MathUtils.smoothstep(t / 0.3, 0, 1);
        rocketGroupRef.current.position.set(0.62 * (1 - k), 0.92, -0.24 * (1 - k));
        rocketGroupRef.current.rotation.y = THREE.MathUtils.degToRad(-40.0 * (1 - k));
      } else if (t < 0.68) {
        const k = THREE.MathUtils.smoothstep((t - 0.3) / 0.38, 0, 1);
        rocketGroupRef.current.position.set(0, 0.92 * (1 - k), 0);
        rocketGroupRef.current.rotation.y = 0;
      } else if (t < 0.88) {
        rocketGroupRef.current.position.set(0, 0, 0);
        rocketGroupRef.current.rotation.y = 0;
      } else {
        const k = THREE.MathUtils.smoothstep((t - 0.88) / 0.12, 0, 1);
        rocketGroupRef.current.position.set(0.62 * k, 0.92 * k, -0.24 * k);
        rocketGroupRef.current.rotation.y = THREE.MathUtils.degToRad(-40.0 * k);
      }
      return;
    }

    const targetPos = new THREE.Vector3(0, 0, 0);
    let targetYaw = 0;
    if (phase === 0) {
      targetPos.set(0.62, 0.92, -0.24);
      targetYaw = THREE.MathUtils.degToRad(-40.0);
    } else if (phase === 1) {
      targetPos.set(0.0, 0.92, 0.0);
      targetYaw = 0.0;
    } else {
      targetPos.set(0.0, 0.0, 0.0);
      targetYaw = 0.0;
    }

    const speed = Math.min(1, delta * 4.5);
    rocketGroupRef.current.position.lerp(targetPos, speed);
    rocketGroupRef.current.rotation.y = THREE.MathUtils.lerp(
      rocketGroupRef.current.rotation.y,
      targetYaw,
      speed
    );
  });

  return (
    <group>
      {/* Semi-transparent CAD glass launchpad — real 3D socket wireframes show directly through! */}
      {padPart && (
        <CadPartMesh
          geometry={padPart.geometry}
          color="#DBEAFE"
          edgeColor="#0284C7"
          opacity={0.46}
        />
      )}

      {rocketPart && (
        <group ref={rocketGroupRef}>
          <CadPartMesh
            geometry={rocketPart.geometry}
            color="#7C3AED"
            edgeColor="#2E1065"
            opacity={0.96}
          />
        </group>
      )}
    </group>
  );
};

interface RocketDockingStageProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const RocketDockingStage: React.FC<RocketDockingStageProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const [autoLoop, setAutoLoop] = useState(true);
  const phase = activeStep % 3;
  const sec = authenticData.rocket_section;

  const toPinSvg = (pt: number[]) => `${105 + pt[0] * 108},${96 + pt[1] * 108}`;
  const c0 = sec.pins[0]?.centroid_uv ?? [0.3826, -0.2722];
  const c1 = sec.pins[1]?.centroid_uv ?? [0.0647, 0.4534];
  const c2 = sec.pins[2]?.centroid_uv ?? [-0.4048, -0.0907];

  return (
    <div className="grid grid-cols-12 gap-5 h-full min-h-0">
      {/* =====================================================================
          LEFT 5 COLS: X-RAY 3D PLUG-IN-SOCKET ASSEMBLY STAGE
      ===================================================================== */}
      <div className="col-span-5 studio-3d-stage relative overflow-hidden flex flex-col">
        <div className="absolute top-3.5 left-3.5 right-3.5 z-20 flex items-center justify-center">
          <div className="flex gap-1.5 bg-white/95 backdrop-blur-md border border-slate-200 p-1.5 rounded-2xl shadow-md">
            <button
              onClick={() => setAutoLoop((v) => !v)}
              className={`px-3 py-1.5 rounded-xl text-[16px] font-black flex items-center gap-1 cursor-pointer whitespace-nowrap ${
                autoLoop ? 'bg-[#7030A0] text-white' : 'bg-slate-100 text-slate-700'
              }`}
            >
              {autoLoop ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              自动演示
            </button>
            {['① 初始歪斜', '② +40°对正孔位', '③ 竖直插到底'].map((lbl, i) => (
              <button
                key={lbl}
                onClick={() => {
                  setAutoLoop(false);
                  onSelectStep(i);
                }}
                className={`px-3 py-1.5 rounded-xl text-[16px] font-black cursor-pointer transition-all whitespace-nowrap ${
                  !autoLoop && phase === i
                    ? 'bg-emerald-600 text-white'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>

        <div className="absolute bottom-3.5 left-3.5 right-3.5 z-20 flex justify-center pointer-events-none">
          <div className="bg-slate-900/90 backdrop-blur-md text-white px-4 py-2 rounded-2xl shadow-lg text-[16.5px] font-black text-center">
            半透明底座透视：空中转正 +40° 对准三个凹槽 ➔ 竖直无碰插入
          </div>
        </div>

        <div className="flex-1 w-full min-h-0">
          <CadStudioCanvas
            cameraPosition={[3.9, 3.0, 4.1]}
            target={[0.0, 1.45, 0]}
            fov={38}
            gridY={0}
          >
            <AnimatedRocketAssembly phase={phase} autoLoop={autoLoop} />
          </CadStudioCanvas>
        </div>
      </div>

      {/* =====================================================================
          RIGHT 7 COLS: TWO SUPER-INTUITIVE VISUAL CARDS WITH GIANT FONTS!
      ===================================================================== */}
      <div className="col-span-7 flex flex-col justify-between gap-4 h-full min-h-0">
        {/* ===================================================================
            CARD 01: Visual Intuition of "Constant Pin-Pair Distance d"
        =================================================================== */}
        <div className="rounded-2xl overflow-hidden border-2 border-slate-200 shadow-lg bg-[#F5F2FC] flex-1 flex flex-col justify-between min-h-0">
          <div className="bg-gradient-to-r from-[#7030A0] via-[#513F9D] to-[#3B1B7A] px-5 py-3 text-white flex items-center justify-between shrink-0">
            <div>
              <div className="text-[29px] font-black tracking-tight leading-none">
                核心巧思 ①：靠「两脚固定间距」一步算准角度
              </div>
            </div>
            <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
              01
            </span>
          </div>

          <div className="p-3.5 flex-1 flex flex-col justify-between gap-2.5 min-h-0">
            {/* Big Intuitive Visual Diagram: Pin Distance d == Hole Distance d => Instant Angle! */}
            <div className="flex-1 grid grid-cols-12 gap-3 items-stretch min-h-0">
              {/* Left Visual: Tilted Plug Pins With Fixed Distance d (Full-Height Zero-Gap!) */}
              <div className="col-span-5 rounded-xl bg-white border-2 border-purple-200 p-2.5 flex flex-col justify-between">
                <div className="text-[19px] font-black text-[#513F9D] text-center">
                  待插零件（怎么歪转都一样）
                </div>
                <div className="flex-1 mt-1.5 rounded-lg bg-purple-50/70 flex items-center justify-center px-2">
                  <svg viewBox="0 0 250 74" className="w-full h-full max-h-[76px]">
                    <g transform="rotate(-10 125 37)">
                      <rect x="18" y="19" width="36" height="36" rx="7" fill="#10B981" stroke="#065F46" strokeWidth="3" />
                      <rect x="196" y="19" width="36" height="36" rx="7" fill="#10B981" stroke="#065F46" strokeWidth="3" />
                      <line x1="54" y1="37" x2="196" y2="37" stroke="#D97706" strokeWidth="5" strokeDasharray="7 4" />
                      <rect x="74" y="20" width="102" height="34" rx="8" fill="#FEF3C7" stroke="#D97706" strokeWidth="2.5" />
                      <text x="125" y="43" textAnchor="middle" fill="#B45309" fontSize="19" fontWeight="900">
                        间距 d 不变
                      </text>
                    </g>
                  </svg>
                </div>
              </div>

              {/* Center + Right Visual: Match Equal-Distance Holes -> Solve +40 deg in 0.08s! */}
              <div className="col-span-7 rounded-xl bg-white border-2 border-[#7030A0] px-4 py-2 flex items-center justify-between gap-3">
                <div className="space-y-1.5">
                  <div className="text-[22px] font-black text-[#7030A0]">
                    直接找间距同为 d 的孔对
                  </div>
                  <div className="text-[18px] font-extrabold text-slate-700">
                    尺寸不符先秒拒 · 无需试上万种排列
                  </div>
                </div>

                <div className="rounded-xl bg-[#513F9D] text-white px-4 py-3 text-center shrink-0 shadow-xs">
                  <div className="font-mono-num text-[30px] font-black leading-none">0.08 s</div>
                  <div className="text-[16px] font-extrabold text-purple-100 mt-1 whitespace-nowrap">
                    一步算出 +40°
                  </div>
                </div>
              </div>
            </div>

            <div className="py-2 px-4 rounded-xl bg-[#513F9D] text-white text-center text-[20px] font-black shrink-0">
              把原本上万次盲目试错，变成「抓不变量 ➔ 一步到位算准角度与位置」
            </div>
          </div>
        </div>

        {/* ===================================================================
            CARD 02: Two-Step Safe Insertion (Top-Down Gap + 47-Step Descent)
        =================================================================== */}
        <div className="rounded-2xl overflow-hidden border-2 border-slate-200 shadow-lg bg-[#EEF6FD] flex-1 flex flex-col justify-between min-h-0">
          <div className="bg-gradient-to-r from-[#225CAF] to-[#0284C7] px-5 py-3 text-white flex items-center justify-between shrink-0">
            <div>
              <div className="text-[29px] font-black tracking-tight leading-none">
                核心巧思 ②：先看俯视间隙 · 再分 47 步防撞插到底
              </div>
            </div>
            <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
              02
            </span>
          </div>

          <div className="p-3.5 flex-1 min-h-0 grid grid-cols-12 gap-3.5 items-stretch">
            {/* Left 4 Cols: Crisp Enlarged 3-Pin-in-Hole View */}
            <div className="col-span-4 rounded-xl bg-white border-2 border-sky-200 p-2 flex items-center justify-center min-h-0">
              <svg viewBox="0 0 210 195" className="h-full w-full max-h-[190px]">
                <circle
                  cx="105"
                  cy="96"
                  r="80"
                  fill="#F8FAFC"
                  stroke="#64748B"
                  strokeWidth="2.5"
                  strokeDasharray="5 3"
                />
                {sec.sockets.map((s) => (
                  <polygon
                    key={s.label}
                    points={s.coords.map(toPinSvg).join(' ')}
                    fill="#BAE6FD"
                    stroke="#0284C7"
                    strokeWidth="3"
                  />
                ))}
                {sec.pins.map((p) => (
                  <polygon
                    key={p.label}
                    points={p.coords.map(toPinSvg).join(' ')}
                    fill="#10B981"
                    stroke="#064E3B"
                    strokeWidth="2"
                  />
                ))}
                <polygon
                  points={[c0, c1, c2].map(toPinSvg).join(' ')}
                  fill="rgba(217, 119, 6, 0.1)"
                  stroke="#D97706"
                  strokeWidth="3.5"
                  strokeDasharray="5 3"
                />
              </svg>
            </div>

            {/* Right 8 Cols: Two Giant Bold Guarantee Blocks */}
            <div className="col-span-8 flex flex-col gap-3 min-h-0">
              <div className="flex-1 rounded-xl bg-white border-2 border-sky-300 px-4 py-2 flex items-center justify-between gap-3">
                <div>
                  <div className="text-[23px] font-black text-[#0369A1]">第 1 关：空中俯视对齐</div>
                  <div className="text-[18px] font-extrabold text-slate-700 mt-0.5">
                    三个异形插脚全部对正蓝孔内部
                  </div>
                </div>
                <div className="rounded-xl bg-[#0284C7] text-white px-4 py-2.5 text-center shrink-0">
                  <div className="font-mono-num text-[28px] font-black leading-none">4.0 mm</div>
                  <div className="text-[15px] font-extrabold text-sky-100 mt-1">四周留足缝隙</div>
                </div>
              </div>

              <div className="flex-1 rounded-xl bg-emerald-600 text-white px-4 py-2 flex items-center justify-between gap-3 shadow-xs">
                <div>
                  <div className="text-[23px] font-black">第 2 关：竖直分段插入</div>
                  <div className="text-[18px] font-extrabold text-emerald-50 mt-0.5">
                    下降过程拆成 47 小步逐段查碰撞
                  </div>
                </div>
                <div className="rounded-xl bg-white/20 px-4 py-2.5 text-center shrink-0">
                  <div className="text-[28px] font-black leading-none whitespace-nowrap">
                    0 磕碰
                  </div>
                  <div className="text-[15px] font-extrabold text-emerald-50 mt-1">平稳插到底</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
