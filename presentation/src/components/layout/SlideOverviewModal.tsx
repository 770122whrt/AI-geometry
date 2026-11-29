import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Layers } from 'lucide-react';

export interface SlideInfo {
  id: string;
  section: string;
  title: string;
  duration: string;
  tag?: string;
}

interface SlideOverviewModalProps {
  open: boolean;
  onClose: () => void;
  slides: SlideInfo[];
  currentIndex: number;
  onSelectSlide: (idx: number) => void;
}

export const SlideOverviewModal: React.FC<SlideOverviewModalProps> = ({
  open,
  onClose,
  slides,
  currentIndex,
  onSelectSlide,
}) => {
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 bg-slate-950/70 backdrop-blur-sm flex items-center justify-center p-8"
          onClick={onClose}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 8 }}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-6xl bg-white rounded-2xl shadow-2xl border border-[#513F9D]/25 overflow-hidden"
          >
            <div className="ref4-header-gradient px-6 py-4 flex items-center justify-between text-white">
              <div className="flex items-center gap-2.5">
                <Layers className="w-5 h-5 text-amber-300" />
                <div>
                  <h3 className="text-base font-bold">{slides.length} 页全片章节导航总览 (15 分钟节奏分配)</h3>
                  <p className="text-xs text-blue-100">快捷键 G 随时呼出 · 点击任意卡片直接跳转</p>
                </div>
              </div>
              <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-white/15 cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 grid grid-cols-3 md:grid-cols-4 gap-3.5 max-h-[75vh] overflow-y-auto thin-scroll bg-slate-50/70">
              {slides.map((s, idx) => {
                const active = idx === currentIndex;
                return (
                  <button
                    key={s.id}
                    onClick={() => {
                      onSelectSlide(idx);
                      onClose();
                    }}
                    className={`text-left p-4 rounded-xl border transition-all cursor-pointer flex flex-col justify-between min-h-[124px] ${
                      active
                        ? 'bg-[#513F9D] text-white border-[#513F9D] shadow-lg ring-2 ring-[#7030A0]/35'
                        : 'bg-white text-slate-800 border-slate-200 hover:border-[#513F9D]/50 hover:shadow-md'
                    }`}
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-1.5">
                        <span
                          className={`font-mono-num text-xs font-bold px-2 py-0.5 rounded-md ${
                            active ? 'bg-white/20 text-white' : 'bg-purple-50 text-[#7030A0]'
                          }`}
                        >
                          P{String(idx + 1).padStart(2, '0')} · {s.section}
                        </span>
                        <span className={`font-mono-num text-[11px] ${active ? 'text-blue-100' : 'text-slate-400'}`}>
                          {s.duration}
                        </span>
                      </div>
                      <div className="text-sm font-bold leading-snug line-clamp-2">{s.title}</div>
                    </div>

                    {s.tag && (
                      <div className="mt-2">
                        <span
                          className={`inline-block text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                            active
                              ? 'bg-amber-300/25 text-amber-100'
                              : 'bg-blue-50 text-[#225CAF] border border-blue-200/60'
                          }`}
                        >
                          {s.tag}
                        </span>
                      </div>
                    )}
                  </button>
                );
              })}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
