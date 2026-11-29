import React, { useState, useEffect, useCallback } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { useGLTF } from '@react-three/drei';
import { DeckMetaProvider, useDeckMeta } from './config/deckMeta';
import { MetaEditorModal } from './components/layout/MetaEditorModal';
import { TechAppendixDrawer } from './components/layout/TechAppendixDrawer';
import { SlideOverviewModal, SlideInfo } from './components/layout/SlideOverviewModal';

import {
  Slide01Cover,
  Slide02ProblemTension,
  Slide03WhyExistingFail,
  CommonSlideProps,
} from './slides/SlidesPart1Intro';
import {
  Slide04FourPillars,
  Slide05SystemWorkflow,
  Slide06RoomAlgorithms,
} from './slides/SlidesPart2Arch';
import {
  Slide07RocketAlgorithm,
  Slide08OodCleanroom,
  Slide09OodWorkcell,
  Slide10EvaluationAndAblation,
} from './slides/SlidesPart3ProofAndOod';
import {
  Slide11SemanticSpring,
  Slide12GrpoPostTraining,
  Slide12Closing,
} from './slides/SlidesPart4Vision';
import { VideoStudioApp } from './video/VideoStudioApp';
import { assetUrl } from './utils/assetUrl';

// Preload all authentic watertight GLB models for instant zero-latency switching
[
  '/models/room_main.glb',
  '/models/t06_4_8m_square.glb',
  '/models/t06_6_0m_square.glb',
  '/models/t06_6_0m_circle.glb',
  '/models/t06_5_4m_circle.glb',
  '/models/rocket_launchpad_docked.glb',
  '/models/ood_cleanroom_lab.glb',
  '/models/cleanroom_repaired.glb',
  '/models/ood_robotics_workcell.glb',
  '/models/workcell_docked.glb',
].forEach((url) => useGLTF.preload(assetUrl(url)));

interface SlideEntry extends SlideInfo {
  maxSteps: number;
  Component: React.FC<CommonSlideProps>;
}

const SLIDE_DECK: SlideEntry[] = [
  {
    id: 'p01',
    section: '封面',
    title: 'AI-Geometry：可验证的三维空间理解与精确几何编辑',
    duration: '0:30',
    tag: '2025清华母版',
    maxSteps: 1,
    Component: Slide01Cover,
  },
  {
    id: 'p02',
    section: '01 难点',
    title: '核心挑战：大模型为何难控三维几何？',
    duration: '1:25',
    tag: '2x2饱满痛点卡',
    maxSteps: 4,
    Component: Slide02ProblemTension,
  },
  {
    id: 'p03',
    section: '01 对比',
    title: '路线对比：窄房间「挪椅避门」三种技术路线',
    duration: '1:25',
    tag: '3D窄房路线对比',
    maxSteps: 3,
    Component: Slide03WhyExistingFail,
  },
  {
    id: 'p04',
    section: '02 思想',
    title: '核心思想：AI 规划步骤 × 几何引擎精算毫厘',
    duration: '1:30',
    tag: '三大设计原则',
    maxSteps: 3,
    Component: Slide04FourPillars,
  },
  {
    id: 'p05',
    section: '02 架构',
    title: '系统工作流：AI 与几何引擎协同的五步闭环',
    duration: '1:35',
    tag: '五步协同闭环',
    maxSteps: 5,
    Component: Slide05SystemWorkflow,
  },
  {
    id: 'p06',
    section: '03 技术 I',
    title: '核心技术 ①：多模态推理识件与墙-窗-地联动改模',
    duration: '1:40',
    tag: 'AI推理识件+联动改模',
    maxSteps: 6,
    Component: Slide06RoomAlgorithms,
  },
  {
    id: 'p07',
    section: '03 技术 II',
    title: '核心技术 ②：异形插销「定距锁角」对孔与防撞装配',
    duration: '1:35',
    tag: '定距锁角+分段装配',
    maxSteps: 3,
    Component: Slide07RocketAlgorithm,
  },
  {
    id: 'p08',
    section: '04 泛化 I',
    title: '跨场景泛化 ①：0 改代码解「双门洁净室」',
    duration: '1:25',
    tag: '3D双门+俯视平面',
    maxSteps: 2,
    Component: Slide08OodCleanroom,
  },
  {
    id: 'p09',
    section: '04 泛化 II',
    title: '跨场景泛化 ②：0 改代码解「8 孔精密工装」',
    duration: '1:25',
    tag: 'X光3D+8孔截面',
    maxSteps: 2,
    Component: Slide09OodWorkcell,
  },
  {
    id: 'p10',
    section: '05 实测',
    title: '实测成绩单：全量测试通过率、跨格式精度与零幻觉核验',
    duration: '1:10',
    tag: '实测与零幻觉成绩单',
    maxSteps: 1,
    Component: Slide10EvaluationAndAblation,
  },
  {
    id: 'p11',
    section: '06 演进 I',
    title: '后续演进 ①：「语义弹性关联」与三维注意力保持',
    duration: '1:05',
    tag: '抽象语义图网络',
    maxSteps: 2,
    Component: Slide11SemanticSpring,
  },
  {
    id: 'p12',
    section: '06 演进 II',
    title: '后续演进 ②：几何反馈强化学习（GRPO）与工业落点',
    duration: '1:05',
    tag: '几何反馈GRPO',
    maxSteps: 3,
    Component: Slide12GrpoPostTraining,
  },
  {
    id: 'p13',
    section: '致谢',
    title: 'Thanks for Listening · Q&A（按 A 呼出深度技术备查库）',
    duration: '0:20',
    tag: '参考4母版封底',
    maxSteps: 1,
    Component: Slide12Closing,
  },
];

