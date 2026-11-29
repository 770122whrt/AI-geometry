import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { flushSync } from 'react-dom';
import * as THREE from 'three';
import { Play, Pause, RotateCcw, ArrowLeft, SkipBack, SkipForward } from 'lucide-react';
import { VIDEO_THEMES, VideoThemeId } from './videoTheme';
import {
  resolveVideoFrame,
  VIDEO_FPS,
  FULL_VIDEO_CHAPTERS,
  SAMPLE_VIDEO_CHAPTERS,
} from './timelineConfig';
import { VideoHudShell } from './VideoHudShell';
import { Video3DViewport } from './Video3DScenes';

declare global {
  interface Window {
    __setVideoFrame?: (frame: number) => void;
    __videoAssetsReady?: boolean;
    __videoTotalFrames?: number;
  }
}

interface ParsedParams {
  mode: 'sample' | 'full';
  themeId: VideoThemeId;
  initialFrame: number;
  isHeadless: boolean;
}

function parseVideoParams(): ParsedParams {
  const hash = window.location.hash || '';
  const qIdx = hash.indexOf('?');
  const search = qIdx >= 0 ? hash.slice(qIdx + 1) : window.location.search.slice(1);
  const params = new URLSearchParams(search);
  const isHeadless =
    params.get('headless') === '1' ||
    (params.has('frame') && typeof navigator !== 'undefined' && navigator.webdriver === true);

  // Interactive viewer defaults to full 10-task light-tsinghua showcase
  const mode = params.get('mode') === 'sample' ? 'sample' : 'full';
  const themeId: VideoThemeId =
    params.get('theme') === 'dark-hud' ? 'dark-hud' : 'light-tsinghua';
  const initialFrame = parseInt(params.get('frame') || '0', 10) || 0;
  return { mode, themeId, initialFrame, isHeadless };
}

function formatSec(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const mm = Math.floor(s / 60);
  const ss = s % 60;
  return `${String(mm).padStart(2, '0')}:${String(ss).padStart(2, '0')}`;
}

