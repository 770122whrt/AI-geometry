import React from 'react';
import { SlideShell } from '../components/layout/SlideShell';
import { CommonSlideProps } from './SlidesPart1Intro';
import { RocketDockingStage } from '../components/three/RocketDockingStage';
import { OodCleanroomViewport, OodWorkcellViewport } from '../components/three/OodGeneralizationStage';
import { AlgorithmEvaluationDashboard } from '../components/diagrams/AlgorithmEvaluationDashboard';
import authenticData from '../data/authenticData.json';

// ============================================================================
// P07 · Core Algorithm II — O(N!) -> O(M²N) Polynomial Asymmetric Registration
// ============================================================================

export const Slide07RocketAlgorithm: React.FC<CommonSlideProps> = (props) => {
  return (
    <SlideShell
      {...props}
      sectionNum="03"
      title="核心技术 ②：异形插销「定距锁角」对孔与防撞装配"
      maxSteps={3}
      takeaway="一步算准盲插：抓「两脚固定间距」0.08s 锁定旋转角，配合 4.0mm 俯视留隙与 47 步分段防撞插到底。"
    >
      <RocketDockingStage activeStep={props.step} onSelectStep={props.onStepSelect} />
    </SlideShell>
  );
};

// ============================================================================
// P08 · Zero-Code Generalization I — Cleanroom 3D + Synchronized 2D Top-Down Loupe
// ============================================================================

