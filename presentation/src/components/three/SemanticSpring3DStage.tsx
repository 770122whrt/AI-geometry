import React, { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import * as THREE from 'three';
import { Share2, Box } from 'lucide-react';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from './CadStudioCanvas';

// ============================================================================
// Primary View: Sleek, Planar, Abstract Semantic Graph Network Schematic
// (Pure 2D Graph Network Topology — Zero Edge Crossings, Iconic Nodes, Self-Loop & Attention Pulses)
// ============================================================================

const AbstractSemanticGraphSchematic: React.FC<{ activePulse: boolean }> = ({ activePulse }) => {
  // 100% Planar (Zero-Crossing) 5-Node Graph Layout in 560x500 viewBox
  const nodes = {
    wall: { x: 148, y: 258 },  // Source Hub: Wall
    win: { x: 378, y: 122 },   // Coupled Node 1: Round Window (with Self-Loop)
    pic: { x: 438, y: 258 },   // Coupled Node 2: Picture Frame
    door: { x: 212, y: 408 },  // Coupled Node 3: Swinging Door
    chair: { x: 414, y: 408 }, // Coupled Node 4: Chair (via Door clearance)
  };

  // Graceful Bezier Graph Edge Paths (Zero Crossings!)
  const pathWallWin = `M ${nodes.wall.x} ${nodes.wall.y} Q 244 164 ${nodes.win.x} ${nodes.win.y}`;
  const pathWallPic = `M ${nodes.wall.x} ${nodes.wall.y} Q 293 252 ${nodes.pic.x} ${nodes.pic.y}`;
  const pathWallDoor = `M ${nodes.wall.x} ${nodes.wall.y} Q 164 344 ${nodes.door.x} ${nodes.door.y}`;
  const pathDoorChair = `M ${nodes.door.x} ${nodes.door.y} Q 313 424 ${nodes.chair.x} ${nodes.chair.y}`;

  // Outer Perimeter Decoupled Edges (Pruned / Non-propagating — Zero Crossings!)
  const pathWinPic = `M ${nodes.win.x} ${nodes.win.y} Q 428 186 ${nodes.pic.x} ${nodes.pic.y}`;
  const pathPicChair = `M ${nodes.pic.x} ${nodes.pic.y} Q 444 338 ${nodes.chair.x} ${nodes.chair.y}`;

  return (
    <div className="w-full h-full flex items-center justify-center px-3 py-1">
      <svg viewBox="0 0 560 500" className="w-full h-full select-none">
        <defs>
          {/* Subtle Graph Canvas Gradient */}
          <radialGradient id="graphCanvasBg" cx="32%" cy="50%" r="72%">
            <stop offset="0%" stopColor="#FAF8FF" />
            <stop offset="55%" stopColor="#FFFFFF" />
            <stop offset="100%" stopColor="#F8FAFC" />
          </radialGradient>

          {/* Subtle Dot Matrix Pattern */}
          <pattern id="abstractDotGrid" width="24" height="24" patternUnits="userSpaceOnUse">
            <circle cx="12" cy="12" r="1.25" fill="#CBD5E1" opacity="0.6" />
          </pattern>

          {/* Soft Attention Halo Around Hub Node */}
          <radialGradient id="hubAmbientGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#7030A0" stopOpacity="0.20" />
            <stop offset="65%" stopColor="#7030A0" stopOpacity="0.06" />
            <stop offset="100%" stopColor="#7030A0" stopOpacity="0" />
          </radialGradient>

          {/* Clean Drop Shadow for Graph Nodes & Pills */}
          <filter id="nodeShadow" x="-22%" y="-22%" width="144%" height="144%">
            <feDropShadow dx="0" dy="6" stdDeviation="7" floodColor="#1E1B4B" floodOpacity="0.10" />
          </filter>

          <filter id="pillShadow" x="-15%" y="-20%" width="130%" height="150%">
            <feDropShadow dx="0" dy="2" stdDeviation="3" floodColor="#0F172A" floodOpacity="0.07" />
          </filter>

          {/* Weighted Edge Gradients (userSpaceOnUse prevents 0-height bbox vanish!) */}
          <linearGradient id="gradWallWin" gradientUnits="userSpaceOnUse" x1="148" y1="258" x2="378" y2="122">
            <stop offset="0%" stopColor="#7030A0" />
            <stop offset="100%" stopColor="#0284C7" />
          </linearGradient>

          <linearGradient id="gradWallPic" gradientUnits="userSpaceOnUse" x1="148" y1="258" x2="438" y2="258">
            <stop offset="0%" stopColor="#7030A0" />
            <stop offset="100%" stopColor="#EA580C" />
          </linearGradient>

          <linearGradient id="gradDoorChair" gradientUnits="userSpaceOnUse" x1="212" y1="408" x2="414" y2="408">
            <stop offset="0%" stopColor="#7C3AED" />
            <stop offset="100%" stopColor="#059669" />
          </linearGradient>
        </defs>

        {/* Rounded Graph Card Container */}
        <rect
          x="10"
          y="8"
          width="540"
          height="484"
          rx="24"
          fill="url(#graphCanvasBg)"
          stroke="#E2E8F0"
          strokeWidth="2"
        />
        <rect x="14" y="12" width="532" height="476" rx="20" fill="url(#abstractDotGrid)" />

        {/* Subtle Concentric Neighborhood Ripples (Abstract Graph Topology Field) */}
        <circle
          cx={nodes.wall.x}
          cy={nodes.wall.y}
          r="116"
          fill="url(#hubAmbientGlow)"
        />
        <circle
          cx={nodes.wall.x}
          cy={nodes.wall.y}
          r="92"
          fill="none"
          stroke="#DDD6FE"
          strokeWidth="1.4"
          strokeDasharray="4 6"
          opacity="0.85"
        />

        {/* ===================================================================
            1. DECOUPLED GRAPH EDGES (Outer Perimeter Dashed — Zero Propagation)
        =================================================================== */}
        <path
          d={pathWinPic}
          fill="none"
          stroke="#94A3B8"
          strokeWidth="2.5"
          strokeDasharray="6 7"
          strokeLinecap="round"
          opacity="0.75"
        />
        <path
          d={pathPicChair}
          fill="none"
          stroke="#94A3B8"
          strokeWidth="2.5"
          strokeDasharray="6 7"
          strokeLinecap="round"
          opacity="0.75"
        />

        {/* Subtle "解耦" micro-tag on outer dashed edge */}
        <g transform="translate(454, 332)">
          <rect x="-26" y="-11" width="52" height="22" rx="11" fill="#F8FAFC" stroke="#CBD5E1" strokeWidth="1.4" />
          <text y="4" textAnchor="middle" fill="#64748B" fontSize="11.5" fontWeight="800">
            解耦
          </text>
        </g>

        {/* ===================================================================
            2. SELF-LOOP ON ROUND WINDOW NODE (Graph Self-Constraint: 保圆)
        =================================================================== */}
        <path
          d={`M ${nodes.win.x - 24} ${nodes.win.y - 40} C ${nodes.win.x - 42} ${nodes.win.y - 96}, ${nodes.win.x + 42} ${nodes.win.y - 96}, ${nodes.win.x + 24} ${nodes.win.y - 40}`}
          fill="none"
          stroke="#BAE6FD"
          strokeWidth="9"
          strokeLinecap="round"
          opacity="0.6"
        />
        <path
          d={`M ${nodes.win.x - 24} ${nodes.win.y - 40} C ${nodes.win.x - 42} ${nodes.win.y - 96}, ${nodes.win.x + 42} ${nodes.win.y - 96}, ${nodes.win.x + 24} ${nodes.win.y - 40}`}
          fill="none"
          stroke="#0284C7"
          strokeWidth="3.5"
          strokeLinecap="round"
        />
        <g transform={`translate(${nodes.win.x}, ${nodes.win.y - 82})`} filter="url(#pillShadow)">
          <rect x="-34" y="-12" width="68" height="24" rx="12" fill="#F0F9FF" stroke="#0284C7" strokeWidth="1.6" />
          <text y="4.5" textAnchor="middle" fill="#0369A1" fontSize="12.5" fontWeight="900">
            自环保圆
          </text>
        </g>

        {/* ===================================================================
            3. WEIGHTED SEMANTIC COUPLING EDGES (Smooth Curved Graph Links)
        =================================================================== */}
        {/* Edge A: Wall <===> Window (Strong Proportional Coupling) */}
        <path
          d={pathWallWin}
          fill="none"
          stroke="#BAE6FD"
          strokeWidth="14"
          strokeLinecap="round"
          opacity="0.55"
        />
        <path
          d={pathWallWin}
          fill="none"
          stroke="url(#gradWallWin)"
          strokeWidth="6"
          strokeLinecap="round"
        />

        {/* Edge B: Wall <===> Picture (Strong Rigid Follow Coupling) */}
        <path
          d={pathWallPic}
          fill="none"
          stroke="#FED7AA"
          strokeWidth="14"
          strokeLinecap="round"
          opacity="0.55"
        />
        <path
          d={pathWallPic}
          fill="none"
          stroke="url(#gradWallPic)"
          strokeWidth="6"
          strokeLinecap="round"
        />

        {/* Edge C1 & C2: Wall <---> Door <---> Chair (2-Hop Boundary & Clearance Chain) */}
        <path
          d={pathWallDoor}
          fill="none"
          stroke="#DDD6FE"
          strokeWidth="11"
          strokeLinecap="round"
          opacity="0.55"
        />
        <path
          d={pathWallDoor}
          fill="none"
          stroke="#7C3AED"
          strokeWidth="4.5"
          strokeLinecap="round"
        />

        <path
          d={pathDoorChair}
          fill="none"
          stroke="#A7F3D0"
          strokeWidth="12"
          strokeLinecap="round"
          opacity="0.55"
        />
        <path
          d={pathDoorChair}
          fill="none"
          stroke="url(#gradDoorChair)"
          strokeWidth="5"
          strokeLinecap="round"
        />

        {/* ===================================================================
            4. ANIMATED MESSAGE-PASSING ATTENTION PULSES ALONG ACTIVE EDGES
        =================================================================== */}
        {activePulse && (
          <>
            {/* Pulse: Wall -> Window */}
            <motion.circle
              r="7.5"
              fill="#0284C7"
              initial={{ cx: nodes.wall.x, cy: nodes.wall.y, opacity: 0 }}
              animate={{
                cx: [nodes.wall.x, 248, nodes.win.x],
                cy: [nodes.wall.y, 162, nodes.win.y],
                opacity: [0.15, 1, 0.15],
              }}
              transition={{ duration: 2.0, repeat: Infinity, ease: 'easeInOut' }}
            />
            {/* Pulse: Wall -> Picture */}
            <motion.circle
              r="7.5"
              fill="#EA580C"
              initial={{ cx: nodes.wall.x, cy: nodes.wall.y, opacity: 0 }}
              animate={{
                cx: [nodes.wall.x, 293, nodes.pic.x],
                cy: [nodes.wall.y, nodes.wall.y, nodes.pic.y],
                opacity: [0.15, 1, 0.15],
              }}
              transition={{ duration: 2.0, repeat: Infinity, ease: 'easeInOut', delay: 0.35 }}
            />
            {/* 2-Hop Pulse: Wall -> Door -> Chair */}
            <motion.circle
              r="6.5"
              fill="#059669"
              initial={{ cx: nodes.wall.x, cy: nodes.wall.y, opacity: 0 }}
              animate={{
                cx: [nodes.wall.x, 172, nodes.door.x, 313, nodes.chair.x],
                cy: [nodes.wall.y, 336, nodes.door.y, 420, nodes.chair.y],
                opacity: [0.15, 0.95, 1, 0.95, 0.15],
              }}
              transition={{ duration: 2.8, repeat: Infinity, ease: 'easeInOut', delay: 0.6 }}
            />
          </>
        )}

        {/* ===================================================================
            5. CRISP FLOATING EDGE RELATION PILLS (Zero Overlap, Zero Math Soup)
        =================================================================== */}
        <g transform="translate(250, 168)" filter="url(#pillShadow)">
          <rect x="-42" y="-14" width="84" height="28" rx="14" fill="#FFFFFF" stroke="#0284C7" strokeWidth="2" />
          <text y="5" textAnchor="middle" fill="#0369A1" fontSize="13.5" fontWeight="900">
            等比居中
          </text>
        </g>

        <g transform="translate(298, 255)" filter="url(#pillShadow)">
          <rect x="-42" y="-14" width="84" height="28" rx="14" fill="#FFFFFF" stroke="#EA580C" strokeWidth="2" />
          <text y="5" textAnchor="middle" fill="#C2410C" fontSize="13.5" fontWeight="900">
            贴附跟随
          </text>
        </g>

        <g transform="translate(313, 420)" filter="url(#pillShadow)">
          <rect x="-42" y="-14" width="84" height="28" rx="14" fill="#FFFFFF" stroke="#059669" strokeWidth="2" />
          <text y="5" textAnchor="middle" fill="#047857" fontSize="13.5" fontWeight="900">
            开门避让
          </text>
        </g>

        {/* ===================================================================
            6. ICONIC GRAPH NETWORK NODES (Visual Symbols + Clean Labels)
        =================================================================== */}

        {/* HUB NODE: Host Wall (Active Edit Source) */}
        <g transform={`translate(${nodes.wall.x}, ${nodes.wall.y})`} filter="url(#nodeShadow)">
          <circle r="60" fill="#F5F3FF" stroke="#7030A0" strokeWidth="4.5" />
          <circle r="51" fill="#FFFFFF" stroke="#DDD6FE" strokeWidth="1.5" />
          {/* Architectural Wall + Bidirectional Stretch Icon */}
          <rect x="-22" y="-27" width="44" height="26" rx="4" fill="#EDE9FE" stroke="#7030A0" strokeWidth="2.5" />
          <line x1="-22" y1="-14" x2="22" y2="-14" stroke="#C4B5FD" strokeWidth="1.5" />
          <line x1="0" y1="-27" x2="0" y2="-14" stroke="#C4B5FD" strokeWidth="1.5" />
          <path
            d="M -33 -14 L -26 -14 M -30 -18 L -34 -14 L -30 -10 M 26 -14 L 33 -14 M 30 -18 L 34 -14 L 30 -10"
            fill="none"
            stroke="#7030A0"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <text y="21" textAnchor="middle" fill="#3B0764" fontSize="18" fontWeight="900">
            墙体
          </text>
          <text y="38" textAnchor="middle" fill="#7030A0" fontSize="11.5" fontWeight="900">
            主动编辑源
          </text>
        </g>

        {/* NODE 2: Round Window */}
        <g transform={`translate(${nodes.win.x}, ${nodes.win.y})`} filter="url(#nodeShadow)">
          <circle r="48" fill="#FFFFFF" stroke="#0284C7" strokeWidth="4" />
          <circle cx="0" cy="-10" r="15.5" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2.8" />
          <line x1="-15.5" y1="-10" x2="15.5" y2="-10" stroke="#0284C7" strokeWidth="1.8" />
          <line x1="0" y1="-25.5" x2="0" y2="5.5" stroke="#0284C7" strokeWidth="1.8" />
          <text y="26" textAnchor="middle" fill="#0C4A6E" fontSize="17" fontWeight="900">
            圆窗
          </text>
        </g>

        {/* NODE 3: Wall Picture */}
        <g transform={`translate(${nodes.pic.x}, ${nodes.pic.y})`} filter="url(#nodeShadow)">
          <circle r="48" fill="#FFFFFF" stroke="#EA580C" strokeWidth="4" />
          <rect x="-17" y="-24" width="34" height="24" rx="3.5" fill="#FFEDD5" stroke="#EA580C" strokeWidth="2.6" />
          <circle cx="-6" cy="-15" r="2.8" fill="#EA580C" />
          <path
            d="M -13 -4 L -3 -13 L 5 -6 L 11 -11 L 15 -4"
            fill="none"
            stroke="#EA580C"
            strokeWidth="2.1"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <text y="25" textAnchor="middle" fill="#7C2D12" fontSize="17" fontWeight="900">
            挂画
          </text>
        </g>

        {/* NODE 4: Door Swing */}
        <g transform={`translate(${nodes.door.x}, ${nodes.door.y})`} filter="url(#nodeShadow)">
          <circle r="46" fill="#FFFFFF" stroke="#7C3AED" strokeWidth="3.8" />
          <path d="M 12 2 A 25 25 0 0 0 -13 -23 L -13 2 Z" fill="#F3E8FF" />
          <path
            d="M 12 2 A 25 25 0 0 0 -13 -23"
            fill="none"
            stroke="#7C3AED"
            strokeWidth="2.2"
            strokeDasharray="3 2.5"
          />
          <line x1="-13" y1="-23" x2="-13" y2="2" stroke="#7C3AED" strokeWidth="3.2" strokeLinecap="round" />
          <line x1="-13" y1="2" x2="12" y2="2" stroke="#C4B5FD" strokeWidth="2" strokeLinecap="round" />
          <text y="25" textAnchor="middle" fill="#4C1D95" fontSize="17" fontWeight="900">
            房门
          </text>
        </g>

        {/* NODE 5: Chair */}
        <g transform={`translate(${nodes.chair.x}, ${nodes.chair.y})`} filter="url(#nodeShadow)">
          <circle r="46" fill="#FFFFFF" stroke="#059669" strokeWidth="3.8" />
          <path
            d="M -11 -23 L -11 -4 L 11 -4 M -11 -4 L -11 6 M 11 -4 L 11 6 M -6 -23 L -6 -4"
            fill="none"
            stroke="#059669"
            strokeWidth="2.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <text y="25" textAnchor="middle" fill="#064E3B" fontSize="17" fontWeight="900">
            座椅
          </text>
        </g>
      </svg>
    </div>
  );
};

// ============================================================================
// Retained Optional View: 3D Physical Helical Spring Metaphor
// ============================================================================

const HelicalSpring3D: React.FC<{
  start: [number, number, number];
  end: [number, number, number];
  color: string;
}> = ({ start, end, color }) => {
  const geom = useMemo(() => {
    const p0 = new THREE.Vector3(...start);
    const p1 = new THREE.Vector3(...end);
    const dir = new THREE.Vector3().subVectors(p1, p0);
    const unit = dir.clone().normalize();
    const upRef = Math.abs(unit.y) < 0.9 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(1, 0, 0);
    const u = new THREE.Vector3().crossVectors(unit, upRef).normalize();
    const v = new THREE.Vector3().crossVectors(unit, u).normalize();

    const pts: THREE.Vector3[] = [];
    for (let i = 0; i <= 64; i++) {
      const t = i / 64;
      const env = Math.sin(Math.min(t * 7, (1 - t) * 7, 1) * (Math.PI * 0.5));
      const ang = t * 7 * Math.PI * 2;
      const base = p0.clone().addScaledVector(dir, t);
      base.addScaledVector(u, Math.cos(ang) * 0.08 * env);
      base.addScaledVector(v, Math.sin(ang) * 0.08 * env);
      pts.push(base);
    }
    return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 64, 0.022, 10, false);
  }, [start, end]);

  return (
    <mesh geometry={geom}>
      <meshStandardMaterial color={color} roughness={0.3} metalness={0.15} />
    </mesh>
  );
};

