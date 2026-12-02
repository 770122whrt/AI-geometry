import React, { useState, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { Layers, Eye, RotateCw } from 'lucide-react';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from './CadStudioCanvas';
import { PerturbationStressTester } from '../diagrams/PerturbationStressTester';

// 3D Live Narrow-Room Testbed Using Authentic Chair & Door Geometry!
const NarrowRoom3DTestbed: React.FC<{ routeIdx: number; yaw33: boolean }> = ({
  routeIdx,
  yaw33,
}) => {
  const parts = useExtractedGlbParts('/models/room_main.glb');
  const chairGroupRef = useRef<THREE.Group>(null);
  const doorGroupRef = useRef<THREE.Group>(null);

  const rawChair = parts.find((p) => p.name.startsWith('p15'));

  // Center the extracted chair mesh at its own local origin (0, y, 0) so we can place it cleanly in our 1.20m test room!
  const chairOffset = rawChair
    ? new THREE.Vector3(-rawChair.center[0], 0, -rawChair.center[2])
    : new THREE.Vector3();

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();

    // Door swings continuously 0..85 deg around left-front hinge (-0.75, 0, 0.95)
    if (doorGroupRef.current) {
      const swing = (Math.sin(t * 2.2) + 1) * 0.5; // 0..1
      doorGroupRef.current.rotation.y = THREE.MathUtils.degToRad(82 * swing);
    }

    if (!chairGroupRef.current) return;
    if (routeIdx === 0) {
      // Route 1 (Pure VLM/LLM): Hallucinates coordinates right into the right wall (x = +0.72), jittering!
      chairGroupRef.current.position.set(
        0.68 + Math.sin(t * 4.0) * 0.04,
        0,
        0.22 + Math.cos(t * 3.2) * 0.04
      );
    } else if (routeIdx === 1) {
      // Route 2 (Hardcoded B2 Rule "shift +1.0m right"): Pushes chair straight through right wall!
      const k = THREE.MathUtils.smoothstep((Math.sin(t * 1.8) + 1) * 0.5, 0.1, 0.9);
      chairGroupRef.current.position.set(-0.08 + 1.05 * k, 0, 0.35);
    } else {
      // Route 3 (Ours): Smoothly relocates inward along -Z into the green safe feasible zone!
      const k = THREE.MathUtils.smoothstep((Math.sin(t * 1.8) + 1) * 0.5, 0.1, 0.9);
      chairGroupRef.current.position.set(0.05, 0, 0.35 - 1.02 * k);
    }
  });

  const chairColor =
    routeIdx === 0 ? '#EF4444' : routeIdx === 1 ? '#F59E0B' : '#10B981';

  return (
    <group rotation={[0, yaw33 ? THREE.MathUtils.degToRad(33) : 0, 0]}>
      {/* 1.20m Narrow Room Floor (-0.78 .. +0.78 in X, -1.15 .. +1.05 in Z) */}
      <mesh position={[0, -0.04, -0.05]}>
        <boxGeometry args={[1.6, 0.08, 2.24]} />
        <meshStandardMaterial color="#E2E8F0" roughness={0.8} />
      </mesh>

      {/* Left Wall, Back Wall, and Translucent Right Wall (Where VLM & B2 Crash Through!) */}
      {/* Left Wall */}
      <mesh position={[-0.78, 1.05, -0.05]}>
        <boxGeometry args={[0.08, 2.1, 2.24]} />
        <meshStandardMaterial color="#FFFFFF" transparent opacity={0.65} />
      </mesh>
      {/* Back Wall */}
      <mesh position={[0, 1.05, -1.15]}>
        <boxGeometry args={[1.64, 2.1, 0.08]} />
        <meshStandardMaterial color="#FFFFFF" transparent opacity={0.72} />
      </mesh>
      {/* Right Narrow Wall (Flashes Coral When Crashed!) */}
      <mesh position={[0.78, 1.05, -0.05]}>
        <boxGeometry args={[0.08, 2.1, 2.24]} />
        <meshStandardMaterial
          color={routeIdx < 2 ? '#FDA4AF' : '#FFFFFF'}
          transparent
          opacity={routeIdx < 2 ? 0.55 : 0.45}
        />
      </mesh>

      {/* Feasible Indoor Safe Zone Highlight (Route 3) */}
      {routeIdx === 2 && (
        <mesh position={[0.02, 0.015, -0.62]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[1.28, 0.82]} />
          <meshBasicMaterial color="#10B981" transparent opacity={0.28} side={THREE.DoubleSide} />
        </mesh>
      )}

      {/* Door Sweep Sector on Floor */}
      <mesh position={[-0.74, 0.02, 0.96]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.92, 36, 0, Math.PI / 2]} />
        <meshBasicMaterial
          color={routeIdx === 2 ? '#10B981' : '#EF4444'}
          transparent
          opacity={0.34}
          side={THREE.DoubleSide}
        />
      </mesh>

      {/* Live Swinging 3D Door Leaf */}
      <group position={[-0.74, 0, 0.96]} ref={doorGroupRef}>
        <mesh position={[0.45, 0.95, 0]}>
          <boxGeometry args={[0.9, 1.9, 0.05]} />
          <meshStandardMaterial color="#7C3AED" roughness={0.4} />
        </mesh>
      </group>

      {/* Authentic 3D Chair Mesh Moving According to Selected Route! */}
      <group ref={chairGroupRef}>
        {rawChair ? (
          <group position={chairOffset}>
            <CadPartMesh
              geometry={rawChair.geometry}
              color={chairColor}
              opacity={routeIdx === 0 ? 0.78 : 0.96}
              edgeColor="#1E293B"
            />
          </group>
        ) : (
          <mesh position={[0, 0.42, 0]}>
            <boxGeometry args={[0.48, 0.84, 0.48]} />
            <meshStandardMaterial color={chairColor} />
          </mesh>
        )}
      </group>

      {/* When yaw33 is toggled on, show bloated world-axis AABB wireframe vs rotated room */}
      {yaw33 && routeIdx < 2 && (
        <mesh position={[0, 1.05, -0.05]} rotation={[0, THREE.MathUtils.degToRad(-33), 0]}>
          <boxGeometry args={[2.55, 2.12, 2.72]} />
          <meshBasicMaterial color="#E11D48" wireframe />
        </mesh>
      )}
    </group>
  );
};

