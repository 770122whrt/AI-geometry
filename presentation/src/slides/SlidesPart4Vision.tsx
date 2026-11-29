import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { SlideShell } from '../components/layout/SlideShell';
import { CommonSlideProps } from './SlidesPart1Intro';
import { SemanticSpring3DStage } from '../components/three/SemanticSpring3DStage';
import { useDeckMeta } from '../config/deckMeta';
import { BookOpen, ChevronLeft, LayoutGrid, PlayCircle } from 'lucide-react';
import { assetUrl } from '../utils/assetUrl';

// ============================================================================
// P11 · Future Evolution I — Semantic Elastic Relation Network
// ============================================================================

export const Slide11SemanticSpring: React.FC<CommonSlideProps> = (props) => {
  const expanded = props.step % 2 === 0;

  return (
    <SlideShell
      {...props}
      sectionNum="06"
      title="后续演进 ①：「语义弹性关联」与三维注意力保持"
      maxSteps={2}
      takeaway="核心构想：将部件间的语义关系转化为弹性关联约束，局部改模自动牵动关联部件同步演化。"
    >
      <div className="grid grid-cols-12 gap-5 h-full min-h-0">
        {/* Left 5 Cols: Aesthetic 3D Room With Luminous Semantic Relation Arcs */}
        <div className="col-span-5 h-full min-h-0">
          <SemanticSpring3DStage activeStep={props.step} onSelectStep={props.onStepSelect} />
        </div>

        {/* Right 7 Cols: Clean, Jargon-Free, Giant-Font 3-Card Stack */}
        <div className="col-span-7 flex flex-col justify-between gap-3.5 h-full min-h-0">
          {/* Card 01 */}
          <div
            onClick={() => props.onStepSelect(0)}
            className={`rounded-2xl overflow-hidden border-2 flex-1 flex flex-col justify-between cursor-pointer transition-all min-h-0 bg-[#EEF5FC] ${
              expanded
                ? 'border-transparent ring-4 ring-[#0284C7] shadow-xl'
                : 'border-slate-200/90 shadow-sm hover:shadow-md'
            }`}
          >
            <div className="bg-gradient-to-r from-[#0284C7] to-[#225CAF] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <span className="text-[28px] font-black tracking-tight leading-none">
                语义即关联约束：赋予三维部件「结构记忆」
              </span>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                01
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-sky-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#0369A1] pt-0.5">① 自身保形约束</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-sky-100/80 flex items-center justify-center px-2 text-[18.5px] font-black text-slate-900 whitespace-nowrap">
                  圆窗与孔洞始终保持正圆
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-purple-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#7030A0] pt-0.5">② 跨件弹性关联</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-purple-100/80 flex items-center justify-center px-2 text-[18.5px] font-black text-slate-900 whitespace-nowrap">
                  窗随墙居中 · 画随墙平移
                </div>
              </div>

              <div className="rounded-xl bg-[#0284C7] text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[23px] font-black pt-0.5">③ 智能解耦无关项</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[18.5px] font-black text-white whitespace-nowrap">
                  AI 自动区分需不需要联动
                </div>
              </div>
            </div>
          </div>

          {/* Card 02 */}
          <div className="rounded-2xl overflow-hidden border-2 border-slate-200/90 shadow-md bg-[#F3EFFC] flex-1 flex flex-col justify-between min-h-0">
            <div className="bg-gradient-to-r from-[#7030A0] to-[#513F9D] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <span className="text-[28px] font-black tracking-tight leading-none">
                用「关联牵引」锁住注意力：改一处自动顾全局
              </span>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                02
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-purple-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#513F9D] pt-0.5">① 相对比例定位</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-purple-100/80 flex items-center justify-center px-2 text-[18.5px] font-black text-slate-900 whitespace-nowrap">
                  记相对比例 · 告别坐标漂移
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-amber-300 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-amber-700 pt-0.5">② 改动牵动邻件</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-amber-100/80 flex items-center justify-center px-2 text-[18.5px] font-black text-amber-950 whitespace-nowrap">
                  拉宽墙体立即提醒相连部件
                </div>
              </div>

              <div className="rounded-xl bg-[#513F9D] text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[23px] font-black pt-0.5">③ 顺着关系修复</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[18.5px] font-black text-white whitespace-nowrap">
                  精准联动调整 · 不漏改相邻件
                </div>
              </div>
            </div>
          </div>

          {/* Card 03 */}
          <div
            onClick={() => props.onStepSelect(1)}
            className={`rounded-2xl overflow-hidden border-2 flex-1 flex flex-col justify-between cursor-pointer transition-all min-h-0 bg-[#EBFBF3] ${
              !expanded
                ? 'border-transparent ring-4 ring-emerald-600 shadow-xl'
                : 'border-slate-200/90 shadow-sm hover:shadow-md'
            }`}
          >
            <div className="bg-gradient-to-r from-[#059669] to-[#0D9488] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <span className="text-[28px] font-black tracking-tight leading-none">
                相比现有三维编辑路线的核心突破
              </span>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                03
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-emerald-300 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-emerald-800 pt-0.5">跳出固定工具集</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-emerald-100/80 flex items-center justify-center px-2 text-[18.5px] font-black text-slate-900 whitespace-nowrap">
                  无需人为穷举预设函数
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-sky-300 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#0284C7] pt-0.5">多轮编辑不失忆</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-sky-100/80 flex items-center justify-center px-2 text-[18.5px] font-black text-slate-900 whitespace-nowrap">
                  连续改尺寸始终保持结构完整
                </div>
              </div>

              <div className="rounded-xl bg-emerald-600 text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[23px] font-black pt-0.5">纯三维原生感知</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[18.5px] font-black text-white whitespace-nowrap">
                  摆脱二维三视图截图依赖
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </SlideShell>
  );
};