const SpringMetaphorBackupScene: React.FC<{ expanded: boolean }> = ({ expanded }) => {
  const modelUrl = expanded ? '/models/t06_6_0m_circle.glb' : '/models/t06_5_4m_circle.glb';
  const widthM = expanded ? 6.0 : 5.4;
  const parts = useExtractedGlbParts(modelUrl);
  const winCenterX = 4.6 + 0.5 * widthM;
  const shiftX = 7.6 - winCenterX;

  return (
    <group position={[shiftX, 0, 0]}>
      {parts.map((p, idx) => {
        const key = p.name.slice(0, 3);
        const col =
          key === 'p01'
            ? '#0284C7'
            : key === 'p07' || key === 'p10'
            ? '#F97316'
            : key === 'p12'
            ? '#8B5CF6'
            : key === 'p15'
            ? '#10B981'
            : '#F1F5F9';
        return (
          <CadPartMesh
            key={`sp-${modelUrl}-${p.name}-${idx}`}
            geometry={p.geometry}
            color={col}
            opacity={key === 'p06' ? 0.5 : 0.88}
            edgeColor="#64748B"
          />
        );
      })}
      <HelicalSpring3D start={[4.68, 1.6, -1.85]} end={[winCenterX - 0.85, 1.6, -1.85]} color="#059669" />
      <HelicalSpring3D
        start={[winCenterX + 0.85, 1.6, -1.85]}
        end={[4.6 + widthM - 0.08, 1.6, -1.85]}
        color="#059669"
      />
    </group>
  );
};

