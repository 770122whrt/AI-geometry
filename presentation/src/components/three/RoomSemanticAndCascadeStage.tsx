import React, { useState, useEffect, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { Play, Pause } from 'lucide-react';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from './CadStudioCanvas';

const ROLE_BY_PART: Record<string, { color: string; edge: string; opacity?: number }> = {
  p03: { color: '#CBD5E1', edge: '#475569' },
  p05: { color: '#FFFFFF', edge: '#64748B', opacity: 0.62 },
  p08: { color: '#FFFFFF', edge: '#64748B', opacity: 0.78 },
  p06: { color: '#FFFFFF', edge: '#64748B', opacity: 0.65 },
  p12: { color: '#7C3AED', edge: '#2E1065' },
  p02: { color: '#F59E0B', edge: '#78350F' },
  p16: { color: '#6366F1', edge: '#312E81' },
  p09: { color: '#6366F1', edge: '#312E81' },
  p04: { color: '#6366F1', edge: '#312E81' },
  p01: { color: '#0284C7', edge: '#0C4A6E' },
  p14: { color: '#38BDF8', edge: '#0284C7', opacity: 0.72 },
  p07: { color: '#EA580C', edge: '#7C2D12' },
  p10: { color: '#FB923C', edge: '#9A3412' },
  p15: { color: '#10B981', edge: '#064E3B' },
};

export const CASCADE_MODELS = [
  {
    file: '/models/t06_4_8m_square.glb',
    w: 4.8,
    winHalf: 0.7,
    tag: '4.8m 方窗',
    desc: '净宽 4.8m：墙·地·方窗初始居中对齐',
  },
  {
    file: '/models/t06_6_0m_square.glb',
    w: 6.0,
    winHalf: 0.7,
    tag: '6.0m 扩宽',
    desc: '扩至 6.0m：右墙携画外移 + 地板后墙拉宽 + 窗随墙居中',
  },
  {
    file: '/models/t06_6_0m_circle.glb',
    w: 6.0,
    winHalf: 0.79,
    tag: '6.0m 圆窗',
    desc: '改等面积圆窗：后墙重开正圆洞 + 圆窗框玻璃同步嵌合',
  },
  {
    file: '/models/t06_5_4m_circle.glb',
    w: 5.4,
    winHalf: 0.79,
    tag: '5.4m 回调',
    desc: '缩回 5.4m：右墙地板内收 + 圆窗联动保持正中 (L = R)',
  },
];

const RoomSemanticScene: React.FC = () => {
  const parts = useExtractedGlbParts('/models/room_main.glb');

  return (
    <group>
      {parts.map((p) => {
        const key = p.name.slice(0, 3);
        const info = ROLE_BY_PART[key] ?? { color: '#94A3B8', edge: '#334155' };
        return (
          <CadPartMesh
            key={p.name}
            geometry={p.geometry}
            color={info.color}
            opacity={info.opacity ?? 1}
            edgeColor={info.edge}
          />
        );
      })}
    </group>
  );
};

const RoomSweepAvoidanceScene: React.FC = () => {
  const parts = useExtractedGlbParts('/models/room_main.glb');
  const sweepBladeRef = useRef<THREE.Group>(null);
  const safeChairRef = useRef<THREE.Group>(null);
  const doorPart = parts.find((p) => p.name.startsWith('p12'));
  const chairPart = parts.find((p) => p.name.startsWith('p15'));

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (sweepBladeRef.current) {
      const k = (Math.sin(t * 2.0) + 1) * 0.5;
      sweepBladeRef.current.rotation.y = -k * (Math.PI / 2);
    }
    if (safeChairRef.current) {
      const m = THREE.MathUtils.smoothstep((Math.sin(t * 1.6) + 1) * 0.5, 0.1, 0.9);
      safeChairRef.current.position.set(1.05 * m, 0, -0.72 * m);
    }
  });

  const hingeX = doorPart ? doorPart.box.min.x + 0.05 : 4.75;
  const hingeZ = doorPart ? doorPart.box.max.z : 1.92;

  return (
    <group>
      {parts.map((p) => {
        const key = p.name.slice(0, 3);
        const isChair = key === 'p15';
        const info = ROLE_BY_PART[key] ?? { color: '#94A3B8', edge: '#334155' };
        if (isChair) return null;
        return (
          <CadPartMesh
            key={p.name}
            geometry={p.geometry}
            color={info.color}
            opacity={info.opacity ?? 0.94}
            edgeColor={info.edge}
          />
        );
      })}

      {chairPart && (
        <CadPartMesh
          geometry={chairPart.geometry}
          color="#FB7185"
          opacity={0.38}
          edgeColor="#BE123C"
        />
      )}

      {chairPart && (
        <group ref={safeChairRef}>
          <CadPartMesh
            geometry={chairPart.geometry}
            color="#10B981"
            opacity={0.96}
            edgeColor="#064E3B"
          />
        </group>
      )}

      <mesh position={[hingeX, 0.03, hingeZ]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[1.12, 28, 0, THREE.MathUtils.degToRad(20.9)]} />
        <meshBasicMaterial color="#10B981" transparent opacity={0.36} side={THREE.DoubleSide} />
      </mesh>

      <mesh position={[hingeX, 0.035, hingeZ]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry
          args={[
            1.12,
            36,
            THREE.MathUtils.degToRad(20.9),
            THREE.MathUtils.degToRad(56.2),
          ]}
        />
        <meshBasicMaterial color="#E11D48" transparent opacity={0.44} side={THREE.DoubleSide} />
      </mesh>

      <group ref={sweepBladeRef} position={[hingeX, 1.02, hingeZ]}>
        <mesh position={[0.52, 0, 0]}>
          <boxGeometry args={[1.04, 1.95, 0.045]} />
          <meshBasicMaterial color="#7C3AED" transparent opacity={0.5} />
        </mesh>
      </group>
    </group>
  );
};