export const Slide08OodCleanroom: React.FC<CommonSlideProps> = (props) => {
  const repaired = props.step % 2 === 0;

  return (
    <SlideShell
      {...props}
      sectionNum="04"
      title="跨场景泛化 ①：0 改代码解「双门洁净室」"
      maxSteps={2}
      takeaway="核心引擎 0 行改动：自动拆开粘连件、检出侧门 28.5° 撞车，并保住实验台将推车移至 1.27m 安全区。"
    >
      <div className="flex flex-col h-full gap-5 min-h-0">
        {/* Top 3 High-Contrast Generalization KPI Cards */}
        <div className="grid grid-cols-3 gap-6 shrink-0">
          <div className="ref4-card px-6 py-3.5 flex items-center justify-between border-l-6 border-l-[#7030A0]">
            <div>
              <div className="text-[16px] font-bold text-slate-500">赛题外全新复杂房间</div>
              <div className="text-[21px] font-black text-slate-900">四面全封 + 双门 + 粘连件</div>
            </div>
            <span className="text-[28px] font-black text-[#7030A0]">0 行改代码</span>
          </div>

          <div className="ref4-card px-6 py-3.5 flex items-center justify-between border-l-6 border-l-rose-600">
            <div>
              <div className="text-[16px] font-bold text-slate-500">自动发现开门隐患</div>
              <div className="text-[21px] font-black text-slate-900">侧门推开 28.5° 撞上推车</div>
            </div>
            <span className="text-[28px] font-black text-rose-600">原距 0.48m</span>
          </div>

          <div className="ref4-card px-6 py-3.5 flex items-center justify-between border-l-6 border-l-emerald-600">
            <div>
              <div className="text-[16px] font-bold text-slate-500">保住实验台 · 智能挪车</div>
              <div className="text-[21px] font-black text-slate-900">两扇门全开均畅通无阻</div>
            </div>
            <span className="text-[28px] font-black text-emerald-600">净距 1.27m</span>
          </div>
        </div>

        {/* Main Grid: Left 8 Cols Real 3D Cleanroom + Right 4 Cols Crisp 2D Top-Down Floorplan Loupe */}
        <div className="grid grid-cols-12 gap-6 flex-1 min-h-0">
          <div className="col-span-8 h-full min-h-0">
            <OodCleanroomViewport activeStep={props.step} onSelectStep={props.onStepSelect} />
          </div>

          {/* Right 4 Cols: Synchronized 2D Top-Down Cleanroom Avoidance Blueprint */}
          <div className="col-span-4 ref4-card p-5 flex flex-col justify-between min-h-0">
            <div className="flex items-center justify-between shrink-0">
              <span className="text-[21px] font-black text-[#513F9D]">俯视避障局部平面图</span>
              <span className="px-3 py-1 rounded-xl bg-emerald-100 text-emerald-800 text-[16px] font-extrabold">
                双门全畅通
              </span>
            </div>

            <div className="my-3 rounded-2xl bg-[#F8FAFC] border border-slate-200 p-3 flex items-center justify-center flex-1 min-h-0">
              <svg viewBox="0 0 320 265" className="w-full h-full">
                <defs>
                  <pattern id="cadGridP8" width="20" height="20" patternUnits="userSpaceOnUse">
                    <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#E2E8F0" strokeWidth="1" />
                  </pattern>
                </defs>
                <rect width="320" height="265" rx="12" fill="url(#cadGridP8)" />

                {/* 4-Wall Closed Cleanroom Boundary */}
                <rect
                  x="26"
                  y="22"
                  width="268"
                  height="194"
                  rx="6"
                  fill="#FFFFFF"
                  stroke="#334155"
                  strokeWidth="5"
                />

                {/* Auto-Split Merged Mesh Parts: Top High Window + Right Wall Cabinet */}
                <rect x="122" y="18" width="76" height="9" rx="2" fill="#38BDF8" stroke="#0284C7" strokeWidth="2" />
                <text x="160" y="14" textAnchor="middle" fill="#0369A1" fontSize="13.5" fontWeight="900">
                  自动拆出：高窗
                </text>
                <rect x="284" y="68" width="12" height="34" rx="2" fill="#FB923C" stroke="#C2410C" strokeWidth="2" />
                <text x="256" y="90" textAnchor="middle" fill="#9A3412" fontSize="13.5" fontWeight="900">
                  壁柜
                </text>

                {/* Left Wall Side Door Sweep Arc (90 deg) */}
                <path
                  d="M 28 62 L 106 62 A 78 78 0 0 1 28 140 Z"
                  fill={repaired ? 'rgba(16,185,129,0.18)' : 'rgba(225,29,72,0.24)'}
                  stroke={repaired ? '#059669' : '#E11D48'}
                  strokeWidth="2.5"
                  strokeDasharray="5 3"
                />
                <text x="36" y="52" fill={repaired ? '#065F46' : '#BE123C'} fontSize="14.5" fontWeight="900">
                  侧门扇区
                </text>

                {/* Bottom Wall Main Door Sweep Arc (90 deg) */}
                <path
                  d="M 132 214 L 132 142 A 72 72 0 0 1 204 214 Z"
                  fill="rgba(16,185,129,0.16)"
                  stroke="#059669"
                  strokeWidth="2.5"
                  strokeDasharray="5 3"
                />
                <text x="168" y="194" textAnchor="middle" fill="#065F46" fontSize="14" fontWeight="900">
                  主门安全弧
                </text>

                {/* Locked Central Workbench */}
                <rect
                  x="124"
                  y="38"
                  width="86"
                  height="42"
                  rx="6"
                  fill="#DBEAFE"
                  stroke="#0284C7"
                  strokeWidth="2.5"
                />
                <text x="167" y="64" textAnchor="middle" fill="#0C4A6E" fontSize="14.5" fontWeight="900">
                  实验台(锁定)
                </text>

                {/* Original Colliding Cart Ghost */}
                <rect
                  x="58"
                  y="78"
                  width="46"
                  height="38"
                  rx="6"
                  fill={repaired ? 'rgba(254,205,211,0.55)' : '#FECDD3'}
                  stroke="#E11D48"
                  strokeWidth="3"
                  strokeDasharray={repaired ? '5 3' : undefined}
                />
                <text x="81" y="102" textAnchor="middle" fill="#9F1239" fontSize="14" fontWeight="900">
                  原位✗
                </text>

                {/* Relocation Arrow + Repaired Safe Cart Position */}
                {repaired && (
                  <>
                    <path
                      d="M 106 102 Q 168 124 218 128"
                      fill="none"
                      stroke="#7030A0"
                      strokeWidth="3.5"
                    />
                    <polygon points="224,129 212,121 213,135" fill="#7030A0" />

                    <rect
                      x="226"
                      y="114"
                      width="48"
                      height="40"
                      rx="6"
                      fill="#A7F3D0"
                      stroke="#059669"
                      strokeWidth="3"
                    />
                    <text x="250" y="139" textAnchor="middle" fill="#064E3B" fontSize="14.5" fontWeight="900">
                      新位✓
                    </text>
                  </>
                )}

                {/* Bottom Summary Strip Inside Blueprint */}
                <rect x="12" y="224" width="296" height="32" rx="8" fill="#ECFDF5" stroke="#059669" strokeWidth="2" />
                <text x="160" y="246" textAnchor="middle" fill="#065F46" fontSize="14.5" fontWeight="900">
                  同时避开两扇门轨迹 + 实验台 + 四面墙
                </text>
              </svg>
            </div>

            <div className="text-center text-[18.5px] font-extrabold text-[#513F9D]">
              两扇门 0°–90° 全开畅通 · 实验台保持原位零移动
            </div>
          </div>
        </div>
      </div>
    </SlideShell>
  );
};

