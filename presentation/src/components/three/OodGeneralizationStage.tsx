import React, { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from './CadStudioCanvas';

// ---------------------------------------------------------------------------
// 1. OOD Case 1 Stage: 4-Wall Cleanroom Lab Showing BOTH Ghost Collision & Repaired Cart!
// ---------------------------------------------------------------------------

const Cleanroom3DScene: React.FC<{ repaired: boolean }> = ({ repaired }) => {
  const initParts = useExtractedGlbParts('/models/ood_cleanroom_lab.glb');
  const repairedParts = useExtractedGlbParts('/models/cleanroom_repaired.glb');
  const activeParts = repaired ? repairedParts : initParts;

  const sideDoorRef = useRef<THREE.Group>(null);
  const mainDoorRef = useRef<THREE.Group>(null);

  const sideHinge = new THREE.Vector3(0.03, 0, -0.64);
  const mainHinge = new THREE.Vector3(2.64, 0, -0.03);

  // Extract original colliding cart so in repaired mode we can also show its translucent red ghost!
  const originalCart = initParts.find((p) => {
    const box = p.box;
    const height = box.max.y - box.min.y;
    const widthX = box.max.x - box.min.x;
    const depthZ = box.max.z - box.min.z;
    const isWall = height > 2.6 && (widthX > 4.0 || depthZ > 4.0);
    const isSideDoor =
      !isWall && box.min.x < 0.6 && box.max.z < -0.5 && (height > 1.9 || (height < 0.2 && box.min.y > 0.8));
    const isMainDoor =
      !isWall && box.min.x > 2.4 && box.max.z > -0.6 && (height > 1.9 || (height < 0.2 && box.min.y > 0.8));
    const isWorkbench = !isWall && widthX > 1.4 && height < 1.3;
    return !isWall && !isSideDoor && !isMainDoor && !isWorkbench && box.min.y <= 0.05 && height > 0.7;
  });

  useFrame(({ clock }) => {
    const t = (Math.sin(clock.getElapsedTime() * 2.1) + 1) * 0.5;
    if (sideDoorRef.current) {
      sideDoorRef.current.rotation.y = THREE.MathUtils.degToRad(-58 * t);
    }
    if (mainDoorRef.current) {
      mainDoorRef.current.rotation.y = THREE.MathUtils.degToRad(55 * t);
    }
  });

  return (
    <group>
      {activeParts.map((p, idx) => {
        const box = p.box;
        const height = box.max.y - box.min.y;
        const widthX = box.max.x - box.min.x;
        const depthZ = box.max.z - box.min.z;

        const isFloor = box.max.y <= 0.05;
        const isWall = height > 2.6 && (widthX > 4.0 || depthZ > 4.0);
        const isSideDoor =
          !isWall && box.min.x < 0.6 && box.max.z < -0.5 && (height > 1.9 || (height < 0.2 && box.min.y > 0.8));
        const isMainDoor =
          !isWall && box.min.x > 2.4 && box.max.z > -0.6 && (height > 1.9 || (height < 0.2 && box.min.y > 0.8));
        const isWorkbench = !isWall && widthX > 1.4 && height < 1.3;
        const isCart = !isWall && !isSideDoor && !isMainDoor && !isWorkbench && box.min.y <= 0.05 && height > 0.7;

        if (isSideDoor) {
          return (
            <group key={`sdoor-${idx}`} position={sideHinge}>
              <group ref={height > 1.9 ? sideDoorRef : undefined}>
                <group position={[-sideHinge.x, -sideHinge.y, -sideHinge.z]}>
                  <CadPartMesh
                    geometry={p.geometry}
                    color={repaired ? '#7C3AED' : '#EF4444'}
                    edgeColor="#1E1B4B"
                  />
                </group>
              </group>
            </group>
          );
        }

        if (isMainDoor) {
          return (
            <group key={`mdoor-${idx}`} position={mainHinge}>
              <group ref={height > 1.9 ? mainDoorRef : undefined}>
                <group position={[-mainHinge.x, -mainHinge.y, -mainHinge.z]}>
                  <CadPartMesh geometry={p.geometry} color="#7C3AED" edgeColor="#1E1B4B" />
                </group>
              </group>
            </group>
          );
        }

        let color = '#0284C7';
        let opacity = 0.96;
        let edge = '#1E293B';

        if (isFloor) {
          color = '#CBD5E1';
          edge = '#64748B';
        } else if (isWall) {
          color = '#FFFFFF';
          opacity = 0.34;
          edge = '#64748B';
        } else if (isWorkbench) {
          color = '#0284C7';
          edge = '#0C4A6E';
        } else if (isCart) {
          color = repaired ? '#10B981' : '#EF4444';
          edge = repaired ? '#064E3B' : '#7F1D1D';
        } else {
          color = p.center[0] > 5.5 ? '#EA580C' : '#0EA5E9';
        }

        return (
          <CadPartMesh
            key={`${repaired ? 'rep' : 'init'}-${p.name}-${idx}`}
            geometry={p.geometry}
            color={color}
            opacity={opacity}
            edgeColor={edge}
          />
        );
      })}

      {/* In Repaired Mode, Show High-Contrast Coral-Red Ghost + Floor Relocation Strip! */}
      {repaired && originalCart && (
        <group>
          <CadPartMesh
            geometry={originalCart.geometry}
            color="#FF3B5C"
            opacity={0.55}
            edgeColor="#9F1239"
          />
          {/* Glowing Floor Ring Under Original Collision Spot */}
          <mesh position={[0.92, 0.03, -1.05]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.42, 0.52, 32]} />
            <meshBasicMaterial color="#E11D48" side={THREE.DoubleSide} />
          </mesh>
        </group>
      )}

      {/* Sweep Arcs on Floor */}
      <mesh position={[0.03, 0.02, -0.64]} rotation={[-Math.PI / 2, 0, -Math.PI / 2]}>
        <circleGeometry args={[0.98, 36, 0, Math.PI / 2]} />
        <meshBasicMaterial
          color={repaired ? '#10B981' : '#EF4444'}
          transparent
          opacity={0.38}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh position={[2.64, 0.02, -0.03]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[1.05, 36, 0, Math.PI / 2]} />
        <meshBasicMaterial color="#10B981" transparent opacity={0.32} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
};

export const OodCleanroomViewport: React.FC<{
  activeStep: number;
  onSelectStep: (s: number) => void;
}> = ({ activeStep, onSelectStep }) => {
  // Default to Repaired view with red ghost visible so BOTH before & after are crystal-clear immediately!
  const repaired = activeStep % 2 === 0;

  return (
    <div className="w-full h-full studio-3d-stage relative overflow-hidden flex flex-col">
      {/* Top Single Unambiguous Control Bar */}
      <div className="absolute top-4 left-4 right-4 z-20 flex items-center justify-between gap-2">
        <div className="flex gap-1.5 bg-white/95 backdrop-blur-md border border-slate-200 p-1.5 rounded-2xl shadow-md">
          <button
            onClick={() => onSelectStep(0)}
            className={`px-3.5 py-1.5 rounded-xl text-[16.5px] font-extrabold cursor-pointer transition-all whitespace-nowrap ${
              repaired ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-700 hover:bg-slate-100'
            }`}
          >
            修复对比态（红虚影 ➔ 绿安全位 ✓）
          </button>
          <button
            onClick={() => onSelectStep(1)}
            className={`px-3.5 py-1.5 rounded-xl text-[16.5px] font-extrabold cursor-pointer transition-all whitespace-nowrap ${
              !repaired ? 'bg-rose-600 text-white shadow-sm' : 'text-slate-700 hover:bg-slate-100'
            }`}
          >
            原始碰撞态（28.5° 撞车 ✗）
          </button>
        </div>

        <div
          className={`px-3.5 py-1.5 rounded-2xl text-white text-[16.5px] font-extrabold shadow-md whitespace-nowrap ${
            repaired ? 'bg-emerald-600' : 'bg-rose-600'
          }`}
        >
          {repaired ? '0.48m ➔ 1.27m 双门零碰撞' : '侧门 28.5° 撞击推车'}
        </div>
      </div>

      {/* Bottom Direct Visual Legend Strip Explaining Red Ghost vs Green Solid */}
      {repaired && (
        <div className="absolute bottom-4 left-4 right-4 z-20 flex items-center justify-center pointer-events-none">
          <div className="bg-white/95 backdrop-blur-md border border-slate-200 shadow-lg rounded-2xl px-5 py-2 flex items-center gap-4 text-[16.5px] font-extrabold whitespace-nowrap">
            <span className="flex items-center gap-2 text-rose-700">
              <span className="w-4 h-4 rounded-sm bg-rose-400/60 border-2 border-rose-600 inline-block shrink-0" />
              红虚影：修复前挡门原位 (28.5° 撞门)
            </span>
            <span className="text-slate-400">➔</span>
            <span className="flex items-center gap-2 text-emerald-700">
              <span className="w-4 h-4 rounded-sm bg-emerald-500 border-2 border-emerald-800 inline-block shrink-0" />
              绿实体：自动退避后安全位 (净距 1.27m ✓)
            </span>
          </div>
        </div>
      )}

      <div className="flex-1 w-full min-h-0">
        <CadStudioCanvas cameraPosition={[8.4, 7.2, 4.2]} target={[3.1, 0.9, -2.3]} fov={37} gridY={-0.14}>
          <Cleanroom3DScene repaired={repaired} />
        </CadStudioCanvas>
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// 2. OOD Case 2 Stage: 8-Socket Robotic Workcell + Light CAD 2D Blueprint Slice
// ---------------------------------------------------------------------------

const Workcell3DScene: React.FC<{ docked: boolean }> = ({ docked }) => {
  const initParts = useExtractedGlbParts('/models/ood_robotics_workcell.glb');
  const dockedParts = useExtractedGlbParts('/models/workcell_docked.glb');
  const movingRef = useRef<THREE.Group>(null);

  const defectivePart = initParts.find((p) => p.center[0] < -1.8);
  const dockedTop = dockedParts.find((p) => p.center[1] > 0.35);
  const dockedBase = dockedParts.find((p) => p.center[1] <= 0.35);

  useFrame((_, delta) => {
    if (!movingRef.current) return;
    const targetPos = docked ? new THREE.Vector3(0, 0, 0) : new THREE.Vector3(0.85, 0.78, 0.55);
    const targetYaw = docked ? 0 : THREE.MathUtils.degToRad(-127.5);
    const speed = Math.min(1, delta * 3.8);
    movingRef.current.position.lerp(targetPos, speed);
    movingRef.current.rotation.y = THREE.MathUtils.lerp(movingRef.current.rotation.y, targetYaw, speed);
  });

  return (
    <group>
      {defectivePart && (
        <group>
          <CadPartMesh geometry={defectivePart.geometry} color="#EF4444" opacity={0.9} edgeColor="#7F1D1D" />
          <mesh position={[-3.1, 0.42, -0.2]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[1.15, 1.28, 36]} />
            <meshBasicMaterial color="#EF4444" side={THREE.DoubleSide} />
          </mesh>
        </group>
      )}

      {dockedBase && <CadPartMesh geometry={dockedBase.geometry} color="#64748B" edgeColor="#0F172A" />}

      {dockedTop && (
        <group ref={movingRef}>
          <CadPartMesh
            geometry={dockedTop.geometry}
            color={docked ? '#10B981' : '#7C3AED'}
            opacity={docked ? 0.62 : 0.92}
            edgeColor="#064E3B"
          />
        </group>
      )}
    </group>
  );
};

export const OodWorkcellViewport: React.FC<{
  activeStep: number;
  onSelectStep: (s: number) => void;
  sec: any;
}> = ({ activeStep, onSelectStep, sec }) => {
  // Default to seated press-fit view so both red rejected & green seated are immediately self-evident!
  const docked = activeStep % 2 === 0;
  // Scaled cleanly inside y=12..154 so ALL 8 holes sit well above the y=182 zoom callout!
  const toSvg = (pt: number[]) => `${140 + pt[0] * 70},${82 + pt[1] * 62}`;

  return (
    <div className="grid grid-cols-12 gap-6 h-full min-h-0">
      <div className="col-span-8 studio-3d-stage relative overflow-hidden flex flex-col">
        <div className="absolute top-4 left-4 right-4 z-20 flex items-center justify-between">
          <div className="flex gap-2 bg-white/95 backdrop-blur-md border border-slate-200 p-1.5 rounded-2xl shadow-md">
            <button
              onClick={() => onSelectStep(0)}
              className={`px-4 py-2 rounded-xl text-[18px] font-extrabold cursor-pointer transition-all ${
                docked ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              压装完成态：旋转 +127.5° 精准落座 ✓
            </button>
            <button
              onClick={() => onSelectStep(1)}
              className={`px-4 py-2 rounded-xl text-[18px] font-extrabold cursor-pointer transition-all ${
                !docked ? 'bg-[#7030A0] text-white shadow-sm' : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              查看压装前初始斜转态 (-127.5°)
            </button>
          </div>
        </div>

        {/* Direct Bottom Labels Identifying Left Red Rejected Part vs Right Green Seated Module */}
        <div className="absolute bottom-4 left-4 right-4 z-20 flex items-center justify-between px-4 pointer-events-none">
          <div className="px-4 py-2 rounded-xl bg-rose-600 text-white text-[17px] font-extrabold shadow-md">
            左侧红件：210mm 超差不良品 ➔ 毫秒拒收 ✗
          </div>
          <div className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-[17px] font-extrabold shadow-md">
            右侧绿件：6 销合格品 ➔ 唯一位姿盲装落座 ✓
          </div>
        </div>

        <div className="flex-1 w-full min-h-0">
          <CadStudioCanvas cameraPosition={[2.5, 3.6, 5.2]} target={[-0.9, 0.55, 0]} fov={37} gridY={0}>
            <Workcell3DScene docked={docked} />
          </CadStudioCanvas>
        </div>
      </div>

      {/* Right 4 Cols: Crisp Light-CAD 8-Socket Blueprint + Zoomed 4.0mm Clearance Detail! */}
      <div className="col-span-4 ref4-card p-5 flex flex-col justify-between min-h-0">
        <div className="flex items-center justify-between shrink-0">
          <span className="text-[21px] font-extrabold text-[#513F9D]">8 孔底座 2D 配合图</span>
          <span className="px-3 py-1 rounded-xl bg-purple-100 text-[#7030A0] text-[17px] font-extrabold">
            6 装入 · 2 冗余留空
          </span>
        </div>

        <div className="my-3 rounded-2xl bg-[#F8FAFC] border border-slate-200 p-3 flex items-center justify-center flex-1 min-h-0">
          {sec ? (
            <svg viewBox="0 0 280 235" className="w-full h-full">
              <defs>
                <pattern id="cadGridP9" width="18" height="18" patternUnits="userSpaceOnUse">
                  <path d="M 18 0 L 0 0 0 18" fill="none" stroke="#E2E8F0" strokeWidth="1" />
                </pattern>
              </defs>
              <rect width="280" height="235" rx="10" fill="url(#cadGridP9)" />

              <polygon
                points={sec.outer_polygon.map(toSvg).join(' ')}
                fill="#FFFFFF"
                stroke="#475569"
                strokeWidth="3"
              />
              {sec.sockets.map((s: any) => (
                <polygon
                  key={s.label}
                  points={s.coords.map(toSvg).join(' ')}
                  fill="#E0F2FE"
                  stroke="#0284C7"
                  strokeWidth="2"
                  strokeDasharray="4 2"
                />
              ))}
              {docked &&
                sec.pins.map((p: any) => (
                  <polygon
                    key={p.label}
                    points={p.coords.map(toSvg).join(' ')}
                    fill="#10B981"
                    stroke="#065F46"
                    strokeWidth="2"
                  />
                ))}

              {/* Magnified 4.0mm Uniform Clearance Callout Strip (Cleanly Below Base Plate!) */}
              <g transform="translate(6, 182)">
                <rect x="0" y="0" width="268" height="44" rx="10" fill="#ECFDF5" stroke="#059669" strokeWidth="2" />
                <rect x="14" y="8" width="28" height="28" rx="4" fill="#FFFFFF" stroke="#0284C7" strokeWidth="2.5" />
                <rect x="21" y="15" width="14" height="14" rx="2" fill="#10B981" />
                <text x="152" y="28" textAnchor="middle" fill="#065F46" fontSize="14" fontWeight="900">
                  单孔放大：四周均匀环隙 4.0mm
                </text>
              </g>
            </svg>
          ) : null}
        </div>

        <div className="text-center text-[19px] font-extrabold text-emerald-700">
          20,160 种排列 ➔ 1 次计算锁定
        </div>
      </div>
    </div>
  );
};
