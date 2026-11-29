import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, RotateCcw, Sparkles, Check } from 'lucide-react';
import { useDeckMeta, DeckMeta } from '../../config/deckMeta';

export const MetaEditorModal: React.FC = () => {
  const { meta, updateMeta, resetMeta, editorOpen, setEditorOpen } = useDeckMeta();

  const fields: { key: keyof DeckMeta; label: string; placeholder: string }[] = [
    { key: 'mainTitle', label: '演示主标题', placeholder: '输入主标题...' },
    { key: 'subTitle', label: '技术副标题', placeholder: '输入副标题...' },
    { key: 'presenter', label: '汇报人 (Reporter)', placeholder: '例如：张三' },
    { key: 'affiliation', label: '院系 / 实验室 / 团队', placeholder: '例如：清华大学深圳国际研究生院 / XX 实验室' },
    { key: 'advisorOrTeam', label: '指导教师 / 核心成员', placeholder: '例如：Supervisor: Prof. XXX' },
    { key: 'email', label: '联系邮箱 (Email)', placeholder: '例如：xxx@mails.tsinghua.edu.cn' },
    { key: 'dateText', label: '汇报日期 (Time)', placeholder: '例如：2026.11' },
  ];

  return (
    <AnimatePresence>
      {editorOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/65 backdrop-blur-sm p-6"
          onClick={() => setEditorOpen(false)}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 8 }}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-2xl rounded-2xl bg-white shadow-2xl border border-[#513F9D]/20 overflow-hidden"
          >
            <div className="ref4-header-gradient px-6 py-4 flex items-center justify-between text-white">
              <div className="flex items-center gap-2.5">
                <Sparkles className="w-5 h-5 text-amber-300" />
                <div>
                  <h3 className="text-base font-bold tracking-wide">演示署名与封面信息配置</h3>
                  <p className="text-xs text-white/80">修改后实时同步至 P01 封面、内页顶栏与 P12 封底（自动保存在本地浏览器，也可直接改 src/config/deckMeta.ts）</p>
                </div>
              </div>
              <button
                onClick={() => setEditorOpen(false)}
                className="p-1.5 rounded-lg hover:bg-white/15 transition-colors cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4 max-h-[72vh] overflow-y-auto thin-scroll">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {fields.map((f, idx) => (
                  <div key={f.key} className={idx < 2 ? 'md:col-span-2' : ''}>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">
                      {f.label}
                    </label>
                    <input
                      type="text"
                      value={meta[f.key]}
                      onChange={(e) => updateMeta({ [f.key]: e.target.value })}
                      placeholder={f.placeholder}
                      className="w-full rounded-lg border border-slate-200 px-3.5 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-[#7030A0]/40 focus:border-[#7030A0]"
                    />
                  </div>
                ))}
              </div>

              <div className="pt-2 border-t border-slate-100">
                <label className="block text-xs font-semibold text-slate-600 mb-2">
                  右上角品牌校徽模式
                </label>
                <div className="flex flex-wrap gap-2.5">
                  {[
                    { id: 'tsinghua', label: '清华大学主校徽 (2025清华模板)' },
                    { id: 'tsinghua_sigs', label: '清华大学深圳国际研究生院 (参考4模板)' },
                    { id: 'minimal', label: '极简纯技术标识 (隐藏校徽)' },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      onClick={() => updateMeta({ brandBadgeMode: opt.id as DeckMeta['brandBadgeMode'] })}
                      className={`px-3.5 py-2 rounded-lg text-xs font-medium border transition-all cursor-pointer ${
                        meta.brandBadgeMode === opt.id
                          ? 'bg-[#513F9D] text-white border-[#513F9D] shadow-sm'
                          : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="px-6 py-3.5 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
              <button
                onClick={resetMeta}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-800 transition-colors cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                恢复默认占位符
              </button>
              <button
                onClick={() => setEditorOpen(false)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#7030A0] hover:bg-[#5b2585] text-white text-xs font-semibold shadow-sm transition-colors cursor-pointer"
              >
                <Check className="w-4 h-4" />
                完成并应用
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