interface SemanticSpring3DStageProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const SemanticSpring3DStage: React.FC<SemanticSpring3DStageProps> = ({
  activeStep,
}) => {
  const [viewMode, setViewMode] = useState<'graph' | 'spring'>('graph');
  const [pulseOn, setPulseOn] = useState(true);
  const expanded = activeStep % 2 === 0;

  return (
    <div className="w-full h-full studio-3d-stage relative overflow-hidden flex flex-col justify-between">
      {/* Top Minimalist Header Bar */}
      <div className="px-4 pt-3.5 pb-1 z-20 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2">
          <span className="px-3.5 py-1.5 rounded-xl bg-[#513F9D] text-white text-[15.5px] font-black shadow-xs whitespace-nowrap">
            抽象语义关联图网络
          </span>
          {viewMode === 'graph' && (
            <button
              onClick={() => setPulseOn((v) => !v)}
              className="px-3 py-1.5 rounded-xl bg-white border border-slate-200 text-slate-700 text-[14px] font-extrabold cursor-pointer hover:bg-slate-50 whitespace-nowrap"
            >
              {pulseOn ? '传播脉冲：开' : '传播脉冲：静'}
            </button>
          )}
        </div>

        <button
          onClick={() => setViewMode((m) => (m === 'graph' ? 'spring' : 'graph'))}
          className="px-3 py-1.5 rounded-xl bg-white/95 hover:bg-white border border-purple-200 text-[#513F9D] text-[14.5px] font-black shadow-sm flex items-center gap-1.5 cursor-pointer whitespace-nowrap"
        >
          {viewMode === 'graph' ? (
            <>
              <Box className="w-4 h-4" />
              3D 弹簧示意
            </>
          ) : (
            <>
              <Share2 className="w-4 h-4" />
              抽象图网络
            </>
          )}
        </button>
      </div>

      {/* Center Single Spacious Schematic */}
      <div className="flex-1 w-full min-h-0">
        {viewMode === 'graph' ? (
          <AbstractSemanticGraphSchematic activePulse={pulseOn} />
        ) : (
          <div className="w-full h-full px-3 py-1">
            <div className="w-full h-full rounded-2xl overflow-hidden border border-slate-200">
              <CadStudioCanvas
                cameraPosition={[7.6, 4.5, 8.6]}
                target={[7.6, 1.32, -0.2]}
                fov={42}
                gridY={-0.14}
              >
                <SpringMetaphorBackupScene expanded={expanded} />
              </CadStudioCanvas>
            </div>
          </div>
        )}
      </div>

      {/* Clean 3-Item Edge Legend Strip at Bottom (Guaranteed Single-Line) */}
      <div className="px-4 pb-3.5 pt-1 z-20 flex items-center justify-center gap-2 shrink-0">
        <span className="px-3 py-1.5 rounded-xl bg-white border border-sky-200 shadow-2xs text-[14px] font-black text-[#0369A1] flex items-center gap-1.5 whitespace-nowrap">
          <span className="w-4 h-1.5 rounded-full bg-[#0284C7] inline-block" />
          粗实边：强耦合联动
        </span>
        <span className="px-3 py-1.5 rounded-xl bg-white border border-purple-200 shadow-2xs text-[14px] font-black text-[#513F9D] flex items-center gap-1.5 whitespace-nowrap">
          <span className="w-3.5 h-3.5 rounded-full border-2 border-[#0284C7] inline-block" />
          自环：自身保形
        </span>
        <span className="px-3 py-1.5 rounded-xl bg-white border border-slate-200 shadow-2xs text-[14px] font-black text-slate-500 flex items-center gap-1.5 whitespace-nowrap">
          <span className="w-4 border-t-2 border-dashed border-slate-400 inline-block" />
          虚线边：解耦不联动
        </span>
      </div>
    </div>
  );
};