// ============================================================================
// P12 · Future Evolution II — Relation-Guided RL (GRPO) & Industrial Impact
// ============================================================================

export const Slide12GrpoPostTraining: React.FC<CommonSlideProps> = (props) => {
  const [selectedRollout, setSelectedRollout] = useState<number>(2);

  const rollouts = [
    {
      id: '候选 A',
      title: '全局直接拉伸顶点',
      issue: '圆窗拉成椭圆 · 构件穿模破洞',
      scoreText: '关联严重违背',
      reward: '淘汰 ✗',
      barPct: 88,
      barCls: 'bg-rose-500',
      cardCls: 'border-rose-300 bg-rose-50/75',
      badgeCls: 'bg-rose-600 text-white',
    },
    {
      id: '候选 B',
      title: '只改主墙体漏改邻件',
      issue: '窗户偏离中心 · 挂画悬空脱节',
      scoreText: '存在残余偏差',
      reward: '淘汰 ✗',
      barPct: 46,
      barCls: 'bg-amber-500',
      cardCls: 'border-amber-300 bg-amber-50/75',
      badgeCls: 'bg-amber-600 text-white',
    },
    {
      id: '候选 C',
      title: '保持关联约束的级联代码',
      issue: '圆窗保圆居中 · 挂画随墙贴合',
      scoreText: '关联完美保持',
      reward: '高分强化 ✓',
      barPct: 100,
      barCls: 'bg-emerald-500',
      cardCls: 'border-emerald-400 bg-emerald-50/90',
      badgeCls: 'bg-emerald-600 text-white',
    },
  ];

  return (
    <SlideShell
      {...props}
      sectionNum="06"
      title="后续演进 ②：几何反馈强化学习（GRPO）与工业落点"
      maxSteps={3}
      takeaway="后训练闭环：以几何引擎算出的「关联保持度与零穿模指标」作为自动奖励，让大模型内化三维级联编辑能力。"
    >
      <div className="grid grid-cols-12 gap-5 h-full min-h-0">
        {/* Left 5 Cols: Clean, Symbol-Free GRPO Reward Closed-Loop Board */}
        <div className="col-span-5 rounded-2xl overflow-hidden border-2 border-slate-200 shadow-lg bg-[#F5F3FC] flex flex-col justify-between min-h-0">
          <div className="bg-gradient-to-r from-[#513F9D] via-[#7030A0] to-[#3B1B7A] px-5 py-3.5 text-white shrink-0">
            <div className="text-[26px] font-black tracking-tight leading-none">
              几何引擎充当奖励器的强化学习闭环
            </div>
            <div className="text-[15.5px] font-extrabold text-purple-100 mt-1">
              用连续精准的关联保持打分，替代粗糙的 0 / 1 成败信号
            </div>
          </div>

          <div className="p-3.5 flex-1 flex flex-col justify-between gap-2.5 min-h-0">
            <div className="rounded-xl bg-white border-2 border-purple-200 px-3.5 py-2 text-center shrink-0">
              <div className="text-[16px] font-extrabold text-slate-600">
                自然语言指令：“将空间加宽并保持门窗与挂件合理布局”
              </div>
              <div className="text-[19px] font-black text-[#513F9D] mt-0.5">
                ⬇ 模型并行生成多组参数化编辑代码
              </div>
            </div>

            <div className="flex-1 flex flex-col justify-between gap-2 min-h-0">
              {rollouts.map((r, idx) => {
                const active = selectedRollout === idx;
                return (
                  <div
                    key={r.id}
                    onClick={() => setSelectedRollout(idx)}
                    className={`flex-1 rounded-xl border-2 px-3.5 py-2 flex flex-col justify-center cursor-pointer transition-all ${
                      r.cardCls
                    } ${active ? 'ring-3 ring-[#7030A0] shadow-md' : 'opacity-92 hover:opacity-100'}`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[19px] font-black text-slate-900">
                        {r.id}：{r.title}
                      </span>
                      <span className={`px-2.5 py-0.5 rounded-lg text-[15px] font-black ${r.badgeCls}`}>
                        {r.reward}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[15.5px] font-extrabold text-slate-700 mt-1">
                      <span>{r.issue}</span>
                      <span className="font-black text-[#513F9D]">{r.scoreText}</span>
                    </div>
                    <div className="h-2.5 w-full bg-white/90 rounded-full overflow-hidden border border-slate-200 mt-1.5">
                      <div className={`h-full ${r.barCls} rounded-full`} style={{ width: `${r.barPct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="rounded-xl bg-[#3B1B7A] text-white px-4 py-2.5 text-center shrink-0">
              <div className="text-[15px] font-extrabold text-purple-200">
                几何引擎自动验证打分（无需人工标注推理步骤）
              </div>
              <div className="text-[19px] font-black text-amber-300 mt-0.5">
                综合奖励 = 目标达成 − 破面穿模惩罚 − 关联违背偏差
              </div>
            </div>
          </div>
        </div>

        {/* Right 7 Cols: 3 Giant-Font 参考4 Colored Ribbon Cards */}
        <div className="col-span-7 flex flex-col justify-between gap-3.5 h-full min-h-0">
          {/* Card 01 */}
          <div className="rounded-2xl overflow-hidden border-2 border-slate-200/90 shadow-md bg-[#F3EFFC] flex-1 flex flex-col justify-between min-h-0">
            <div className="bg-gradient-to-r from-[#7030A0] to-[#513F9D] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <span className="text-[28px] font-black tracking-tight leading-none">
                动作升级：从「调固定工具」到「写参数化代码」
              </span>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                01
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-purple-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#513F9D] pt-0.5">① 局部网格反编译</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-purple-100/80 flex items-center justify-center px-2 text-[18px] font-black text-slate-900 whitespace-nowrap">
                  待改区域转可读 CAD 代码
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-sky-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#0369A1] pt-0.5">② 三层动作降维</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-sky-100/80 flex items-center justify-center px-2 text-[18px] font-black text-slate-900 whitespace-nowrap">
                  选耦合 ➔ 锁轴线 ➔ 算数值
                </div>
              </div>

              <div className="rounded-xl bg-[#513F9D] text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[23px] font-black pt-0.5">③ 释放代码先验</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[18px] font-black text-white whitespace-nowrap">
                  任意孔槽圆角阵列直接操纵
                </div>
              </div>
            </div>
          </div>

          {/* Card 02 */}
          <div className="rounded-2xl overflow-hidden border-2 border-slate-200/90 shadow-md bg-[#EEF5FC] flex-1 flex flex-col justify-between min-h-0">
            <div className="bg-gradient-to-r from-[#0284C7] to-[#225CAF] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <span className="text-[28px] font-black tracking-tight leading-none">
                训练升级：连续几何反馈内化「三维空间直觉」
              </span>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                02
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-sky-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#0369A1] pt-0.5">① 连续打分引导</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-sky-100/80 flex items-center justify-center px-2 text-[18px] font-black text-slate-900 whitespace-nowrap">
                  精确偏差打分替代 0/1 成败
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-purple-200 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#7030A0] pt-0.5">② 动手前预演后果</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-purple-100/80 flex items-center justify-center px-2 text-[18px] font-black text-slate-900 whitespace-nowrap">
                  训练动手前预判连锁碰撞
                </div>
              </div>

              <div className="rounded-xl bg-[#0284C7] text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[23px] font-black pt-0.5">③ 多轮蒸馏单轮</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[18px] font-black text-white whitespace-nowrap">
                  一次写出全局协调编辑代码
                </div>
              </div>
            </div>
          </div>

          {/* Card 03 */}
          <div className="rounded-2xl overflow-hidden border-2 border-slate-200/90 shadow-md bg-[#EBFBF3] flex-1 flex flex-col justify-between min-h-0">
            <div className="bg-gradient-to-r from-[#059669] to-[#0D9488] px-5 py-3 text-white flex items-center justify-between shrink-0">
              <span className="text-[28px] font-black tracking-tight leading-none">
                工程落点：从工业 CAD 改型到机器人具身装配
              </span>
              <span className="font-mono-num text-[38px] font-black text-white/35 leading-none">
                03
              </span>
            </div>

            <div className="p-3 flex-1 grid grid-cols-3 gap-3 items-stretch min-h-0">
              <div className="rounded-xl bg-white border-2 border-emerald-300 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-emerald-800 pt-0.5">机械 CAD 改型</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-emerald-100/80 flex items-center justify-center px-2 text-[18px] font-black text-slate-900 whitespace-nowrap">
                  无源码零件保壁厚级联改
                </div>
              </div>

              <div className="rounded-xl bg-white border-2 border-sky-300 p-2.5 flex flex-col justify-between text-center">
                <div className="text-[23px] font-black text-[#0284C7] pt-0.5">建筑 BIM 审改</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-sky-100/80 flex items-center justify-center px-2 text-[18px] font-black text-slate-900 whitespace-nowrap">
                  跨格式建筑模型合规调优
                </div>
              </div>

              <div className="rounded-xl bg-emerald-600 text-white p-2.5 flex flex-col justify-between text-center shadow-xs">
                <div className="text-[23px] font-black pt-0.5">具身装配合成</div>
                <div className="flex-1 mt-1.5 rounded-lg bg-white/20 flex items-center justify-center px-2 text-[18px] font-black text-white whitespace-nowrap">
                  保护运动约束合成零穿模轨迹
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </SlideShell>
  );
};

// ============================================================================
// P13 · Clean 参考4.pptx Closing Slide (With Full Back & Overview Navigation!)
// ============================================================================

export const Slide12Closing: React.FC<CommonSlideProps> = ({
  slideIndex,
  totalSlides,
  onPrevSlide,
  onOpenOverview,
  onOpenAppendix,
}) => {
  const { meta, setEditorOpen } = useDeckMeta();

  return (
    <div className="w-[1600px] h-[900px] relative overflow-hidden bg-[#2E1352] text-white select-none shadow-2xl flex flex-col justify-between">
      <img
        src={assetUrl('/brand/closing_purple_wave.png')}
        alt="Tsinghua Closing Backdrop"
        className="absolute inset-0 w-full h-full object-cover opacity-95 pointer-events-none"
      />
      <div
        className="absolute inset-0 pointer-events-none"
        style={{
          background:
            'radial-gradient(85% 85% at 30% 35%, rgba(49, 18, 92, 0.2) 0%, rgba(16, 12, 42, 0.58) 100%)',
        }}
      />

      <div className="relative z-10 px-20 pt-14 flex items-center justify-between">
        <img
          src={assetUrl('/brand/tsinghua_sigs_white.png')}
          alt="清华大学深圳国际研究生院"
          className="h-16 w-auto object-contain"
        />

        <div className="flex items-center gap-3">
          <button
            onClick={() => {
              window.location.hash = '#video?mode=full&theme=light-tsinghua';
            }}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-2xl bg-amber-400/20 hover:bg-amber-400/35 border border-amber-300/60 text-amber-100 text-[19px] font-bold backdrop-blur-md transition-all cursor-pointer"
          >
            <PlayCircle className="w-5 h-5 text-amber-300" />
            10题动态演算台
          </button>

          <button
            onClick={onPrevSlide}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-2xl bg-white/15 hover:bg-white/25 border border-white/30 text-[19px] font-bold backdrop-blur-md transition-all cursor-pointer"
          >
            <ChevronLeft className="w-5 h-5" />
            返回上一页
          </button>

          <button
            onClick={onOpenOverview}
            title="总览 (G)"
            className="p-2.5 rounded-2xl bg-white/15 hover:bg-white/25 border border-white/30 text-white backdrop-blur-md transition-all cursor-pointer"
          >
            <LayoutGrid className="w-5 h-5" />
          </button>

          <button
            onClick={onOpenAppendix}
            className="inline-flex items-center gap-2.5 px-5 py-2.5 rounded-2xl bg-white/15 hover:bg-white/25 border border-white/30 text-[20px] font-bold backdrop-blur-md transition-all cursor-pointer"
          >
            <BookOpen className="w-5 h-5 text-amber-300" />
            深度技术与复杂度备查 (A)
          </button>
        </div>
      </div>

      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        className="relative z-10 px-20 pb-20 max-w-4xl space-y-8"
      >
        <div className="space-y-3">
          <h1 className="text-[76px] font-black tracking-tight leading-none text-white">
            Thanks for Listening
          </h1>
          <p className="text-[30px] text-purple-100/90 font-bold">敬请批评指正 · Q&amp;A</p>
        </div>

        <div
          onClick={() => setEditorOpen(true)}
          className="space-y-2.5 text-purple-100 pt-4 cursor-pointer"
        >
          <div className="text-[32px] font-extrabold text-white">{meta.affiliation}</div>
          <div className="text-[26px] font-bold">
            汇报人：{meta.presenter}
            <span className="mx-5 opacity-40">|</span>
            {meta.dateText}
          </div>
        </div>
      </motion.div>

      <div className="absolute bottom-5 right-9 z-20 flex items-center gap-2 rounded-2xl bg-white/16 hover:bg-white/24 border border-white/30 backdrop-blur-md px-4 py-2 shadow-lg">
        <button
          onClick={onPrevSlide}
          className="flex items-center gap-1 px-2 py-1 rounded-lg hover:bg-white/15 text-white font-extrabold text-[19px] transition-colors cursor-pointer"
        >
          <ChevronLeft className="w-5 h-5" />
          上一页
        </button>
        <span className="text-[19px] font-extrabold text-purple-100 min-w-[68px] text-center border-l border-white/25 pl-3">
          {slideIndex + 1} / {totalSlides}
        </span>
      </div>

      <div className="h-2" />
    </div>
  );
};