const DeckViewport: React.FC = () => {
  const { editorOpen, setEditorOpen } = useDeckMeta();
  const [slideIndex, setSlideIndex] = useState<number>(() => {
    const m = window.location.hash.match(/^#p(\d+)$/i);
    if (m) {
      const idx = parseInt(m[1], 10) - 1;
      if (idx >= 0 && idx < SLIDE_DECK.length) return idx;
    }
    return 0;
  });
  const [step, setStep] = useState<number>(0);
  const [overviewOpen, setOverviewOpen] = useState(false);
  const [appendixOpen, setAppendixOpen] = useState(false);
  const [scale, setScale] = useState<number>(1);

  useEffect(() => {
    const updateScale = () => {
      const sx = window.innerWidth / 1600;
      const sy = window.innerHeight / 900;
      setScale(Math.min(sx, sy));
    };
    updateScale();
    window.addEventListener('resize', updateScale);
    return () => window.removeEventListener('resize', updateScale);
  }, []);

  useEffect(() => {
    window.history.replaceState(null, '', `#p${slideIndex + 1}`);
  }, [slideIndex]);

  useEffect(() => {
    const onHashChange = () => {
      const m = window.location.hash.match(/^#p(\d+)$/i);
      if (m) {
        const idx = parseInt(m[1], 10) - 1;
        if (idx >= 0 && idx < SLIDE_DECK.length) {
          setSlideIndex(idx);
          setStep(0);
        }
      }
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  const goToSlide = useCallback((nextIdx: number) => {
    const clamped = Math.max(0, Math.min(SLIDE_DECK.length - 1, nextIdx));
    setSlideIndex(clamped);
    setStep(0);
  }, []);

  const currentSlide = SLIDE_DECK[slideIndex];

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;

      if (e.key === 'Escape') {
        setOverviewOpen(false);
        setAppendixOpen(false);
        setEditorOpen(false);
        return;
      }
      if (editorOpen || overviewOpen || appendixOpen) {
        if (e.key.toLowerCase() === 'g') setOverviewOpen((v) => !v);
        if (e.key.toLowerCase() === 'a') setAppendixOpen((v) => !v);
        return;
      }

      if (e.key === 'ArrowRight' || e.key === 'PageDown') {
        e.preventDefault();
        goToSlide(slideIndex + 1);
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
        e.preventDefault();
        goToSlide(slideIndex - 1);
      } else if (e.key === ' ' || e.key === 'ArrowDown') {
        e.preventDefault();
        if (step + 1 < currentSlide.maxSteps) {
          setStep((s) => s + 1);
        } else if (slideIndex + 1 < SLIDE_DECK.length) {
          goToSlide(slideIndex + 1);
        }
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (step > 0) {
          setStep((s) => s - 1);
        } else if (slideIndex > 0) {
          const prevIdx = slideIndex - 1;
          setSlideIndex(prevIdx);
          setStep(Math.max(0, SLIDE_DECK[prevIdx].maxSteps - 1));
        }
      } else if (e.key.toLowerCase() === 'g') {
        e.preventDefault();
        setOverviewOpen((v) => !v);
      } else if (e.key.toLowerCase() === 'e') {
        e.preventDefault();
        setEditorOpen(true);
      } else if (e.key.toLowerCase() === 'a') {
        e.preventDefault();
        setAppendixOpen((v) => !v);
      } else if (e.key.toLowerCase() === 'v') {
        e.preventDefault();
        window.location.hash = '#video?mode=full&theme=light-tsinghua';
      } else if (e.key.toLowerCase() === 'f') {
        e.preventDefault();
        if (!document.fullscreenElement) {
          document.documentElement.requestFullscreen?.();
        } else {
          document.exitFullscreen?.();
        }
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [slideIndex, step, currentSlide.maxSteps, editorOpen, overviewOpen, appendixOpen, goToSlide, setEditorOpen]);

  const ActiveComponent = currentSlide.Component;

  return (
    <div className="w-screen h-screen bg-[#0B0D17] flex items-center justify-center overflow-hidden relative">
      <div
        style={{
          width: 1600,
          height: 900,
          transform: `scale(${scale})`,
          transformOrigin: 'center center',
        }}
        className="shrink-0"
      >
        <AnimatePresence mode="wait">
          <motion.div
            key={currentSlide.id}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
            className="w-full h-full"
          >
            <ActiveComponent
              slideIndex={slideIndex}
              totalSlides={SLIDE_DECK.length}
              step={step}
              onStepSelect={setStep}
              onPrevSlide={() => goToSlide(slideIndex - 1)}
              onNextSlide={() => goToSlide(slideIndex + 1)}
              onOpenOverview={() => setOverviewOpen(true)}
              onOpenAppendix={() => setAppendixOpen(true)}
            />
          </motion.div>
        </AnimatePresence>
      </div>

      <MetaEditorModal />
      <SlideOverviewModal
        open={overviewOpen}
        onClose={() => setOverviewOpen(false)}
        slides={SLIDE_DECK}
        currentIndex={slideIndex}
        onSelectSlide={goToSlide}
      />
      <TechAppendixDrawer open={appendixOpen} onClose={() => setAppendixOpen(false)} />
    </div>
  );
};

export const App: React.FC = () => {
  const [isVideoMode, setIsVideoMode] = useState<boolean>(() =>
    window.location.hash.startsWith('#video')
  );

  useEffect(() => {
    const onHash = () => setIsVideoMode(window.location.hash.startsWith('#video'));
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  if (isVideoMode) {
    return <VideoStudioApp />;
  }

  return (
    <DeckMetaProvider>
      <DeckViewport />
    </DeckMetaProvider>
  );
};

export default App;
