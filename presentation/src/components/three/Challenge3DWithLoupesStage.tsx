import React, { useState, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { Layers, Eye } from 'lucide-react';
import { CadStudioCanvas, CadPartMesh, useExtractedGlbParts } from './CadStudioCanvas';
import { HackathonChallengesVisual } from '../diagrams/HackathonChallengesVisual';

// Clean 3D Scene Using Pure Part Colors Only (Zero Circles!)
const LlmGeometryBottleneck3D: React.FC<{ focus: number }> = ({ focus }) => {
  const roomParts = useExtractedGlbParts('/models/room_main.glb');
  const rocketParts = useExtractedGlbParts('/models/rocket_launchpad_docked.glb');
  const rocketRef = useRef<THREE.Group>(null);

  const doorPart = roomParts.find((p) => p.name.startsWith('p12'));
  const chairPart = roomParts.find((p) => p.name.startsWith('p15'));
  const sortedRocket = [...rocketParts].sort((a, b) => b.center[1] - a.center[1]);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (rocketRef.current) {
      rocketRef.current.position.set(0.32 * Math.cos(t * 1.2), 0.75, 0.24 * Math.sin(t * 1.2));
      rocketRef.current.rotation.y = THREE.MathUtils.degToRad(-38 + Math.sin(t * 1.5) * 16);
    }
  });

  if (focus === 1 && sortedRocket.length >= 2) {
    const rocketPart = sortedRocket[0];
    const padPart = sortedRocket[1];
    return (
      <group>
        <CadPartMesh geometry={padPart.geometry} color="#CBD5E1" edgeColor="#334155" opacity={0.96} />
        <group ref={rocketRef}>
          <CadPartMesh geometry={rocketPart.geometry} color="#7C3AED" edgeColor="#2E1065" opacity={0.95} />
        </group>
      </group>
    );
  }

  return (
    <group
      position={[7.0, 0, 0]}
      rotation={[0, focus === 0 ? THREE.MathUtils.degToRad(8) : 0, 0]}
    >
      <group position={[-7.0, 0, 0]}>
        {roomParts.map((p) => {
          const key = p.name.slice(0, 3);
          const isWall = key === 'p05' || key === 'p06' || key === 'p08';
          const isWin = key === 'p01' || key === 'p14';
          const isPic = key === 'p07' || key === 'p10';
          const isDoor = key === 'p12' || key === 'p02';
          const isChair = key === 'p15';

          let color = isWall ? '#F1F5F9' : '#CBD5E1';
          let opacity = isWall ? 0.52 : 0.95;
          let edge = '#475569';

          if (focus === 0) {
            if (isWin) {
              color = '#0284C7';
              edge = '#0C4A6E';
            } else if (isPic) {
              color = '#EA580C';
              edge = '#7C2D12';
            }
          } else if (focus === 2) {
            if (isDoor) {
              color = '#7C3AED';
              edge = '#2E1065';
            } else if (isChair) {
              color = '#EF4444';
              edge = '#7F1D1D';
            } else if (isWin) {
              color = '#0284C7';
            }
          } else if (focus === 3) {
            if (isDoor) {
              color = '#7C3AED';
              edge = '#2E1065';
            } else if (isChair) {
              color = '#F59E0B';
              edge = '#78350F';
            }
          }

          return (
            <CadPartMesh
              key={p.name}
              geometry={p.geometry}
              color={color}
              opacity={opacity}
              edgeColor={edge}
            />
          );
        })}

        {focus === 2 && doorPart && (
          <mesh
            position={[doorPart.box.min.x + 0.05, 0.03, doorPart.box.max.z]}
            rotation={[-Math.PI / 2, 0, 0]}
          >
            <circleGeometry args={[1.05, 36, 0, Math.PI / 2]} />
            <meshBasicMaterial color="#EF4444" transparent opacity={0.38} side={THREE.DoubleSide} />
          </mesh>
        )}

        {focus === 3 && doorPart && chairPart && (
          <mesh
            position={[
              0.5 * (doorPart.center[0] + chairPart.center[0]),
              0.5,
              0.5 * (doorPart.center[2] + chairPart.center[2]),
            ]}
            rotation={[
              0,
              Math.atan2(chairPart.center[0] - doorPart.center[0], chairPart.center[2] - doorPart.center[2]),
              Math.PI / 2,
            ]}
          >
            <cylinderGeometry args={[0.045, 0.045, 1.25, 16]} />
            <meshBasicMaterial color="#E11D48" />
          </mesh>
        )}
      </group>
    </group>
  );
};

