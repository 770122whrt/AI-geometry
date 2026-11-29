import React from 'react';
import { motion } from 'framer-motion';
import { LayoutGrid, BookOpen, ChevronLeft, ChevronRight, PlayCircle } from 'lucide-react';
import { useDeckMeta } from '../../config/deckMeta';
import { assetUrl } from '../../utils/assetUrl';

interface SlideShellProps {
  sectionNum: string;
  sectionLabel?: string;
  title: string;
  subtitle?: string;
  slideIndex: number;
  totalSlides: number;
  step: number;
  maxSteps: number;
  stepLabels?: string[];
  onStepSelect: (step: number) => void;
  onPrevSlide: () => void;
  onNextSlide: () => void;
  onOpenOverview: () => void;
  onOpenAppendix: () => void;
  takeaway: React.ReactNode;
  badgeTag?: string;
  children: React.ReactNode;
}

export const SlideShell: React.FC<SlideShellProps> = ({
  sectionNum,
  title,
  slideIndex,
  totalSlides,
  step,
  maxSteps,
  stepLabels,
  onStepSelect,
  onPrevSlide,
  onNextSlide,
  onOpenOverview,
  onOpenAppendix,
  takeaway,
  children,
}) => {
  const { meta } = useDeckMeta();
  const progressPct = ((slideIndex + 1) / totalSlides) * 100;

  return (
    <div className="w-[1600px] h-[900px] slide-canvas-grid flex flex-col justify-between overflow-hidden select-none relative shadow-2xl">
      {/* Bold, Clean 参考4 Header Bar (40px Giant Short Title Per pptx-template-studio >=24pt Rule!) */}
      <header className="h-[88px] ref4-header-gradient px-9 flex items-center justify-between gap-6 text-white shrink-0 relative z-20 shadow-md">
        <div className="flex items-center gap-4 min-w-0 flex-1">
          <span className="text-[32px] font-black tracking-tight bg-white/20 border border-white/35 rounded-xl px-4 py-1.5 leading-none shrink-0">
            {sectionNum}
          </span>
          <h1 className="text-[38px] font-black tracking-tight text-white truncate">
            {title}
          </h1>
        </div>

        <div className="flex items-center gap-4 shrink-0">
          {meta.brandBadgeMode !== 'minimal' && (
            <img
              src={assetUrl('/brand/tsinghua_sigs_white.png')}
              alt="清华大学深圳国际研究生院"
              className="h-10 w-auto object-contain opacity-95"
            />
          )}

          <div className="flex items-center gap-1.5 border-l border-white/20 pl-3">
            <button
              onClick={() => {
                window.location.hash = '#video?mode=full&theme=light-tsinghua';
              }}
              title="切换至 10 题全量动态 3D 演算台 (V)"
              className="px-3 py-1.5 rounded-xl bg-amber-400/20 hover:bg-amber-400/35 border border-amber-300/60 text-amber-100 hover:text-white text-[16px] font-black flex items-center gap-1.5 transition-colors cursor-pointer"
            >
              <PlayCircle className="w-4 h-4 text-amber-300" />
              <span>10题演算台</span>
            </button>
            <button
              onClick={onOpenOverview}
              title="总览 (G)"
              className="p-2 rounded-xl hover:bg-white/15 text-white/85 hover:text-white transition-colors cursor-pointer"
            >
              <LayoutGrid className="w-5 h-5" />
            </button>
            <button
              onClick={onOpenAppendix}
              title="技术备查 (A)"
              className="p-2 rounded-xl hover:bg-white/15 text-white/85 hover:text-white transition-colors cursor-pointer"
            >
              <BookOpen className="w-5 h-5" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Visual Stage */}
      <main className="flex-1 px-9 py-5 overflow-hidden relative z-10 flex flex-col min-h-0">
        {children}
      </main>

      {/* Bold 参考4 Tinted Bottom Takeaway Banner (25px Crisp Takeaway!) */}
      <footer className="shrink-0 relative z-20">
        <div className="mx-9 mb-3.5 rounded-2xl bg-[#F4F1FD] border-2 border-[#513F9D]/30 shadow-sm px-6 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4 min-w-0">
            <span className="w-3 h-7 rounded-full bg-[#7030A0] shrink-0" />
            <div className="text-[25px] text-[#1E1B4B] font-black truncate">
              {takeaway}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={onPrevSlide}
              className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500 hover:text-[#513F9D] transition-colors cursor-pointer"
            >
              <ChevronLeft className="w-5 h-5" />
            </button>
            <span className="text-[20px] font-extrabold text-[#513F9D] min-w-[68px] text-center">
              {slideIndex + 1} / {totalSlides}
            </span>
            <button
              onClick={onNextSlide}
              className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500 hover:text-[#513F9D] transition-colors cursor-pointer"
            >
              <ChevronRight className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="h-[10px] w-full bg-slate-200 relative overflow-hidden">
          <motion.div
            className="h-full ref4-footer-gradient"
            initial={false}
            animate={{ width: `${progressPct}%` }}
            transition={{ duration: 0.3, ease: 'easeOut' }}
          />
        </div>
      </footer>
    </div>
  );
};