// ============================================================================
// P09 · Zero-Code Generalization II — 8-Socket Industrial Workcell
// ============================================================================

export const Slide09OodWorkcell: React.FC<CommonSlideProps> = (props) => {
  return (
    <SlideShell
      {...props}
      sectionNum="04"
      title="跨场景泛化 ②：0 改代码解「8 孔精密工装」"
      maxSteps={2}
      takeaway="跨界工业精密夹具依然 0 改代码：自动秒拒 210mm 超差次品，从 20,160 种配法中一次盲装合格品。"
    >
      <div className="flex flex-col h-full gap-5 min-h-0">
        <div className="grid grid-cols-3 gap-6 shrink-0">
          <div className="ref4-card px-6 py-3.5 flex items-center justify-between border-l-6 border-l-rose-600">
            <div>
              <div className="text-[16px] font-bold text-slate-500">超差不良品自动拦截</div>
              <div className="text-[21px] font-black text-slate-900">210mm 次品 (底座限 168mm)</div>
            </div>
            <span className="text-[28px] font-black text-rose-600">0 搜索秒拒</span>
          </div>

          <div className="ref4-card px-6 py-3.5 flex items-center justify-between border-l-6 border-l-[#7030A0]">
            <div>
              <div className="text-[16px] font-bold text-slate-500">多孔底座唯一角度速配</div>
              <div className="text-[21px] font-black text-slate-900">8 孔底座盲装 6 销模块</div>
            </div>
            <span className="text-[30px] font-black text-[#7030A0]">20,160 选 1</span>
          </div>

          <div className="ref4-card px-6 py-3.5 flex items-center justify-between border-l-6 border-l-emerald-600">
            <div>
              <div className="text-[16px] font-bold text-slate-500">严丝合缝安全压装</div>
              <div className="text-[21px] font-black text-slate-900">旋转 +127.5° 四周均匀留隙</div>
            </div>
            <span className="text-[30px] font-black text-emerald-600">4.0 mm</span>
          </div>
        </div>

        <div className="flex-1 min-h-0">
          <OodWorkcellViewport
            activeStep={props.step}
            onSelectStep={props.onStepSelect}
            sec={authenticData.workcell_section}
          />
        </div>
      </div>
    </SlideShell>
  );
};

// ============================================================================
// P10 · Full Quantitative Benchmark & Ablation Proof Dashboard
// ============================================================================

export const Slide10EvaluationAndAblation: React.FC<CommonSlideProps> = (props) => {
  return (
    <SlideShell
      {...props}
      sectionNum="05"
      title="定量评测汇总：对照基线、跨格式一致性与数值溯源"
      maxSteps={1}
      takeaway="标准场景与 B2 同为 3/3；7 组扰动 7/7 vs 1/7 · 跨格式偏差 < 0.01mm · 16 组实盘共 2,152 个小数绑定工具记录。"
    >
      <AlgorithmEvaluationDashboard />
    </SlideShell>
  );
};
