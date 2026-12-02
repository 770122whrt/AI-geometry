import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, ShieldCheck, Cpu, Eye, AlertTriangle, Layers } from 'lucide-react';
import { MathFormula } from '../common/MathFormula';

interface TechAppendixDrawerProps {
  open: boolean;
  onClose: () => void;
}

export const TechAppendixDrawer: React.FC<TechAppendixDrawerProps> = ({ open, onClose }) => {
  const [tab, setTab] = useState<'bench' | 'vision' | 'complexity' | 'bounds'>('bench');

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex justify-end"
          onClick={onClose}
        >
          <motion.div
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', damping: 28, stiffness: 280 }}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-3xl h-full bg-white shadow-2xl border-l border-[#513F9D]/20 flex flex-col"
          >
            <div className="ref4-header-gradient px-6 py-4 flex items-center justify-between text-white shrink-0">
              <div>
                <h3 className="text-lg font-bold">深度技术答辩备查库 (Technical Q&A Appendix)</h3>
                <p className="text-xs text-blue-100">快捷键 A 随时开关 · 供现场回应算力开销、算法复杂度、视觉误报与几何边界追问</p>
              </div>
              <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-white/15 cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="px-6 pt-3 pb-2 bg-slate-50 border-b border-slate-200 flex gap-2 shrink-0">
              {[
                { id: 'bench', icon: Cpu, label: '实盘耗时与溯源明细' },
                { id: 'vision', icon: Eye, label: '视觉 99 项裁决与误差注入' },
                { id: 'complexity', icon: Layers, label: '多项式配准复杂度证明' },
                { id: 'bounds', icon: AlertTriangle, label: '诚实工程适用边界' },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    onClick={() => setTab(item.id as typeof tab)}
                    className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                      tab === item.id
                        ? 'bg-[#513F9D] text-white shadow-xs'
                        : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-100'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {item.label}
                  </button>
                );
              })}
            </div>

            <div className="flex-1 p-6 overflow-y-auto thin-scroll space-y-5 text-sm text-slate-700">
              {tab === 'bench' && (
                <div className="space-y-4">
                  <div className="grid grid-cols-4 gap-3">
                    {[
                      { k: '统一实盘 + 赛题外测试', v: '16 / 16 PASS', sub: '12 GLB + 1 USD + 1 IFC + 2 OOD' },
                      { k: '注册工具集套数', v: '1 套 (21 工具)', sub: '共享同一组通用几何算子' },
                      { k: '报告小数溯源校验', v: '2,152 项匹配', sub: '官方14组1,631 + 跨界2组521' },
                      { k: '离线零 Key 复算', v: 'Replay + B2', sub: '轨迹回放与10组B2基线可重跑' },
                    ].map((card) => (
                      <div key={card.k} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                        <div className="text-[11px] text-slate-500 font-medium">{card.k}</div>
                        <div className="font-mono-num text-lg font-extrabold text-[#513F9D] mt-1">{card.v}</div>
                        <div className="text-[11px] text-slate-600 mt-0.5">{card.sub}</div>
                      </div>
                    ))}
                  </div>
                  <div className="rounded-xl border border-slate-200 overflow-hidden">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-slate-100 text-slate-700 font-bold">
                        <tr>
                          <th className="px-3 py-2">运行实例</th>
                          <th className="px-3 py-2">格式 / 坐标系</th>
                          <th className="px-3 py-2">轮次 / 工具调用</th>
                          <th className="px-3 py-2">溯源引用 / 小数</th>
                          <th className="px-3 py-2">耗时</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 font-mono-num">
                        {[
                          ['t09 (零元数据语义建图)', 'GLB (Y-up)', '19 轮 / 53 次', '69 / 121 OK', '215.1s'],
                          ['t05 (多摆位比选与标准房修复)', 'GLB (Y-up)', '40 轮 / 50 次', '107 / 169 OK', '287.8s'],
                          ['t06 (连续参数化圆窗联动)', 'GLB (Y-up)', '32 轮 / 35 次', '103 / 129 OK', '220.2s'],
                          ['t08 (0°-90° 连续扫掠二分)', 'GLB (Y-up)', '37 轮 / 38 次', '77 / 138 OK', '522.2s'],
                          ['t10 (火箭异形三销对接)', 'GLB (Y-up)', '27 轮 / 32 次', '75 / 143 OK', '195.8s'],
                          ['t04 (跨格式原生 Z-up 审图)', 'USD (Z-up)', '20 轮 / 29 次', '57 / 77 OK', '127.9s'],
                          ['t10 (跨格式原生 Z-up 对接)', 'IFC (Z-up)', '23 轮 / 29 次', '92 / 163 OK', '171.4s'],
                        ].map((r) => (
                          <tr key={r[0]} className="hover:bg-purple-50/40">
                            <td className="px-3 py-2 font-sans font-semibold text-slate-800">{r[0]}</td>
                            <td className="px-3 py-2">{r[1]}</td>
                            <td className="px-3 py-2">{r[2]}</td>
                            <td className="px-3 py-2 text-emerald-700 font-bold">{r[3]}</td>
                            <td className="px-3 py-2">{r[4]}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {tab === 'vision' && (
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-purple-50/70 border border-[#513F9D]/20">
                    <h4 className="font-bold text-[#513F9D] mb-1">为什么不用多模态大模型直接看图算距离？</h4>
                    <p className="text-xs leading-relaxed text-slate-700">
                      VLM 对毫米级间隙（如 4.0 mm 插销环隙）和透视缩短存在固有误差。因此我们设计了<strong>上下文隔离、权限隔离、裁决隔离</strong>三道防火墙：每次新开无历史单轮对话传入中性着色图，只允许返回 <code>agree / disagree / unsure</code>，一旦出现分歧必须交由确定性几何切片与距离算子终裁。
                    </p>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="p-4 rounded-xl border border-slate-200">
                      <div className="text-xs font-bold text-slate-500">14 条实盘视觉复核统计（38 次调用 / 99 项断言）</div>
                      <div className="mt-2 space-y-1.5 text-xs">
                        <div className="flex justify-between"><span>一致 (agree)</span><strong className="font-mono-num text-emerald-600">84 项 (84.8%)</strong></div>
                        <div className="flex justify-between"><span>分歧触发几何重核 (disagree)</span><strong className="font-mono-num text-amber-600">13 项 (13.1%)</strong></div>
                        <div className="flex justify-between"><span>存疑触发复核 (unsure)</span><strong className="font-mono-num text-slate-600">2 项 (2.0%)</strong></div>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-2">
                        典型战果：在 <code>t03a</code> 中成功拦截了主模型“球径约等于正方体棱长”的定性文字笔误（实为 2.0m vs 2.5m）。
                      </p>
                    </div>
                    <div className="p-4 rounded-xl border border-slate-200">
                      <div className="text-xs font-bold text-slate-500">12 样例受控误差注入实验 (deepseek-flash)</div>
                      <div className="mt-2 space-y-1.5 text-xs">
                        <div className="flex justify-between"><span>真实方向/镜像/错位错误检出率</span><strong className="font-mono-num text-[#513F9D]">5 / 6 (83.3%)</strong></div>
                        <div className="flex justify-between"><span>正确样本误报率 (False Positive)</span><strong className="font-mono-num text-emerald-600">0 / 6 (0.0%)</strong></div>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-2">
                        无视觉接口或离线重放时自动平滑降级，绝不阻断核心几何闭环。
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {tab === 'complexity' && (
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                    <h4 className="font-bold text-slate-900">
                      从阶乘爆炸 <MathFormula tex="O(N!)" /> 到多项式时间 <MathFormula tex="O(M^2 N)" /> 的四级流水线
                    </h4>
                    <ol className="list-decimal list-inside space-y-1.5 text-xs leading-relaxed">
                      <li><strong>Stage 0 一元几何兼容矩阵剪枝 <MathFormula tex="O(NM)" /></strong>：检查销长 ≤ 孔深、面积与最小外接矩形包络；任一销无兼容孔即毫秒级早停拒收（如赛题外超差次品检测）。</li>
                      <li><strong>Stage 1 刚体距离不变量剪枝 <MathFormula tex="O(M^2)" /></strong>：选取兼容度最小销与最远销构成基线 <MathFormula tex="d_{ab}" />，仅保留满足 <MathFormula tex="|d(s_u,s_v)-d_{ab}|\le \varepsilon" /> 的孔对并 <MathFormula tex="O(1)" /> 闭式解出候选 <MathFormula tex="(\theta_0, t_0)" />。</li>
                      <li><strong>Stage 2 变换传播与全局 N 点 2D Kabsch 解析精化 <MathFormula tex="O(NM)" /></strong>：验证所有剩余销落入最近兼容孔后求最小二乘最优刚体变换。</li>
                      <li><strong>Stage 3 严格二维多边形包含 + <code>manifold3d</code> 三维零穿入验证</strong>：确保实体交集体积 <MathFormula tex="\le 10^{-7}\text{ m}^3" />。</li>
                    </ol>
                  </div>
                  <div className="grid grid-cols-3 gap-3 text-xs font-mono-num">
                    <div className="p-3 rounded-xl border border-slate-200">
                      <div className="text-slate-500 font-sans">N=3 (火箭基准)</div>
                      <div className="text-base font-bold text-[#513F9D] mt-1">0.048 s · 1 候选</div>
                      <div className="text-slate-500">原阶乘 3! = 6</div>
                    </div>
                    <div className="p-3 rounded-xl border border-slate-200">
                      <div className="text-slate-500 font-sans">N=6, M=8 (赛题外工装)</div>
                      <div className="text-base font-bold text-[#513F9D] mt-1">&lt; 0.08 s · 1 候选</div>
                      <div className="text-slate-500">原排列 P(8,6) = 20,160</div>
                    </div>
                    <div className="p-3 rounded-xl border border-slate-200">
                      <div className="text-slate-500 font-sans">N=8 (高密插销压测)</div>
                      <div className="text-base font-bold text-[#513F9D] mt-1">0.082 s · 1 候选</div>
                      <div className="text-slate-500">原阶乘 8! = 40,320</div>
                    </div>
                  </div>
                </div>
              )}

              {tab === 'bounds' && (
                <div className="space-y-3 text-xs leading-relaxed">
                  {[
                    {
                      title: '1. 纯几何语义边界与测量基准面约定',
                      desc: '零元数据可证明几何围合与贯通开口关系，但房间业务名称与功能在缺少元数据时必须标记为 unknown。同时需明确测量基准面：如 Task 01 椅子相对门洞横向偏移按左墙内表面（u=0）计为 +0.7000 m，若按 0.200 m 厚墙体中心面（u=-0.10 m）计则为 +0.8000 m。',
                    },
                    {
                      title: '2. 匿名碎片重组与焊死网格边界',
                      desc: '当前支持拓扑连通块拆分与正交板件平面分解；若同一家具在导出时碎裂为多个互不接触的匿名子网格，或多个曲面构件被布尔焊死为无平面棱线分界的单一水密流形，现有纯几何算子仍可能漏归组或无法还原原零件边界。',
                    },
                    {
                      title: '3. 旋转扫掠采样分辨率与开口薄壳边界',
                      desc: '门扇旋转扫掠采用安全区间排除与 0.1° 二分加密（非纯解析临界角求根），若碰撞仅发生在窄于步长容差的极窄角度区间内仍存在漏检风险；单层非水密薄壳仅定义表面距离与投影，不定义三维实体交集体积。',
                    },
                    {
                      title: '4. 数值溯源保障范围、持平结果与时延开销',
                      desc: '[#call_id] 溯源保证报告中的小数真实出自工具返回，但无法单独防止“调对工具却选错参照物”（需依赖多分支复验与子进程重读）；在未扰动标准场景（3/3）上规则脚本 B2 与 Agent 持平且耗时 <1 s，而实盘 Agent 需 50–522 s（7–40 轮），优势主要体现在指令改写、尺寸缩窄与拓扑变化场景（7/7 vs 1/7）。',
                    },
                  ].map((b) => (
                    <div key={b.title} className="p-4 rounded-xl bg-slate-50 border border-slate-200">
                      <div className="font-bold text-slate-900 flex items-center gap-1.5 mb-1">
                        <ShieldCheck className="w-4 h-4 text-[#7030A0]" />
                        {b.title}
                      </div>
                      <p className="text-slate-600">{b.desc}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