export const VideoStudioApp: React.FC = () => {
  const [{ mode, themeId, initialFrame, isHeadless }] = useState(parseVideoParams);
  const [frame, setFrame] = useState<number>(initialFrame);
  const [playing, setPlaying] = useState<boolean>(!isHeadless);
  const [speed, setSpeed] = useState<number>(1.0);
  const [scale, setScale] = useState<number>(1.0);

  const chapters = mode === 'sample' ? SAMPLE_VIDEO_CHAPTERS : FULL_VIDEO_CHAPTERS;
  const totalSec = useMemo(
    () => chapters.reduce((s, c) => s + c.durationSec, 0),
    [chapters]
  );
  const totalFrames = totalSec * VIDEO_FPS;

  // Chapter start-frame lookup table
  const chapterStarts = useMemo(() => {
    const starts: { id: string; shortLabel: string; startFrame: number; taskNum: number }[] = [];
    let acc = 0;
    for (const ch of chapters) {
      let shortLabel = ch.badge;
      let taskNum = -1;
      if (ch.sceneKind === 'intro') {
        shortLabel = '总览';
        taskNum = 0;
      } else if (ch.sceneKind === 'outro') {
        shortLabel = '泛化收官';
        taskNum = 11;
      } else {
        const m = ch.sceneKind.match(/^t(\d+)$/);
        if (m) {
          taskNum = parseInt(m[1], 10);
          shortLabel = `T${m[1]}`;
        }
      }
      starts.push({
        id: ch.id,
        shortLabel,
        startFrame: Math.round(acc * VIDEO_FPS),
        taskNum,
      });
      acc += ch.durationSec;
    }
    return starts;
  }, [chapters]);

  useEffect(() => {
    window.__videoTotalFrames = totalFrames;
    window.__setVideoFrame = (f: number) => {
      setPlaying(false);
      flushSync(() => {
        setFrame(f);
      });
    };

    let checkTimer: number | undefined;
    const markReady = () => {
      window.__videoAssetsReady = true;
    };
    THREE.DefaultLoadingManager.onLoad = markReady;
    checkTimer = window.setTimeout(markReady, 1800);

    return () => {
      if (checkTimer) window.clearTimeout(checkTimer);
    };
  }, [totalFrames]);

  // Responsive viewport scaling for interactive browser playback
  useEffect(() => {
    if (isHeadless) return;
    const updateScale = () => {
      const dockHeight = 68;
      const sx = (window.innerWidth - 16) / 1920;
      const sy = (window.innerHeight - dockHeight - 12) / 1080;
      setScale(Math.max(0.25, Math.min(sx, sy)));
    };
    updateScale();
    window.addEventListener('resize', updateScale);
    return () => window.removeEventListener('resize', updateScale);
  }, [isHeadless]);

  // Real-time interactive playback loop
  useEffect(() => {
    if (isHeadless || !playing) return;
    let rafId = 0;
    let lastTs = performance.now();
    let fracFrame = frame;

    const tick = (now: number) => {
      const dt = Math.min(0.1, (now - lastTs) / 1000);
      lastTs = now;
      fracFrame += dt * VIDEO_FPS * speed;
      if (fracFrame >= totalFrames - 1) {
        setFrame(totalFrames - 1);
        setPlaying(false);
        return;
      }
      setFrame(Math.floor(fracFrame));
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [isHeadless, playing, speed, totalFrames]);

  const jumpToChapterIndex = useCallback(
    (idx: number) => {
      const clamped = Math.max(0, Math.min(chapterStarts.length - 1, idx));
      setFrame(chapterStarts[clamped].startFrame);
    },
    [chapterStarts]
  );

  const jumpToTaskNum = useCallback(
    (taskNum: number) => {
      const found = chapterStarts.find((c) => c.taskNum === taskNum);
      if (found) setFrame(found.startFrame);
    },
    [chapterStarts]
  );

  const state = resolveVideoFrame(frame, mode);

  // Keyboard shortcuts in interactive console mode
  useEffect(() => {
    if (isHeadless) return;
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      if (e.key === ' ') {
        e.preventDefault();
        setPlaying((p) => {
          if (!p && frame >= totalFrames - 2) setFrame(0);
          return !p;
        });
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        jumpToChapterIndex(state.chapterIndex + 1);
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        jumpToChapterIndex(state.chapterIndex - 1);
      } else if (e.key === 'Escape') {
        window.location.hash = '#p1';
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isHeadless, frame, totalFrames, state.chapterIndex, jumpToChapterIndex]);

  const theme = VIDEO_THEMES[themeId];

  if (isHeadless) {
    return (
      <div
        style={{ width: 1920, height: 1080, overflow: 'hidden', margin: 0, padding: 0 }}
        data-video-frame={frame}
      >
        <VideoHudShell theme={theme} state={state}>
          <Video3DViewport state={state} theme={theme} />
        </VideoHudShell>
      </div>
    );
  }

  return (
    <div className="w-screen h-screen bg-[#0B0F1A] flex flex-col items-center justify-between overflow-hidden select-none">
      {/* Scaled 1920x1080 Live 3D Telemetry Stage */}
      <div className="flex-1 w-full flex items-center justify-center overflow-hidden">
        <div
          style={{
            width: 1920 * scale,
            height: 1080 * scale,
          }}
          className="relative shrink-0 shadow-2xl rounded-xl overflow-hidden"
        >
          <div
            style={{
              width: 1920,
              height: 1080,
              transform: `scale(${scale})`,
              transformOrigin: 'top left',
            }}
            data-video-frame={frame}
          >
            <VideoHudShell theme={theme} state={state} onSelectTask={jumpToTaskNum}>
              <Video3DViewport state={state} theme={theme} />
            </VideoHudShell>
          </div>
        </div>
      </div>

      {/* Interactive Bottom Transport & 10-Task Scrubber Dock */}
      <footer className="h-[68px] w-full bg-[#111827]/95 border-t border-slate-700/80 px-4 flex items-center justify-between gap-3 text-white shrink-0 z-30">
        <div className="flex items-center gap-2 shrink-0">
          <button
            onClick={() => {
              window.location.hash = '#p1';
            }}
            className="px-3.5 py-2 rounded-xl bg-[#6A2C9B] hover:bg-[#7E3AF2] text-white text-[14px] font-black flex items-center gap-1.5 transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>返回 13 页交互 PPT</span>
          </button>

          <button
            onClick={() => jumpToChapterIndex(state.chapterIndex - 1)}
            title="上一章节 (←)"
            className="p-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 transition-colors cursor-pointer"
          >
            <SkipBack className="w-4 h-4" />
          </button>

          <button
            onClick={() => {
              if (!playing && frame >= totalFrames - 2) {
                setFrame(0);
              }
              setPlaying((p) => !p);
            }}
            title="播放 / 暂停 (Space)"
            className="px-3.5 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-[14px] font-black flex items-center gap-1.5 transition-colors cursor-pointer min-w-[84px] justify-center"
          >
            {playing ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
            <span>{playing ? '暂停' : '播放'}</span>
          </button>

          <button
            onClick={() => jumpToChapterIndex(state.chapterIndex + 1)}
            title="下一章节 (→)"
            className="p-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 transition-colors cursor-pointer"
          >
            <SkipForward className="w-4 h-4" />
          </button>

          <button
            onClick={() => {
              setFrame(0);
              setPlaying(true);
            }}
            title="从头重播"
            className="p-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 transition-colors cursor-pointer"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>

        {/* Center Timeline Scrubber + Quick Chapter Selector */}
        <div className="flex-1 flex flex-col justify-center gap-1.5 max-w-[980px] min-w-0">
          <div className="flex items-center gap-2.5">
            <span className="font-mono text-[13px] font-bold text-sky-300 shrink-0">
              {formatSec(frame / VIDEO_FPS)} / {formatSec(totalSec)}
            </span>
            <input
              type="range"
              min={0}
              max={totalFrames - 1}
              value={frame}
              onChange={(e) => {
                setFrame(parseInt(e.target.value, 10) || 0);
              }}
              className="flex-1 h-2 rounded-lg accent-sky-500 cursor-pointer"
            />
          </div>

          <div className="flex items-center gap-1 overflow-x-auto no-scrollbar">
            {chapterStarts.map((ch, idx) => {
              const active = state.chapterIndex === idx;
              return (
                <button
                  key={ch.id}
                  onClick={() => jumpToChapterIndex(idx)}
                  className={`px-2 py-0.5 rounded-md text-[12px] font-black font-mono whitespace-nowrap transition-colors cursor-pointer ${
                    active
                      ? 'bg-amber-400 text-slate-950'
                      : 'bg-slate-800 text-slate-300 hover:bg-slate-700 hover:text-white'
                  }`}
                >
                  {ch.shortLabel}
                </button>
              );
            })}
          </div>
        </div>

        {/* Speed Selector */}
        <div className="flex items-center gap-1 shrink-0">
          {[1.0, 1.5, 2.0].map((sp) => (
            <button
              key={sp}
              onClick={() => setSpeed(sp)}
              className={`px-2.5 py-1.5 rounded-lg text-[13px] font-black font-mono transition-colors cursor-pointer ${
                speed === sp
                  ? 'bg-purple-600 text-white'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {sp.toFixed(1)}x
            </button>
          ))}
        </div>
      </footer>
    </div>
  );
};
