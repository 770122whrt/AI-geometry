import React from 'react';
import { motion } from 'framer-motion';
import { PlayCircle, Presentation } from 'lucide-react';
import { useDeckMeta } from '../config/deckMeta';
import { SlideShell } from '../components/layout/SlideShell';
import { Challenge3DWithLoupesStage } from '../components/three/Challenge3DWithLoupesStage';
import { RouteComparison3DStage } from '../components/three/RouteComparison3DStage';
import { assetUrl } from '../utils/assetUrl';

export interface CommonSlideProps {
  slideIndex: number;
  totalSlides: number;
  step: number;
  onStepSelect: (s: number) => void;
  onPrevSlide: () => void;
  onNextSlide: () => void;
  onOpenOverview: () => void;
  onOpenAppendix: () => void;
}

// ============================================================================
// P01 · Clean 2025清华PPT Cover
// ============================================================================

export const Slide01Cover: React.FC<CommonSlideProps> = ({ onNextSlide }) => {
  const { meta, setEditorOpen } = useDeckMeta();

  return (
    <div
      onClick={onNextSlide}
      className="w-[1600px] h-[900px] relative overflow-hidden bg-[#F7F6FB] select-none shadow-2xl cursor-pointer"
    >
      <img
        src={assetUrl('/brand/cover_gate_wave.jpg')}
        alt="Tsinghua Gate Background"
        className="absolute inset-0 w-full h-full object-cover object-bottom pointer-events-none"
      />

      <div className="absolute top-10 right-14 z-10 pointer-events-none">
        <img
          src={assetUrl('/brand/tsinghua_emblem_purple.png')}
          alt="清华大学"
          className="h-24 w-auto object-contain"
          style={{ clipPath: 'inset(18% 10% 18% 31%)' }}
        />
      </div>

      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="relative z-10 px-20 pt-14 max-w-[1380px]"
      >
        <h1
          onClick={(e) => {
            e.stopPropagation();
            setEditorOpen(true);
          }}
          className="font-black tracking-tight text-[#6A2C9B] leading-[1.16]"
        >
          <span className="block text-[68px]">AI-Geometry</span>
          <span className="block text-[48px] mt-2 whitespace-nowrap">
            可验证的三维空间理解与精确几何编辑
          </span>
        </h1>

        <p className="mt-4 text-[27px] font-bold text-[#4E3B7A] tracking-wide">
          {meta.subTitle}
        </p>

        <div
          onClick={(e) => {
            e.stopPropagation();
            setEditorOpen(true);
          }}
          className="mt-8 inline-block rounded-2xl bg-white/82 backdrop-blur-xs border border-purple-200/70 px-6 py-4 space-y-2 text-[#6A2C9B] shadow-xs"
        >
          <div className="text-[29px] font-extrabold tracking-wide">{meta.affiliation}</div>
          <div className="text-[25px] font-bold tracking-wide text-[#5B2D8B]">
            汇报人：{meta.presenter}
            <span className="mx-5 opacity-40">|</span>
            {meta.dateText}
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center gap-4">
          <button
            onClick={(e) => {
              e.stopPropagation();
              onNextSlide();
            }}
            className="inline-flex items-center gap-2.5 px-6 py-3 rounded-2xl bg-[#6A2C9B] hover:bg-[#572085] text-white text-[21px] font-black shadow-lg transition-all cursor-pointer"
          >
            <Presentation className="w-6 h-6" />
            <span>浏览 13 页 3D 交互幻灯片</span>
          </button>

          <button
            onClick={(e) => {
              e.stopPropagation();
              window.location.hash = '#video?mode=full&theme=light-tsinghua';
            }}
            className="inline-flex items-center gap-2.5 px-6 py-3 rounded-2xl bg-white/92 hover:bg-white text-[#1E3A8A] border-2 border-[#2563EB] text-[21px] font-black shadow-md transition-all cursor-pointer"
          >
            <PlayCircle className="w-6 h-6 text-[#2563EB]" />
            <span>进入「10 题全量动态 3D 演算台」</span>
          </button>
        </div>
      </motion.div>
    </div>
  );
};

// ============================================================================
// P02 · Real 3D Anonymous Mesh + 3 Local Geometry Loupes (2D Kept as Backup!)
// ============================================================================

export const Slide02ProblemTension: React.FC<CommonSlideProps> = (props) => {
  return (
    <SlideShell
      {...props}
      sectionNum="01"
      title="核心挑战：大模型为何难控三维几何？"
      maxSteps={4}
      takeaway="四大核心难点：看不懂无名结构 · 算不准毫米角度 · 改局部易撞门破面 · 缺闭环难保交付质量。"
    >
      <Challenge3DWithLoupesStage activeStep={props.step} onSelectStep={props.onStepSelect} />
    </SlideShell>
  );
};

// ============================================================================
// P03 · Live 3D 1.2m Narrow-Room Route Comparison + Synchronized Local Loupe
// ============================================================================

export const Slide03WhyExistingFail: React.FC<CommonSlideProps> = (props) => {
  return (
    <SlideShell
      {...props}
      sectionNum="01"
      title="路线对比：窄房间「挪椅避门」三种技术路线"
      maxSteps={3}
      takeaway="纯大模型单凭看图估坐标易穿模；固定规则脚本换房型即越界；AI 规划结合几何引擎才能自适应求解。"
    >
      <RouteComparison3DStage activeStep={props.step} onSelectStep={props.onStepSelect} />
    </SlideShell>
  );
};
