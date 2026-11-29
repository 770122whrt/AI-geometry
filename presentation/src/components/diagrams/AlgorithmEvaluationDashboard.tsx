import React from 'react';

export const AlgorithmEvaluationDashboard: React.FC = () => {
  return (
    <div className="grid grid-cols-2 grid-rows-2 gap-5 h-full min-h-0">
      {/* =====================================================================
          QUADRANT 01: Task & Perturbation Benchmark Pass Rate
      ===================================================================== */}
      <div className="rounded-2xl overflow-hidden border-2 border-slate-200 shadow-lg bg-[#F6F4FC] flex flex-col justify-between min-h-0">
        <div className="bg-gradient-to-r from-[#7030A0] via-[#513F9D] to-[#3B1B7A] px-5 py-3.5 text-white flex items-center justify-between shrink-0">
          <div>
            <div className="text-[28px] font-black tracking-tight leading-none">
              任务与扰动测试全通
            </div>
            <div className="text-[16px] font-extrabold text-white/90 mt-1">
              覆盖尺寸缩窄 · 33° 旋转 · 指令改写 · 构件粘连
            </div>
          </div>
          <span className="font-mono-num text-[42px] font-black text-white/30 leading-none">
            01
          </span>
        </div>

        <div className="p-4 flex-1 min-h-0 flex flex-col justify-between gap-2.5">
          {[
            {
              name: '固定坐标与命名基线',
              tag: '无名即停摆 · 旋转错算',
              score: '0 / 2',
              pct: 6,
              bar: 'bg-rose-500',
              scoreCls: 'text-rose-600',
            },
            {
              name: '写死规则几何脚本',
              tag: '窄房穿墙 · 改圆窗失败',
              score: '1 / 7',
              pct: 16,
              bar: 'bg-amber-500',
              scoreCls: 'text-amber-700',
            },
            {
              name: '我们的方法（全量 16 项）',
              tag: '7 组扰动 + 跨格式 + 新场景',
              score: '16 / 16',
              pct: 100,
              bar: 'bg-emerald-600',
              scoreCls: 'text-emerald-700',
            },
          ].map((r) => (
            <div
              key={r.name}
              className="flex-1 bg-white rounded-xl px-4 py-2 border border-slate-200 flex flex-col justify-center gap-1.5"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <span className="text-[19px] font-black text-slate-900">{r.name}</span>
                  <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 text-[14px] font-extrabold">
                    {r.tag}
                  </span>
                </div>
                <span className={`font-mono-num text-[24px] font-black leading-none ${r.scoreCls}`}>
                  {r.score}
                </span>
              </div>
              <div className="h-3 w-full bg-slate-100 rounded-full overflow-hidden">
                <div className={`h-full ${r.bar} rounded-full`} style={{ width: `${r.pct}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* =====================================================================
          QUADRANT 02: Cross-Format Equivalence (GLB / USD / IFC)
      ===================================================================== */}
      <div className="rounded-2xl overflow-hidden border-2 border-slate-200 shadow-lg bg-[#F2F7FD] flex flex-col justify-between min-h-0">
        <div className="bg-gradient-to-r from-[#225CAF] via-[#0284C7] to-[#0369A1] px-5 py-3.5 text-white flex items-center justify-between shrink-0">
          <div>
            <div className="text-[28px] font-black tracking-tight leading-none">
              跨三维格式零误差兼容
            </div>
            <div className="text-[16px] font-extrabold text-white/90 mt-1">
              不同工业软件导出文件直接读入 · 误差 &lt; 0.01 mm
            </div>
          </div>
          <span className="font-mono-num text-[42px] font-black text-white/30 leading-none">
            02
          </span>
        </div>

        <div className="p-4 flex-1 min-h-0 flex flex-col justify-between gap-2.5">
          <div className="flex-1 grid grid-cols-3 gap-3">
            {[
              { fmt: 'GLB 网格', axis: '默认 +Y 朝上', col: 'text-[#7030A0] border-purple-200' },
              { fmt: 'USD 仿真', axis: '默认 +Z 朝上', col: 'text-[#0284C7] border-sky-200' },
              { fmt: 'IFC 建筑', axis: '默认 +Z 朝上', col: 'text-emerald-700 border-emerald-200' },
            ].map((f) => (
              <div
                key={f.fmt}
                className={`rounded-xl bg-white border-2 ${f.col} flex flex-col items-center justify-center text-center px-2`}
              >
                <div className="text-[21px] font-black">{f.fmt}</div>
                <div className="text-[14.5px] font-extrabold text-slate-500 mt-0.5">{f.axis}</div>
              </div>
            ))}
          </div>

          <div className="py-2 px-4 rounded-xl bg-[#225CAF] text-white text-center text-[18px] font-black shrink-0">
            ⬇ 自动统一自身坐标轴 · 15 项输出指标完全一致
          </div>

          <div className="flex-1 grid grid-cols-2 gap-3">
            <div className="rounded-xl bg-white border-2 border-sky-300 flex items-center justify-between px-4">
              <span className="text-[18px] font-extrabold text-slate-700">门椅安全净距</span>
              <span className="font-mono-num text-[29px] font-black text-[#0284C7]">0.4700 m</span>
            </div>
            <div className="rounded-xl bg-white border-2 border-emerald-300 flex items-center justify-between px-4">
              <span className="text-[18px] font-extrabold text-slate-700">装配配合间隙</span>
              <span className="font-mono-num text-[29px] font-black text-emerald-700">4.00 mm</span>
            </div>
          </div>
        </div>
      </div>

      {/* =====================================================================
          QUADRANT 03: Isolated Vision Safety-Net Injection Test
      ===================================================================== */}
      <div className="rounded-2xl overflow-hidden border-2 border-slate-200 shadow-lg bg-[#FFF9F2] flex flex-col justify-between min-h-0">
        <div className="bg-gradient-to-r from-[#D97706] via-[#EA580C] to-[#C2410C] px-5 py-3.5 text-white flex items-center justify-between shrink-0">
          <div>
            <div className="text-[28px] font-black tracking-tight leading-none">
              独立视觉复核防错测试
            </div>
            <div className="text-[16px] font-extrabold text-white/90 mt-1">
              人为注入空间错误盲测 · 只拦截异常不乱改坐标
            </div>
          </div>
          <span className="font-mono-num text-[42px] font-black text-white/30 leading-none">
            03
          </span>
        </div>

        <div className="p-4 flex-1 min-h-0 flex flex-col justify-between gap-3">
          <div className="flex-1 grid grid-cols-2 gap-4">
            <div className="rounded-2xl bg-white border-2 border-amber-300 p-4 flex flex-col items-center justify-center text-center">
              <div className="font-mono-num text-[46px] font-black text-[#C2410C] leading-none">
                83.3%
              </div>
              <div className="text-[20px] font-black text-slate-900 mt-2">注入异常自动拦下</div>
              <div className="text-[14.5px] font-bold text-slate-500 mt-0.5">屏蔽前文独立看图抽检</div>
            </div>

            <div className="rounded-2xl bg-white border-2 border-emerald-300 p-4 flex flex-col items-center justify-center text-center">
              <div className="font-mono-num text-[46px] font-black text-emerald-600 leading-none">
                0.0%
              </div>
              <div className="text-[20px] font-black text-slate-900 mt-2">正常结果零误报</div>
              <div className="text-[14.5px] font-bold text-slate-500 mt-0.5">绝不干扰正确几何结果</div>
            </div>
          </div>

          <div className="py-2.5 px-4 rounded-xl bg-[#C2410C] text-white text-center text-[18.5px] font-black shrink-0">
            全流程 99 次独立视觉抽检 · 13 次方位存疑自动打回重算
          </div>
        </div>
      </div>

      {/* =====================================================================
          QUADRANT 04: Zero Numeric Hallucination & Offline Reproducibility
      ===================================================================== */}
      <div className="rounded-2xl overflow-hidden border-2 border-slate-200 shadow-lg bg-[#F0FDF7] flex flex-col justify-between min-h-0">
        <div className="bg-gradient-to-r from-[#059669] via-[#0D9488] to-[#047857] px-5 py-3.5 text-white flex items-center justify-between shrink-0">
          <div>
            <div className="text-[28px] font-black tracking-tight leading-none">
              输出零幻觉与离线复现
            </div>
            <div className="text-[16px] font-extrabold text-white/90 mt-1">
              逐个绑定底层计算真值 · 彻底杜绝大模型编造数字
            </div>
          </div>
          <span className="font-mono-num text-[42px] font-black text-white/30 leading-none">
            04
          </span>
        </div>

        <div className="p-4 flex-1 min-h-0 flex flex-col justify-between gap-3">
          <div className="flex-1 grid grid-cols-2 gap-4">
            <div className="rounded-2xl bg-white border-2 border-emerald-300 p-4 flex flex-col items-center justify-center text-center">
              <div className="font-mono-num text-[42px] font-black text-emerald-600 leading-none">
                1,912 / 1,912
              </div>
              <div className="text-[20px] font-black text-slate-900 mt-2">输出数字零幻觉</div>
              <div className="text-[14.5px] font-bold text-slate-500 mt-0.5">100% 溯源几何引擎真值</div>
            </div>

            <div className="rounded-2xl bg-white border-2 border-purple-200 p-4 flex flex-col items-center justify-center text-center">
              <div className="text-[42px] font-black text-[#7030A0] leading-none">100% 一致</div>
              <div className="text-[20px] font-black text-slate-900 mt-2">断网离线一键复现</div>
              <div className="text-[14.5px] font-bold text-slate-500 mt-0.5">导出模型全部闭合无破洞</div>
            </div>
          </div>

          <div className="py-2.5 px-4 rounded-xl bg-[#059669] text-white text-center text-[18.5px] font-black shrink-0">
            未绑定计算记录的数字自动拦截重写 · 确保工程审图绝对可信
          </div>
        </div>
      </div>
    </div>
  );
};