interface RouteComparison3DStageProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const RouteComparison3DStage: React.FC<RouteComparison3DStageProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const [showBackup2D, setShowBackup2D] = useState(false);
  const [yaw33, setYaw33] = useState(false);
  const routeIdx = activeStep % 3;

  if (showBackup2D) {
    return (
      <div className="w-full h-full relative flex flex-col min-h-0">
        <div className="absolute top-2 right-2 z-30">
          <button
            onClick={() => setShowBackup2D(false)}
            className="px-3.5 py-1.5 rounded-xl bg-[#513F9D] text-white text-[15px] font-extrabold shadow-md flex items-center gap-1.5 cursor-pointer"
          >
            <Eye className="w-4 h-4" />
            切回「3D 窄房实测 + 局部俯视图」主视图
          </button>
        </div>
        <div className="w-full flex-1 min-h-0">
          <PerturbationStressTester activeStep={activeStep} onSelectStep={onSelectStep} />
        </div>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-12 gap-6 h-full min-h-0">
      {/* =====================================================================
          LEFT 7 COLS: LIVE 3D NARROW ROOM SIMULATION
      ===================================================================== */}
      <div className="col-span-7 studio-3d-stage relative overflow-hidden flex flex-col">
        <div className="absolute top-4 left-4 right-4 z-20 flex items-center justify-between gap-2">
          <div className="flex gap-1.5 bg-white/95 backdrop-blur-md border border-slate-200 p-1.5 rounded-2xl shadow-md">
            {[
              { lbl: '① 纯大模型估坐标', activeCls: 'bg-rose-600 text-white' },
              { lbl: '② 固定规则脚本', activeCls: 'bg-amber-600 text-white' },
              { lbl: '③ AI × 几何引擎', activeCls: 'bg-emerald-600 text-white' },
            ].map((item, i) => (
              <button
                key={item.lbl}
                onClick={() => onSelectStep(i)}
                className={`px-3.5 py-1.5 rounded-xl text-[16px] font-extrabold transition-all cursor-pointer ${
                  routeIdx === i ? item.activeCls : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                {item.lbl}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setYaw33((v) => !v)}
              className={`px-3 py-1.5 rounded-xl text-[14px] font-extrabold border shadow-xs flex items-center gap-1 cursor-pointer ${
                yaw33
                  ? 'bg-[#7030A0] text-white border-[#7030A0]'
                  : 'bg-white/92 text-slate-700 border-slate-300 hover:bg-white'
              }`}
            >
              <RotateCw className="w-4 h-4" />
              旋转视角
            </button>

            <button
              onClick={() => setShowBackup2D(true)}
              className="px-3 py-1.5 rounded-xl bg-white/92 hover:bg-white border border-slate-300 text-slate-600 text-[14px] font-bold shadow-xs flex items-center gap-1 cursor-pointer"
            >
              <Layers className="w-4 h-4" />
              备用 2D 图
            </button>
          </div>
        </div>

        {/* Bottom Live 3D Outcome Strip */}
        <div className="absolute bottom-4 left-4 right-4 z-20 flex justify-center pointer-events-none">
          <div
            className={`px-5 py-2.5 rounded-2xl text-white text-[17px] font-extrabold shadow-lg ${
              routeIdx === 0
                ? 'bg-rose-600/95'
                : routeIdx === 1
                ? 'bg-amber-600/95'
                : 'bg-emerald-600/95'
            }`}
          >
            {routeIdx === 0 && '纯大模型：单凭看图估错三维坐标，红椅直接嵌入右侧墙体穿模 ✗'}
            {routeIdx === 1 && '固定规则脚本：写死“向右移 1.0m”，房间缩窄至 1.2m 时直接撞穿右墙越界 ✗'}
            {routeIdx === 2 && '我们的方法：自动求解室内绿色可行域并向纵深退避，开门畅通且不越墙 ✓'}
          </div>
        </div>

        <div className="flex-1 w-full min-h-0">
          <CadStudioCanvas cameraPosition={[2.6, 3.1, 3.2]} target={[0.05, 0.75, -0.05]} fov={38} gridY={-0.08}>
            <NarrowRoom3DTestbed routeIdx={routeIdx} yaw33={yaw33} />
          </CadStudioCanvas>
        </div>
      </div>

      {/* =====================================================================
          RIGHT 5 COLS: SYNCHRONIZED TOP-DOWN LOCAL LOUPE + BASELINE SCORECARD
      ===================================================================== */}
      <div className="col-span-5 flex flex-col justify-between gap-4 h-full min-h-0">
        {/* Top Card: Synchronized Orthographic Local Detail View */}
        <div className="ref4-card p-4 flex-1 flex flex-col justify-between min-h-0">
          <div className="flex items-center justify-between shrink-0">
            <span className="text-[20px] font-black text-[#513F9D]">
              同步俯视局部放大图（1.20 m 窄房截面）
            </span>
            <span
              className={`px-3 py-0.5 rounded-lg text-[15px] font-extrabold ${
                routeIdx === 2 ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'
              }`}
            >
              {routeIdx === 0 && '穿模 -0.24 m ✗'}
              {routeIdx === 1 && '越界 +0.38 m ✗'}
              {routeIdx === 2 && '窄房门距 1.5036 m ✓'}
            </span>
          </div>

          <div className="my-2 rounded-xl bg-[#F8FAFC] border border-slate-200 p-2 flex-1 min-h-0 flex items-center justify-center">
            <svg viewBox="0 0 420 220" className="w-full h-full">
              <defs>
                <pattern id="loupeGridP3" width="20" height="20" patternUnits="userSpaceOnUse">
                  <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#E2E8F0" strokeWidth="1" />
                </pattern>
              </defs>
              <rect width="420" height="220" rx="10" fill="url(#loupeGridP3)" />

              <g transform={`translate(200, 118) rotate(${yaw33 ? -33 : 0})`}>
                {/* 1.20m Caliper */}
                <line x1="-74" y1="-88" x2="74" y2="-88" stroke="#475569" strokeWidth="2" />
                <line x1="-74" y1="-94" x2="-74" y2="-82" stroke="#475569" strokeWidth="2" />
                <line x1="74" y1="-94" x2="74" y2="-82" stroke="#475569" strokeWidth="2" />
                <rect x="-34" y="-98" width="68" height="20" rx="4" fill="#F8FAFC" />
                <text x="0" y="-83" textAnchor="middle" fill="#334155" fontSize="14" fontWeight="900">
                  1.20 m
                </text>

                {/* Room Shell */}
                <rect x="-74" y="-72" width="148" height="152" rx="5" fill="#FFFFFF" stroke="#475569" strokeWidth="6" />
                <path
                  d="M -70 76 A 72 72 0 0 1 2 4 L -70 76 Z"
                  fill={routeIdx === 2 ? 'rgba(16,185,129,0.18)' : 'rgba(225,29,72,0.16)'}
                  stroke={routeIdx === 2 ? '#059669' : '#E11D48'}
                  strokeWidth="2"
                  strokeDasharray="4 3"
                />

                {routeIdx === 0 && (
                  <g>
                    <rect x="44" y="-12" width="52" height="44" rx="6" fill="#FECDD3" stroke="#E11D48" strokeWidth="3" strokeDasharray="5 3" />
                    <text x="70" y="15" textAnchor="middle" fill="#9F1239" fontSize="14" fontWeight="900">穿墙!</text>
                  </g>
                )}

                {routeIdx === 1 && (
                  <g>
                    <rect x="-22" y="10" width="44" height="38" rx="5" fill="none" stroke="#94A3B8" strokeWidth="2" strokeDasharray="4 3" />
                    <line x1="22" y1="29" x2="88" y2="29" stroke="#D97706" strokeWidth="4" />
                    <rect x="66" y="10" width="46" height="38" rx="6" fill="#FDE68A" stroke="#E11D48" strokeWidth="3" />
                    <text x="89" y="34" textAnchor="middle" fill="#92400E" fontSize="14" fontWeight="900">越界✗</text>
                  </g>
                )}

                {routeIdx === 2 && (
                  <g>
                    <rect x="-60" y="-62" width="120" height="52" rx="6" fill="#ECFDF5" stroke="#10B981" strokeWidth="2" strokeDasharray="4 3" />
                    <rect x="-22" y="12" width="44" height="38" rx="5" fill="none" stroke="#94A3B8" strokeWidth="2" strokeDasharray="4 3" />
                    <line x1="0" y1="10" x2="0" y2="-12" stroke="#059669" strokeWidth="3.5" />
                    <rect x="-22" y="-56" width="44" height="38" rx="6" fill="#10B981" stroke="#065F46" strokeWidth="2.5" />
                    <text x="0" y="-32" textAnchor="middle" fill="#FFFFFF" fontSize="14" fontWeight="900">安全✓</text>
                  </g>
                )}
              </g>
            </svg>
          </div>
        </div>

        {/* Bottom Card: Clean 3-Route Mechanism Comparison (No Leaked Benchmark Scores!) */}
        <div className="ref4-card p-4 space-y-2.5 shrink-0">
          <div className="text-[18px] font-black text-slate-800">
            三种技术路线核心机制对比
          </div>
          <div className="grid grid-cols-3 gap-2.5 text-center">
            <div
              onClick={() => onSelectStep(0)}
              className={`p-3 rounded-xl border-2 cursor-pointer transition-all ${
                routeIdx === 0 ? 'bg-rose-50 border-rose-400 shadow-xs' : 'bg-slate-50 border-slate-200'
              }`}
            >
              <div className="text-[15px] font-extrabold text-slate-600">纯大模型</div>
              <div className="text-[20px] font-black text-rose-600 mt-1">看图猜坐标</div>
              <div className="text-[13.5px] font-bold text-rose-800 mt-0.5">缺三维约束必穿模</div>
            </div>

            <div
              onClick={() => onSelectStep(1)}
              className={`p-3 rounded-xl border-2 cursor-pointer transition-all ${
                routeIdx === 1 ? 'bg-amber-50 border-amber-400 shadow-xs' : 'bg-slate-50 border-slate-200'
              }`}
            >
              <div className="text-[15px] font-extrabold text-slate-600">固定规则脚本</div>
              <div className="text-[20px] font-black text-amber-700 mt-1">写死平移量</div>
              <div className="text-[13.5px] font-bold text-amber-900 mt-0.5">换房间尺寸即越界</div>
            </div>

            <div
              onClick={() => onSelectStep(2)}
              className={`p-3 rounded-xl border-2 cursor-pointer transition-all ${
                routeIdx === 2 ? 'bg-emerald-50 border-emerald-500 shadow-xs' : 'bg-slate-50 border-slate-200'
              }`}
            >
              <div className="text-[15px] font-extrabold text-emerald-900">AI × 几何引擎</div>
              <div className="text-[20px] font-black text-emerald-600 mt-1">实时解可行域</div>
              <div className="text-[13.5px] font-bold text-emerald-800 mt-0.5">任意房型自动避障</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
