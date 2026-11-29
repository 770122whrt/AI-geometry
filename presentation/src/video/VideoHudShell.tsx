import React from 'react';
import { VideoThemeTokens } from './videoTheme';
import { ResolvedFrameState } from './timelineConfig';
import { Cpu, CheckCircle2, Eye, ShieldCheck, Terminal, Sparkles } from 'lucide-react';

interface VideoHudShellProps {
  theme: VideoThemeTokens;
  state: ResolvedFrameState;
  onSelectTask?: (taskNum: number) => void;
  children: React.ReactNode;
}

export const VideoHudShell: React.FC<VideoHudShellProps> = ({
  theme,
  state,
  onSelectTask,
  children,
}) => {
  const { chapter, localProgress, activeSubtitle, currentTaskNum } = state;
  const isDark = theme.id === 'dark-hud';

  const steps = chapter.toolSteps;
  const visibleStepCount = Math.max(
    1,
    Math.min(steps.length, Math.floor((localProgress / 0.72) * steps.length) + 1)
  );
  const activeBulletIdx = Math.min(
    chapter.llmCognitiveBullets.length - 1,
    Math.floor(localProgress * chapter.llmCognitiveBullets.length)
  );

  return (
    <div
      style={{
        width: 1920,
        height: 1080,
        backgroundColor: theme.canvasBg,
        backgroundImage: theme.canvasGridCss,
        color: theme.textPrimary,
      }}
      className="relative overflow-hidden flex flex-col justify-between select-none font-sans"
    >
      {/* =====================================================================
          1. ULTRA-CLEAR TOP HEADER BAR (90px)
      ===================================================================== */}
      <header
        style={{
          height: 90,
          background: theme.topBarBg,
          borderBottom: `2px solid ${theme.topBarBorder}`,
          color: theme.topBarText,
        }}
        className="px-8 flex items-center justify-between gap-4 shrink-0 z-20 shadow-md"
      >
        <div className="flex items-center gap-3.5 min-w-0">
          <div
            onClick={() => onSelectTask?.(0)}
            style={{
              background: isDark
                ? 'linear-gradient(135deg, #0284C7 0%, #7C3AED 100%)'
                : 'rgba(255,255,255,0.22)',
            }}
            className={`px-4 py-1.5 rounded-xl font-black text-[26px] tracking-tight text-white border border-white/35 flex items-center gap-2 shrink-0 ${
              onSelectTask ? 'cursor-pointer hover:bg-white/30 transition-colors' : ''
            }`}
          >
            <Sparkles className="w-6 h-6" />
            AI-Geometry
          </div>

          <span
            style={{
              backgroundColor: 'rgba(255,255,255,0.24)',
              borderColor: 'rgba(255,255,255,0.5)',
              color: '#FFFFFF',
            }}
            className="px-3.5 py-1 rounded-xl border text-[22px] font-black tracking-wide whitespace-nowrap shrink-0"
          >
            {chapter.badge}
          </span>

          <h1 className="text-[36px] font-black tracking-tight text-white truncate">
            {chapter.title}
          </h1>
        </div>

        {/* 10-Task Live Status Pill Matrix (18.5px Bold!) */}
        <div className="flex items-center gap-1.5 shrink-0">
          {Array.from({ length: 10 }, (_, idx) => {
            const tNum = idx + 1;
            const isDone =
              chapter.sceneKind === 'outro' || (currentTaskNum > 0 && tNum < currentTaskNum);
            const isActive = currentTaskNum === tNum;
            const label = `T${String(tNum).padStart(2, '0')}`;

            return (
              <div
                key={label}
                onClick={() => onSelectTask?.(tNum)}
                style={{
                  background: isActive
                    ? theme.chipActiveBg
                    : isDone
                    ? theme.chipDoneBg
                    : theme.chipPendingBg,
                  color: isActive
                    ? theme.chipActiveText
                    : isDone
                    ? theme.chipDoneText
                    : theme.chipPendingText,
                  border: isActive
                    ? '3px solid #FDE047'
                    : isDone
                    ? '1.5px solid rgba(255, 255, 255, 0.65)'
                    : '1px solid rgba(255, 255, 255, 0.28)',
                  boxShadow: isActive ? '0 0 16px rgba(255, 255, 255, 0.5)' : 'none',
                }}
                className={`px-2.5 py-1.5 rounded-xl text-[18px] font-black font-mono flex items-center gap-0.5 ${
                  onSelectTask ? 'cursor-pointer hover:brightness-110 transition-all' : ''
                }`}
              >
                <span>{label}</span>
                {isDone && <span>✓</span>}
              </div>
            );
          })}
        </div>
      </header>

      {/* =====================================================================
          2. 50% / 50% BALANCED DUAL STAGE FOR MAXIMUM FONT CLARITY!
      ===================================================================== */}
      <main
        style={{ gridTemplateColumns: '1.04fr 1fr' }}
        className="flex-1 px-7 py-4 grid gap-5 min-h-0"
      >
        {/* LEFT STAGE: Live 3D WebGL Viewport */}
        <div
          style={{
            backgroundColor: theme.threeBg,
            borderColor: '#94A3B8',
          }}
          className="rounded-2xl border-2 relative overflow-hidden shadow-xl flex flex-col min-h-0"
        >
          {children}
        </div>

        {/* RIGHT STAGE: Ultra-Large, High-Contrast 25px-32px HUD (~915px Wide!) */}
        <div className="flex flex-col justify-between gap-3.5 min-h-0">
          {/* CARD A: LLM Cognitive Strategy (25.5px Pure Black Ink!) */}
          <div
            style={{
              backgroundColor: '#FFFFFF',
              borderColor: '#CBD5E1',
            }}
            className="rounded-2xl border-2 overflow-hidden shadow-md shrink-0"
          >
            <div
              style={{ background: theme.cardHeaderGrad1 }}
              className="px-5 py-3 text-white flex items-center justify-between gap-3"
            >
              <div className="flex items-center gap-2.5 text-[27px] font-black min-w-0">
                <Cpu className="w-6 h-6 shrink-0" />
                <span className="truncate">{chapter.llmRoleTitle}</span>
              </div>
              <span className="px-3 py-1 rounded-lg bg-white/22 text-[18px] font-black font-mono whitespace-nowrap shrink-0">
                deepseek-chat
              </span>
            </div>

            <div className="p-3.5 space-y-2.5">
              {chapter.llmCognitiveBullets.map((b, idx) => {
                const highlighted = idx === activeBulletIdx;
                return (
                  <div
                    key={idx}
                    style={{
                      backgroundColor: highlighted ? '#F3E8FF' : '#F8FAFC',
                      borderColor: highlighted ? '#7030A0' : '#CBD5E1',
                    }}
                    className="rounded-xl border-2 px-4 py-2.5 flex items-center gap-3"
                  >
                    <span className="font-black text-[24px] text-[#7030A0] shrink-0">▸</span>
                    <span className="text-[25px] font-black text-[#0F172A] leading-tight whitespace-nowrap truncate">
                      {b}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* CARD B: Human-Readable Giant 24px Live Tool Stream (No Blurry Raw Kwargs!) */}
          <div
            style={{
              backgroundColor: '#FFFFFF',
              borderColor: '#CBD5E1',
            }}
            className="rounded-2xl border-2 overflow-hidden shadow-md flex-1 flex flex-col justify-between min-h-0"
          >
            <div
              style={{ background: theme.cardHeaderGrad2 }}
              className="px-5 py-3 text-white flex items-center justify-between shrink-0"
            >
              <div className="flex items-center gap-2.5 text-[27px] font-black">
                <Terminal className="w-6 h-6" />
                <span>LLM 算子编排与内核返回</span>
              </div>
              <span className="px-3.5 py-1 rounded-lg bg-white/22 text-[19px] font-black whitespace-nowrap">
                {chapter.statsBadge}
              </span>
            </div>

            <div className="p-3.5 flex-1 flex flex-col justify-between gap-2.5 min-h-0">
              {steps.map((s, idx) => {
                const isRevealed = idx < visibleStepCount;
                const isLatest = idx === visibleStepCount - 1;
                return (
                  <div
                    key={`${s.tool}-${idx}`}
                    style={{
                      opacity: isRevealed ? 1 : 0.35,
                      backgroundColor: isLatest ? '#EFF6FF' : '#F8FAFC',
                      borderColor: isLatest ? '#0284C7' : '#CBD5E1',
                    }}
                    className="rounded-xl border-2 p-2 flex items-stretch gap-2.5 flex-1 min-h-0"
                  >
                    <div className="w-[264px] shrink-0 rounded-lg bg-[#E0F2FE] border border-sky-300 px-2.5 flex items-center justify-center text-[19px] font-black font-mono text-[#0369A1] whitespace-nowrap">
                      {s.tool}
                    </div>
                    <div className="flex-1 rounded-lg bg-white border border-slate-200 px-3.5 flex items-center justify-between gap-2 min-w-0">
                      <span className="text-[23.5px] font-black text-[#0F172A] whitespace-nowrap truncate">
                        {s.action}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-md bg-emerald-100 text-emerald-800 text-[17px] font-black font-mono shrink-0">
                        {s.cite} ✓
                      </span>
                    </div>
                  </div>
                );
              })}

              {/* VLM + Provenance Verification Bar (22.5px Pure High Contrast!) */}
              <div className="rounded-xl border-2 border-emerald-400 bg-[#ECFDF5] px-4 py-2 flex items-center justify-between shrink-0">
                <div className="flex items-center gap-2">
                  <Eye className="w-6 h-6 text-emerald-700 shrink-0" />
                  <span className="text-[22px] font-black text-[#064E3B] whitespace-nowrap">
                    {chapter.visionBadge}
                  </span>
                </div>
                <ShieldCheck className="w-6 h-6 text-emerald-700 shrink-0" />
              </div>
            </div>
          </div>

          {/* CARD C: Giant 31px Acceptance KPIs */}
          <div className="grid grid-cols-2 gap-3.5 shrink-0">
            <div className="rounded-2xl border-2 border-sky-300 bg-white px-5 py-3 shadow-md">
              <div className="text-[20.5px] font-black text-[#334155]">
                {chapter.kpiLeftLabel}
              </div>
              <div className="text-[30px] font-black tracking-tight text-[#0369A1] mt-0.5 whitespace-nowrap truncate">
                {chapter.kpiLeftValue}
              </div>
            </div>

            <div className="rounded-2xl border-2 border-emerald-500 bg-[#ECFDF5] px-5 py-3 shadow-md">
              <div className="text-[20.5px] font-black text-[#065F46] flex items-center justify-between">
                <span>{chapter.kpiRightLabel}</span>
                <CheckCircle2 className="w-6 h-6 text-emerald-600" />
              </div>
              <div className="text-[30px] font-black tracking-tight text-[#047857] mt-0.5 whitespace-nowrap truncate">
                {chapter.kpiRightValue}
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* =====================================================================
          3. GIANT 40px ULTRA-CONTRAST CHINESE SUBTITLE BAR (92px)
      ===================================================================== */}
      <footer className="px-7 pb-4 shrink-0 z-20">
        <div
          style={{
            height: 86,
            backgroundColor: '#F3EFFC',
            borderColor: '#7030A0',
            color: '#1E1B4B',
          }}
          className="rounded-2xl border-[3px] px-8 flex items-center justify-center gap-4 shadow-lg"
        >
          <span className="w-4 h-9 rounded-full bg-[#7030A0] shrink-0" />
          <div className="text-[39px] font-black tracking-wide text-center text-[#1E1B4B] whitespace-nowrap truncate">
            {activeSubtitle}
          </div>
        </div>
      </footer>
    </div>
  );
};