// Concrete Visual Mini-Diagram Inside Each 2x2 Card (Zero Empty White Space!)
const CardVisualFill: React.FC<{ idx: number }> = ({ idx }) => {
  if (idx === 0) {
    return (
      <div className="rounded-xl bg-white border-2 border-purple-200/90 p-3 flex items-center justify-between gap-2 shadow-xs">
        <div className="flex items-center gap-2.5 bg-sky-50 border border-sky-200 rounded-lg px-3 py-2 flex-1 justify-center">
          <span className="w-8 h-8 rounded-sm bg-[#0284C7] border-2 border-[#0C4A6E] shrink-0" />
          <div className="leading-tight">
            <div className="text-[19px] font-black text-[#0C4A6E]">薄框 A</div>
            <div className="text-[16px] font-extrabold text-sky-700">真身：窗</div>
          </div>
        </div>
        <span className="text-[28px] font-black text-[#7030A0] px-1">≈</span>
        <div className="flex items-center gap-2.5 bg-orange-50 border border-orange-200 rounded-lg px-3 py-2 flex-1 justify-center">
          <span className="w-8 h-8 rounded-sm bg-[#EA580C] border-2 border-[#7C2D12] shrink-0" />
          <div className="leading-tight">
            <div className="text-[19px] font-black text-[#7C2D12]">薄框 B</div>
            <div className="text-[16px] font-extrabold text-orange-700">真身：画</div>
          </div>
        </div>
      </div>
    );
  }

  if (idx === 1) {
    return (
      <div className="rounded-xl bg-white border-2 border-blue-200/90 p-3 flex items-center justify-between gap-3 shadow-xs">
        <div className="bg-blue-50 border border-blue-200 rounded-lg px-2.5 py-1.5 text-center flex-1">
          <div className="text-[15px] font-extrabold text-slate-600">盲配组合规模</div>
          <div className="text-[29px] font-black text-[#225CAF] leading-tight font-mono-num whitespace-nowrap">
            40,320
          </div>
        </div>
        <div className="bg-rose-50 border border-rose-200 rounded-lg px-2.5 py-1.5 text-center flex-1">
          <div className="text-[15px] font-extrabold text-rose-700">角度容差极限</div>
          <div className="text-[27px] font-black text-rose-600 leading-tight whitespace-nowrap">
            0.5° 卡死
          </div>
        </div>
      </div>
    );
  }

  if (idx === 2) {
    return (
      <div className="rounded-xl bg-white border-2 border-amber-200/90 p-3 flex items-center justify-between gap-2 shadow-xs">
        <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2.5 flex-1 justify-center">
          <span className="w-8 h-8 rounded-full border-4 border-emerald-600 bg-white inline-block shrink-0" />
          <span className="text-[19px] font-black text-slate-800">正圆窗</span>
        </div>
        <span className="text-[22px] font-black text-amber-600">硬拉 ➔</span>
        <div className="flex items-center gap-2 bg-rose-50 border border-rose-300 rounded-lg px-3 py-2.5 flex-1 justify-center">
          <span className="w-10 h-6 rounded-full border-4 border-rose-600 border-dashed bg-rose-100 inline-block shrink-0" />
          <span className="text-[19px] font-black text-rose-800">破面 ✗</span>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-xl bg-white border-2 border-rose-200/90 p-3 flex items-center justify-between gap-3 shadow-xs">
      <div className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-center flex-1">
        <div className="text-[15.5px] font-extrabold text-slate-600">单次直出</div>
        <div className="text-[24px] font-black text-slate-800 leading-tight mt-0.5">无自检</div>
      </div>
      <span className="text-[22px] font-black text-rose-600">➔</span>
      <div className="bg-rose-50 border border-rose-300 rounded-lg px-3 py-2 text-center flex-1">
        <div className="text-[15.5px] font-extrabold text-rose-800">隐藏缺陷</div>
        <div className="text-[24px] font-black text-rose-600 leading-tight mt-0.5">直接流出 ✗</div>
      </div>
    </div>
  );
};

const LLM_DIFFICULTIES = [
  {
    idx: 0,
    num: '01',
    title: '看不懂结构',
    subTag: '无名坐标 · 同形难辨',
    headerGrad: 'from-[#7030A0] via-[#5B21B6] to-[#4C1D95]',
    bodyBg: 'bg-[#F6F4FC]',
    ring: 'ring-[#7030A0]',
    footerPill: 'bg-[#513F9D] text-white',
    desc: '无图层命名 · 轴向混乱；同形窗画难辨',
    consequence: '痛点：丢掉人工标签即瘫痪',
    example: '左图：蓝色窗户与橙色画框尺寸相近，无名时难区分',
  },
  {
    idx: 1,
    num: '02',
    title: '算不准毫米',
    subTag: '概率文字难算连续几何',
    headerGrad: 'from-[#225CAF] via-[#0284C7] to-[#0369A1]',
    bodyBg: 'bg-[#F2F7FD]',
    ring: 'ring-[#225CAF]',
    footerPill: 'bg-[#225CAF] text-white',
    desc: '心算三维旋转易偏 · 二维图受透视遮挡',
    consequence: '痛点：差 1 毫米即穿模卡死',
    example: '左图：异形插销与底座仅留 4.0mm 间隙，偏 0.5° 即卡死',
  },
  {
    idx: 2,
    num: '03',
    title: '改不动模型',
    subTag: '三维空间牵一发动全身',
    headerGrad: 'from-[#D97706] via-[#EA580C] to-[#C2410C]',
    bodyBg: 'bg-[#FFF9F2]',
    ring: 'ring-amber-600',
    footerPill: 'bg-[#C2410C] text-white',
    desc: '挪椅须避开门弧线 · 硬拽顶点必拉裂墙面',
    consequence: '痛点：局部硬改必撞门破面',
    example: '左图：推门中途撞上红椅；直接缩放会把圆窗拉成椭圆',
  },
  {
    idx: 3,
    num: '04',
    title: '缺闭环校验',
    subTag: '改完无自检 · 错位难察觉',
    headerGrad: 'from-[#E11D48] via-[#BE123C] to-[#9F1239]',
    bodyBg: 'bg-[#FFF4F6]',
    ring: 'ring-rose-600',
    footerPill: 'bg-[#BE123C] text-white',
    desc: '缺乏自动几何体检 · 干涉破洞无法自纠',
    consequence: '痛点：改完对错缺乏确定性保障',
    example: '左图：未做空间距离与表面闭合复核，隐患直接带入下游',
  },
];

interface Challenge3DWithLoupesStageProps {
  activeStep: number;
  onSelectStep: (s: number) => void;
}

export const Challenge3DWithLoupesStage: React.FC<Challenge3DWithLoupesStageProps> = ({
  activeStep,
  onSelectStep,
}) => {
  const [showBackup2D, setShowBackup2D] = useState(false);
  const focus = activeStep % 4;

  if (showBackup2D) {
    return (
      <div className="w-full h-full relative flex flex-col min-h-0">
        <div className="absolute top-2 right-2 z-30">
          <button
            onClick={() => setShowBackup2D(false)}
            className="px-3.5 py-1.5 rounded-xl bg-[#513F9D] text-white text-[16px] font-extrabold shadow-md flex items-center gap-1.5 cursor-pointer"
          >
            <Eye className="w-4 h-4" />
            切回「3D 模型 + 四大难点」主视图
          </button>
        </div>
        <div className="w-full flex-1 min-h-0">
          <HackathonChallengesVisual activeStep={activeStep} onSelectStep={onSelectStep} />
        </div>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-12 gap-6 h-full min-h-0">
      {/* LEFT 5 COLS: CLEAN PURE-COLOR 3D VIEWPORT */}
      <div className="col-span-5 studio-3d-stage relative overflow-hidden flex flex-col">
        <div className="absolute top-4 left-4 right-4 z-20 flex items-center justify-between gap-2">
          <span className="px-4 py-1.5 rounded-xl bg-white/95 border border-slate-200 shadow-sm text-[17.5px] font-black text-[#513F9D] truncate">
            {focus === 0 && '三维场景 ①：无名网格中窗与画同形'}
            {focus === 1 && '三维场景 ②：异形销孔 4.0mm 装配'}
            {focus === 2 && '三维场景 ③：推门中途撞椅与改窗'}
            {focus === 3 && '三维场景 ④：改后缺乏闭环空间校验'}
          </span>

          <button
            onClick={() => setShowBackup2D(true)}
            className="px-3 py-1.5 rounded-xl bg-white/92 hover:bg-white border border-slate-300 text-slate-600 text-[15px] font-bold shadow-xs flex items-center gap-1.5 cursor-pointer shrink-0"
          >
            <Layers className="w-4 h-4" />
            备用 2D
          </button>
        </div>

        <div className="absolute bottom-4 left-4 right-4 z-20 flex justify-center pointer-events-none">
          <div className="bg-slate-900/90 backdrop-blur-md text-white px-4 py-2.5 rounded-2xl shadow-lg text-[16.5px] font-bold text-center">
            {LLM_DIFFICULTIES[focus].example}
          </div>
        </div>

        <div className="flex-1 w-full min-h-0">
          {focus === 1 ? (
            <CadStudioCanvas
              key="rocket-bottleneck"
              cameraPosition={[4.2, 3.5, 4.4]}
              target={[0.05, 1.55, 0]}
              fov={38}
              gridY={0}
            >
              <LlmGeometryBottleneck3D focus={focus} />
            </CadStudioCanvas>
          ) : (
            <CadStudioCanvas
              key="room-bottleneck"
              cameraPosition={[10.4, 5.8, 6.2]}
              target={[7.35, 1.35, -0.25]}
              fov={42}
              gridY={-0.14}
              autoRotate
            >
              <LlmGeometryBottleneck3D focus={focus} />
            </CadStudioCanvas>
          )}
        </div>
      </div>

      {/* RIGHT 7 COLS: AUTHENTIC 参考4.pptx 2x2 FULL-BLEED HEADER BENTO GRID (ZERO EMPTY WHITESPACE!) */}
      <div className="col-span-7 grid grid-cols-2 grid-rows-2 gap-4 h-full min-h-0">
        {LLM_DIFFICULTIES.map((d) => {
          const active = focus === d.idx;
          return (
            <div
              key={d.title}
              onClick={() => onSelectStep(d.idx)}
              className={`rounded-2xl overflow-hidden border-2 flex flex-col justify-between cursor-pointer transition-all min-h-0 ${
                d.bodyBg
              } ${
                active
                  ? `border-transparent ring-4 ${d.ring} shadow-2xl scale-[1.01]`
                  : 'border-slate-200/90 shadow-md hover:shadow-lg'
              }`}
            >
              {/* Full-Bleed 参考4 Colored Ribbon Header With Giant 36px Title + 48px Number */}
              <div
                className={`bg-gradient-to-r ${d.headerGrad} px-5 py-3.5 text-white flex items-center justify-between shrink-0 relative overflow-hidden`}
              >
                <div>
                  <div className="text-[35px] font-black tracking-tight leading-none">
                    {d.title}
                  </div>
                  <div className="text-[18px] font-extrabold text-white/90 mt-1.5">
                    {d.subTag}
                  </div>
                </div>

                <span className="font-mono-num text-[48px] font-black text-white/35 leading-none select-none">
                  {d.num}
                </span>
              </div>

              {/* Card Body Filled With Visual Mini-Diagram + Crisp Large 21.5px Phrase */}
              <div className="p-4 flex-1 flex flex-col justify-between gap-2 min-h-0">
                <CardVisualFill idx={d.idx} />

                <div className="text-[21px] font-black text-slate-900 text-center tracking-tight">
                  {d.desc}
                </div>

                <div
                  className={`px-3.5 py-2 rounded-xl text-[19px] font-black text-center tracking-wide shrink-0 ${d.footerPill}`}
                >
                  {d.consequence}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
