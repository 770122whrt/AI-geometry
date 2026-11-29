import React, { useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { RotateCw } from 'lucide-react';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from './CadStudioCanvas';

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
};

const UnifiedLayer3DScene: React.FC<{ layerIdx: number; yaw33: boolean }> = ({
  layerIdx,
  yaw33,
}) => {
  const parts = useExtractedGlbParts('/models/room_main.glb');
  const slicePlaneRef = useRef<THREE.Mesh>(null);
  const ghostChairRef = useRef<THREE.Group>(null);

  const doorPart = parts.find((p) => p.name.startsWith('p12'));
  const chairPart = parts.find((p) => p.name.startsWith('p15'));

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (slicePlaneRef.current) {
      slicePlaneRef.current.position.y = 0.6 + ((Math.sin(t * 1.8) + 1) * 0.5) * 1.5;
    }
    if (ghostChairRef.current) {
      const k = THREE.MathUtils.smoothstep((Math.sin(t * 2.0) + 1) * 0.5, 0.1, 0.9);
      ghostChairRef.current.position.set(0.95 * k, 0, -0.65 * k);
    }
  });

  return (
    <group
      position={[7.0, 0, 0]}
      rotation={[0, yaw33 ? THREE.MathUtils.degToRad(33) : 0, 0]}
    >
      <group position={[-7.0, 0, 0]}>
        {parts.map((p) => {
          const key = p.name.slice(0, 3);
          const info = ROLE_COLORS[key] ?? { color: '#94A3B8', edge: '#334155' };
          return (
            <CadPartMesh
              key={p.name}
              geometry={p.geometry}
              color={info.color}
              opacity={info.opacity ?? 0.94}
              edgeColor={layerIdx === 2 ? '#059669' : info.edge}
            />
          );
        })}

        {layerIdx === 0 && (
          <group position={[4.68, 0.04, -1.92]}>
            <mesh position={[1.6, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
              <cylinderGeometry args={[0.055, 0.055, 3.2, 18]} />
              <meshBasicMaterial color="#10B981" />
            </mesh>
            <mesh position={[3.3, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
              <coneGeometry args={[0.14, 0.34, 18]} />
              <meshBasicMaterial color="#10B981" />
            </mesh>

            <mesh position={[0, 0, 1.3]} rotation={[Math.PI / 2, 0, 0]}>
              <cylinderGeometry args={[0.055, 0.055, 2.6, 18]} />
              <meshBasicMaterial color="#0284C7" />
            </mesh>
            <mesh position={[0, 0, 2.7]} rotation={[Math.PI / 2, 0, 0]}>
              <coneGeometry args={[0.14, 0.34, 18]} />
              <meshBasicMaterial color="#0284C7" />
            </mesh>

            <mesh position={[0, 1.35, 0]}>
              <cylinderGeometry args={[0.055, 0.055, 2.7, 18]} />
              <meshBasicMaterial color="#7C3AED" />
            </mesh>
            <mesh position={[0, 2.8, 0]}>
              <coneGeometry args={[0.14, 0.34, 18]} />
              <meshBasicMaterial color="#7C3AED" />
            </mesh>
          </group>
        )}

        {layerIdx === 1 && (
          <group>
            <mesh ref={slicePlaneRef} position={[7.0, 1.3, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[5.0, 4.2]} />
              <meshBasicMaterial
                color="#0284C7"
                transparent
                opacity={0.18}
                side={THREE.DoubleSide}
              />
            </mesh>

            {doorPart && (
              <mesh
                position={[doorPart.box.min.x + 0.05, 0.03, doorPart.box.max.z]}
                rotation={[-Math.PI / 2, 0, 0]}
              >
                <circleGeometry args={[1.05, 36, 0, Math.PI / 2]} />
                <meshBasicMaterial
                  color="#F59E0B"
                  transparent
                  opacity={0.38}
                  side={THREE.DoubleSide}
                />
              </mesh>
            )}

            {chairPart && (
              <group ref={ghostChairRef}>
                <CadPartMesh
                  geometry={chairPart.geometry}
                  color="#38BDF8"
                  opacity={0.48}
                  edgeColor="#0284C7"
                />
              </group>
            )}
          </group>
        )}

        {layerIdx === 2 && doorPart && chairPart && (
          <group>
            <mesh
              position={[
                0.5 * (doorPart.center[0] + chairPart.center[0]),
                0.45,
                0.5 * (doorPart.center[2] + chairPart.center[2]),
              ]}
              rotation={[
                0,
                Math.atan2(
                  chairPart.center[0] - doorPart.center[0],
                  chairPart.center[2] - doorPart.center[2]
                ),
                Math.PI / 2,
              ]}
            >
              <cylinderGeometry args={[0.045, 0.045, 1.25, 16]} />
              <meshBasicMaterial color="#10B981" />
            </mesh>
          </group>
        )}
      </group>
    </group>
  );
};

interface UnifiedLayer3DXRayStageProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

const LAYERS = [
  {
    idx: 0,
    num: '01',
    title: '自动摆正房间方向',
    subFocus: '消除不同软件坐标差异',
    headerGrad: 'from-[#7030A0] via-[#513F9D] to-[#3B1B7A]',
    bodyBg: 'bg-[#F5F3FC]',
    ring: 'ring-[#7030A0]',
    tag1: '自动对齐地板与墙面方向',
    tag2: '按位置认出门 · 窗 · 画 · 椅',
    bigNum: '统一基准',
    bigUnit: '',
    kpiSub: 'GLB / USD / IFC 全通用',
    kpiBoxStyle: 'bg-[#513F9D] text-white',
  },
  {
    idx: 1,
    num: '02',
    title: 'AI 规划 × 引擎精算',
    subFocus: '高层推理与底层计算解耦',
    headerGrad: 'from-[#225CAF] via-[#0284C7] to-[#0369A1]',
    bodyBg: 'bg-[#F2F7FD]',
    ring: 'ring-[#225CAF]',
    tag1: 'AI 读懂意图 · 拆解操作步骤',
    tag2: '几何引擎算准毫米坐标与轨迹',
    bigNum: '0 行改码',
    bigUnit: '',
    kpiSub: '直接泛化跨领域新场景',
    kpiBoxStyle: 'bg-[#225CAF] text-white',
  },
  {
    idx: 2,
    num: '03',
    title: '沙盒试跑 × 闭环自检',
    subFocus: '安全试错 · 异常自动回退',
    headerGrad: 'from-[#059669] via-[#0D9488] to-[#065F46]',
    bodyBg: 'bg-[#F0FDF7]',
    ring: 'ring-emerald-600',
    tag1: '每次改动先在沙盒副本试算',
    tag2: '视觉与几何双重确认再保存',
    bigNum: '安全闭环',
    bigUnit: '',
    kpiSub: '原模型零破坏 · 闭合交付',
    kpiBoxStyle: 'bg-emerald-600 text-white',
  },
];

export const UnifiedLayer3DXRayStage: React.FC<UnifiedLayer3DXRayStageProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const [yaw33, setYaw33] = useState(false);
  const layerIdx = activeStep % 3;

  return (
    <div className="grid grid-cols-12 gap-6 h-full min-h-0">
      {/* LEFT 6 COLS: SINGLE COHESIVE 3D MODEL LIGHTING UP STEP 1 -> 2 -> 3 */}
      <div className="col-span-6 studio-3d-stage relative overflow-hidden flex flex-col">
        <div className="absolute top-4 left-4 right-4 z-20 flex items-center justify-between gap-2">
          <div className="flex gap-1.5 bg-white/95 backdrop-blur-md border border-slate-200 p-1.5 rounded-2xl shadow-md">
            {['1. 自动建方向', '2. 引擎精算', '3. 闭环自检'].map((lbl, i) => (
              <button
                key={lbl}
                onClick={() => onSelectStep(i)}
                className={`px-3 py-1.5 rounded-xl text-[16px] font-extrabold transition-all cursor-pointer whitespace-nowrap ${
                  layerIdx === i
                    ? 'bg-[#513F9D] text-white shadow-xs'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>

          <button
            onClick={() => setYaw33((v) => !v)}
            className={`px-3 py-1.5 rounded-xl text-[15px] font-extrabold border shadow-xs flex items-center gap-1.5 cursor-pointer whitespace-nowrap ${
              yaw33
                ? 'bg-[#7030A0] text-white border-[#7030A0]'
                : 'bg-white/92 text-slate-700 border-slate-300 hover:bg-white'
            }`}
          >
            <RotateCw className="w-4 h-4" />
            旋转朝向演示
          </button>
        </div>

        <div className="absolute bottom-4 left-4 right-4 z-20 flex justify-center pointer-events-none">
          <div className="bg-slate-900/90 backdrop-blur-md text-white px-4 py-2 rounded-2xl shadow-lg text-[16.5px] font-extrabold text-center">
            {layerIdx === 0 && '自动顺着地板和墙面摆正方向 · 任意旋转朝向也不迷失方位'}
            {layerIdx === 1 && '在沙盒副本计算开门轨迹与蓝色新椅位 · 毫米级求解安全区'}
            {layerIdx === 2 && '全模型表面闭合与净距双重核验通过后 · 正式保存交付'}
          </div>
        </div>

        <div className="flex-1 w-full min-h-0">
          <CadStudioCanvas cameraPosition={[11.2, 5.6, 5.2]} target={[7.0, 1.3, -0.2]} fov={36} gridY={-0.14}>
            <UnifiedLayer3DScene layerIdx={layerIdx} yaw33={yaw33} />
          </CadStudioCanvas>
        </div>
      </div>

      {/* RIGHT 6 COLS: AUTHENTIC 参考4 RIBBON-HEADER + SPLIT BIG-KPI CARDS */}
      <div className="col-span-6 flex flex-col justify-between gap-4 h-full min-h-0">
        {LAYERS.map((L) => {
          const active = layerIdx === L.idx;
          return (
            <div
              key={L.title}
              onClick={() => onSelectStep(L.idx)}
              className={`rounded-2xl overflow-hidden border-2 flex-1 flex flex-col justify-between cursor-pointer transition-all min-h-0 ${
                L.bodyBg
              } ${
                active
                  ? `border-transparent ring-4 ${L.ring} shadow-2xl scale-[1.01]`
                  : 'border-slate-200/90 shadow-md hover:shadow-lg'
              }`}
            >
              {/* Full-Bleed 参考4 Colored Ribbon Header */}
              <div
                className={`bg-gradient-to-r ${L.headerGrad} px-5 py-3.5 text-white flex items-center justify-between shrink-0`}
              >
                <div className="flex items-baseline gap-3 min-w-0">
                  <span className="text-[31px] font-black tracking-tight whitespace-nowrap">
                    {L.title}
                  </span>
                  <span className="text-[17.5px] font-extrabold text-white/90 truncate">
                    {L.subFocus}
                  </span>
                </div>
                <span className="font-mono-num text-[38px] font-black text-white/35 leading-none shrink-0">
                  {L.num}
                </span>
              </div>

              {/* Split Body: Left 2 Crisp Action Pills + Right Solid Giant Hero KPI Block */}
              <div className="px-4 py-3 flex-1 grid grid-cols-12 gap-3.5 items-stretch min-h-0">
                <div className="col-span-7 flex flex-col justify-between gap-2">
                  <div className="flex-1 rounded-xl bg-white border border-slate-200 px-3.5 flex items-center text-[19px] font-black text-slate-900">
                    ✓ {L.tag1}
                  </div>
                  <div className="flex-1 rounded-xl bg-white border border-slate-200 px-3.5 flex items-center text-[19px] font-black text-[#513F9D]">
                    ✓ {L.tag2}
                  </div>
                </div>

                <div
                  className={`col-span-5 rounded-xl p-3 text-center shadow-sm flex flex-col justify-center ${L.kpiBoxStyle}`}
                >
                  <div className="flex items-baseline justify-center gap-1.5">
                    <span className="text-[30px] font-black leading-none whitespace-nowrap">
                      {L.bigNum}
                    </span>
                    {L.bigUnit && <span className="text-[20px] font-black">{L.bigUnit}</span>}
                  </div>
                  <div className="text-[14.5px] font-extrabold text-white/90 mt-1.5">{L.kpiSub}</div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
