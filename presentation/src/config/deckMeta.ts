import React, { createContext, useContext, useState, useEffect } from 'react';

export interface DeckMeta {
  mainTitle: string;
  subTitle: string;
  presenter: string;
  affiliation: string;
  advisorOrTeam: string;
  email: string;
  dateText: string;
  brandBadgeMode: 'tsinghua' | 'tsinghua_sigs' | 'minimal';
}

export const DEFAULT_DECK_META: DeckMeta = {
  mainTitle: 'AI-Geometry：可验证的三维空间理解与精确几何编辑',
  subTitle: '自然语言驱动 · 1 mm 工业级公差 · 跨场景零样本闭环验证',
  presenter: '王浩宇',
  affiliation: '清华大学深圳国际研究生院',
  advisorOrTeam: '',
  email: '',
  dateText: '2026年11月27日',
  brandBadgeMode: 'tsinghua_sigs',
};

// Bumped storage key so updated defaults apply immediately
const STORAGE_KEY = 'ai_geometry_deck_meta_v8';

interface DeckMetaContextValue {
  meta: DeckMeta;
  updateMeta: (patch: Partial<DeckMeta>) => void;
  resetMeta: () => void;
  editorOpen: boolean;
  setEditorOpen: (open: boolean) => void;
}

const DeckMetaContext = createContext<DeckMetaContextValue | null>(null);

export const DeckMetaProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [meta, setMeta] = useState<DeckMeta>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        return { ...DEFAULT_DECK_META, ...JSON.parse(raw) };
      }
    } catch {
      // ignore storage errors
    }
    return DEFAULT_DECK_META;
  });
  const [editorOpen, setEditorOpen] = useState(false);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(meta));
    } catch {
      // ignore
    }
  }, [meta]);

  const updateMeta = (patch: Partial<DeckMeta>) => {
    setMeta((prev) => ({ ...prev, ...patch }));
  };

  const resetMeta = () => {
    setMeta(DEFAULT_DECK_META);
  };

  return React.createElement(
    DeckMetaContext.Provider,
    { value: { meta, updateMeta, resetMeta, editorOpen, setEditorOpen } },
    children
  );
};

export const useDeckMeta = (): DeckMetaContextValue => {
  const ctx = useContext(DeckMetaContext);
  if (!ctx) {
    throw new Error('useDeckMeta must be used within DeckMetaProvider');
  }
  return ctx;
};