// Coplanar Back-Wall Alignment Bars (Zero Perspective Parallax!) + Highlighted Linked Parts
const RoomCascadeScene: React.FC<{
  modelUrl: string;
  widthM: number;
  winHalf: number;
}> = ({ modelUrl, widthM, winHalf }) => {
  const parts = useExtractedGlbParts(modelUrl);

  // Exact inner room X coordinates from verified GLB bounds: left inner face = 4.60, right inner face = 4.60 + widthM
  const leftInnerX = 4.6;
  const rightInnerX = 4.6 + widthM;
  const centerX = 4.6 + 0.5 * widthM;
  const leftMarginLen = Math.max(0.2, centerX - winHalf - leftInnerX - 0.08);
  const rightMarginLen = Math.max(0.2, rightInnerX - (centerX + winHalf) - 0.08);
  const leftBarCenterX = leftInnerX + 0.04 + 0.5 * leftMarginLen;
  const rightBarCenterX = centerX + winHalf + 0.04 + 0.5 * rightMarginLen;

  // Center the room dynamically at X = 7.6 so widening/shrinking looks crisp and balanced in frame!
  const shiftToViewCenter = 7.6 - centerX;

  return (
    <group position={[shiftToViewCenter, 0, 0]}>
      {parts.map((p, idx) => {
        const key = p.name.slice(0, 3);
        const isRightWall = key === 'p06';
        const isBackWall = key === 'p08';
        const isFloor = key === 'p03';
        const info = ROLE_BY_PART[key];

        let col = info ? info.color : idx % 2 === 0 ? '#FFFFFF' : '#0284C7';
        let edge = info?.edge ?? '#334155';
        let opacity = info?.opacity ?? 0.94;

        if (isRightWall) {
          col = '#A7F3D0';
          edge = '#059669';
          opacity = 0.78;
        } else if (isBackWall) {
          col = '#F0FDFA';
          edge = '#0D9488';
          opacity = 0.88;
        } else if (isFloor) {
          col = '#DCFCE7';
          edge = '#059669';
          opacity = 0.95;
        }

        return (
          <CadPartMesh
            key={`${modelUrl}-${p.name}-${idx}`}
            geometry={p.geometry}
            color={col}
            opacity={opacity}
            edgeColor={edge}
          />
        );
      })}

      {/* COPLANAR ON BACK WALL (z = -1.96): Equal Left & Right Margin Bars + Exact Window Center Tick! */}
      <group position={[0, 2.66, -1.96]}>
        {/* Left Equal-Margin Bar (L) */}
        <mesh position={[leftBarCenterX, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.038, 0.038, leftMarginLen, 16]} />
          <meshBasicMaterial color="#059669" />
        </mesh>
        {/* Right Equal-Margin Bar (R) */}
        <mesh position={[rightBarCenterX, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.038, 0.038, rightMarginLen, 16]} />
          <meshBasicMaterial color="#059669" />
        </mesh>
        {/* Exact Window Vertical Axis Tick Right Above & Below Window (Same Z Plane = Zero Parallax!) */}
        <mesh position={[centerX, 0.02, 0]}>
          <boxGeometry args={[0.06, 0.36, 0.04]} />
          <meshBasicMaterial color="#0284C7" />
        </mesh>
        <mesh position={[centerX, -2.22, 0]}>
          <boxGeometry args={[0.06, 0.42, 0.04]} />
          <meshBasicMaterial color="#0284C7" />
        </mesh>
      </group>

      {/* Front Floor Width Span Bar Moving in Lockstep With Floor & Right Wall */}
      <mesh position={[centerX, 0.03, 1.82]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.035, 0.035, widthM - 0.1, 16]} />
        <meshBasicMaterial color="#059669" />
      </mesh>
    </group>
  );
};

interface RoomSemanticAndCascadeStageProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const RoomSemanticAndCascadeStage: React.FC<RoomSemanticAndCascadeStageProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const isCascade = activeStep >= 2;
  const [cascadeIdx, setCascadeIdx] = useState(2);
  const [autoCycle, setAutoCycle] = useState(true);

  useEffect(() => {
    if (activeStep >= 2) {
      setCascadeIdx(Math.min(activeStep - 2, CASCADE_MODELS.length - 1));
    }
  }, [activeStep]);

  // Smooth auto-cycle through the 4 real watertight models when in Step 03 so linkage animation is vivid!
  useEffect(() => {
    if (!isCascade || !autoCycle) return;
    const timer = window.setInterval(() => {
      setCascadeIdx((prev) => {
        const next = (prev + 1) % CASCADE_MODELS.length;
        onSelectStep(2 + next);
        return next;
      });
    }, 1800);
    return () => window.clearInterval(timer);
  }, [isCascade, autoCycle, onSelectStep]);

  const curCascade = CASCADE_MODELS[cascadeIdx];

  return (
    <div className="w-full h-full studio-3d-stage relative overflow-hidden flex flex-col">
      {/* Top Status Bar */}
      <div className="absolute top-3.5 left-3.5 right-3.5 z-20 flex items-center justify-between gap-2 pointer-events-none">
        <span className="px-4 py-2 rounded-2xl bg-white/95 backdrop-blur-md border border-slate-200 shadow-md text-[17px] font-black text-[#513F9D] truncate">
          {activeStep === 0 && '无名网格 ➔ 推理识出地 · 墙 · 窗 · 门 · 画 · 椅'}
          {activeStep === 1 && '门扇 0°–90° 连续扫掠 + 室内安全移位'}
          {isCascade && curCascade.desc}
        </span>
      </div>

      {/* Symmetric Front-Perspective Camera When in Step 03 So Left Door + Window + Right Wall + Picture All Align! */}
      <div className="flex-1 w-full min-h-0">
        {isCascade ? (
          <CadStudioCanvas
            key="cascade-aligned-cam"
            cameraPosition={[7.6, 4.45, 8.9]}
            target={[7.6, 1.38, -0.15]}
            fov={43}
            gridY={-0.14}
          >
            <RoomCascadeScene
              modelUrl={curCascade.file}
              widthM={curCascade.w}
              winHalf={curCascade.winHalf}
            />
          </CadStudioCanvas>
        ) : (
          <CadStudioCanvas
            key="room-oblique-cam"
            cameraPosition={[10.6, 5.4, 5.6]}
            target={[7.15, 1.35, -0.25]}
            fov={38}
            gridY={-0.14}
            autoRotate={activeStep === 0}
          >
            {activeStep === 0 ? <RoomSemanticScene /> : <RoomSweepAvoidanceScene />}
          </CadStudioCanvas>
        )}
      </div>

      {/* Bottom Interactive 4-State Loop Switcher (With Play/Pause!) */}
      {isCascade ? (
        <div className="absolute bottom-3.5 left-3.5 right-3.5 z-20 flex items-center justify-center">
          <div className="bg-white/95 backdrop-blur-md border border-slate-200 shadow-lg rounded-2xl p-1.5 flex items-center gap-1.5">
            <button
              onClick={() => setAutoCycle((v) => !v)}
              className={`px-3 py-2 rounded-xl text-[16px] font-black flex items-center gap-1 cursor-pointer ${
                autoCycle ? 'bg-[#513F9D] text-white' : 'bg-slate-100 text-slate-700'
              }`}
            >
              {autoCycle ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              联动演示
            </button>
            {CASCADE_MODELS.map((m, i) => (
              <button
                key={m.file}
                onClick={() => {
                  setAutoCycle(false);
                  setCascadeIdx(i);
                  onSelectStep(2 + i);
                }}
                className={`px-3 py-2 rounded-xl text-[16.5px] font-black transition-all cursor-pointer whitespace-nowrap ${
                  i === cascadeIdx
                    ? 'bg-emerald-600 text-white shadow-sm'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                {m.tag}
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div className="absolute bottom-3.5 left-3.5 right-3.5 z-20 flex justify-center pointer-events-none">
          <div className="bg-slate-900/90 backdrop-blur-md text-white rounded-2xl px-4 py-2 text-[16px] font-extrabold text-center">
            {activeStep === 0
              ? '蓝=窗户 · 紫=房门组件 · 橙=实墙挂画 · 绿=独立座椅'
              : '红扇区=20.9°–77.1°挡门干涉区 · 绿椅=求出的室内安全位'}
          </div>
        </div>
      )}
    </div>
  );
};
