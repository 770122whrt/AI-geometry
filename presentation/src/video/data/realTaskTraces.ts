// Auto-extracted from authentic live traces in evidence/final_live_glb/
export interface FeaturedToolCall {
  callId: string;
  turn: number;
  tool: string;
  args: string;
  result: string;
  hash: string;
}

export interface RealTaskTraceSummary {
  taskKey: string;
  displayTitle: string;
  turns: number;
  toolCalls: number;
  visionChecks: number;
  verifiedNumbers: number;
  citations: number;
  visionVerdict: string;
  featuredCalls: FeaturedToolCall[];
}

export const GLOBAL_LIVE_STATS = {
  "totalRuns": 14,
  "passedRuns": 14,
  "totalTasks": 10,
  "totalTurns": 312,
  "totalToolCalls": 413,
  "totalVisionChecks": 38,
  "totalVerifiedNumbers": 1631
} as const;

export const REAL_TASK_TRACES: Record<string, RealTaskTraceSummary> = {
  "t01": {
    "taskKey": "t01",
    "displayTitle": "Task 01 · 空间方位与 90° 旋转不变性",
    "turns": 23,
    "toolCalls": 36,
    "visionChecks": 2,
    "verifiedNumbers": 147,
    "citations": 80,
    "visionVerdict": "Agree (6/6)",
    "featuredCalls": [
      {
        "callId": "call_01_ZBWg",
        "turn": 4,
        "tool": "measure_relation",
        "args": "branch_id='main', part_a='p15', part_b='p12'",
        "result": "branch_id='main', part_a='p15', part_b='p12'",
        "hash": "b2f831630b"
      },
      {
        "callId": "call_00_RttP",
        "turn": 6,
        "tool": "inspect_slab_features",
        "args": "branch_id='main', part_id='p05', mode='openings'",
        "result": "branch_id='main', part_id='p05', mode='openings'",
        "hash": "ef3ad68075"
      },
      {
        "callId": "call_01_XOgI",
        "turn": 6,
        "tool": "slice_section",
        "args": "branch_id='main', part_ids=['p12', 'p05'], height_m=1.000",
        "result": "mode='slice_at_height', branch_id='main', h_world_m=1.000",
        "hash": "e4bea3be6c"
      },
      {
        "callId": "call_00_yFh0",
        "turn": 13,
        "tool": "fork_branch",
        "args": "from_branch='main', new_branch='rot90', note='Rotate entire ro…",
        "result": "branch_id='rot90', parent='main', note='Rotate entire room ",
        "hash": "76a5f2280b"
      },
      {
        "callId": "call_00_oAGr",
        "turn": 14,
        "tool": "transform_parts",
        "args": "axis_world=[0, 1, 0], branch_id='rot90', part_ids=['p01', 'p02…",
        "result": "branch_id='rot90', rotation_deg=90.000, pivot_world_m=[4.6, 0.0,…",
        "hash": "129634e345"
      }
    ]
  },
  "t02": {
    "taskKey": "t02",
    "displayTitle": "Task 02 · 球方五位体积与面接触辨析",
    "turns": 22,
    "toolCalls": 38,
    "visionChecks": 4,
    "verifiedNumbers": 180,
    "citations": 119,
    "visionVerdict": "Agree (11/11)",
    "featuredCalls": [
      {
        "callId": "call_00_Sbpo",
        "turn": 2,
        "tool": "inspect_part",
        "args": "branch_id='main', part_ids=['p11', 'p17']",
        "result": "branch_id='main', part_count=2, parts=[{'branch_id': 'main', 'pa…",
        "hash": "32d3f2121c"
      },
      {
        "callId": "call_00_QcRv",
        "turn": 4,
        "tool": "measure_relation",
        "args": "branch_id='main', part_a='p17', part_b='p11'",
        "result": "branch_id='main', part_a='p17', part_b='p11'",
        "hash": "215af42860"
      },
      {
        "callId": "call_01_3cDV",
        "turn": 4,
        "tool": "fork_branch",
        "args": "from_branch='main', new_branch='d000', note='sphere center at …",
        "result": "branch_id='d000', parent='main', note='sphere center at di",
        "hash": "a381d2062b"
      },
      {
        "callId": "call_00_XItX",
        "turn": 5,
        "tool": "transform_parts",
        "args": "branch_id='d000', part_ids=['p17'], translation_world_m=[3.05,…",
        "result": "branch_id='d000', rotation_deg=0.000, pivot_world_m=None",
        "hash": "a6c05ef913"
      },
      {
        "callId": "call_00_lOc5",
        "turn": 8,
        "tool": "visual_check",
        "args": "image_path='views/d075_iso.png', claims=['The sphere partially…",
        "result": "status='ok', model='deepseek-flash', image_path='views/d075_iso.…",
        "hash": "b1148c97e3"
      }
    ]
  },
  "t03": {
    "taskKey": "t03",
    "displayTitle": "Task 03 · 房间净尺寸扣重与球水平截面",
    "turns": 36,
    "toolCalls": 36,
    "visionChecks": 5,
    "verifiedNumbers": 170,
    "citations": 106,
    "visionVerdict": "10 一致 / 3 几何终裁",
    "featuredCalls": [
      {
        "callId": "call_00_QssK",
        "turn": 1,
        "tool": "list_parts",
        "args": "branch_id='main'",
        "result": "branch_id='main', group_id=None, up_axis=[-0.0, 1.0, -0.0]",
        "hash": "7fb773b3c6"
      },
      {
        "callId": "call_00_6o9c",
        "turn": 2,
        "tool": "inspect_part",
        "args": "branch_id='main', part_ids=['p11', 'p17']",
        "result": "branch_id='main', part_count=2, parts=[{'branch_id': 'main', 'pa…",
        "hash": "32d3f2121c"
      },
      {
        "callId": "call_00_3g0m",
        "turn": 3,
        "tool": "slice_section",
        "args": "branch_id='main', part_ids=['p17'], target_area_m2=1.000",
        "result": "mode='solve_height_for_ar, branch_id='main', part_id='p17'",
        "hash": "ec9701cf6a"
      },
      {
        "callId": "call_01_Mt8f",
        "turn": 3,
        "tool": "render_view",
        "args": "branch_id='main', part_ids=['p11', 'p17'], view_type='iso'",
        "result": "branch_id='main', view_type='iso', image_path='views/main_iso.pn…",
        "hash": "c0c27bec72"
      },
      {
        "callId": "call_00_DxeA",
        "turn": 5,
        "tool": "visual_check",
        "args": "image_path='views/main_iso.png', claims=['The image shows exac…",
        "result": "status='ok', model='deepseek-flash', image_path='views/main_iso.…",
        "hash": "ff907540af"
      }
    ]
  },
  "t04": {
    "taskKey": "t04",
    "displayTitle": "Task 04 · 家具四项审查与改写鲁棒",
    "turns": 15,
    "toolCalls": 17,
    "visionChecks": 2,
    "verifiedNumbers": 98,
    "citations": 56,
    "visionVerdict": "Agree (5/5)",
    "featuredCalls": [
      {
        "callId": "call_00_q4GE",
        "turn": 2,
        "tool": "build_scene_graph",
        "args": "branch_id='main', auto_infer_room=True",
        "result": "branch_id='main', room_group_id='g1', enclosure_group_id='g1'",
        "hash": "83580523e8"
      },
      {
        "callId": "call_00_CaUK",
        "turn": 4,
        "tool": "evaluate_constraints",
        "args": "branch_id='main', rules=['furniture_count', , min_furniture_co…",
        "result": "branch_id='main', all_pass=False, min_furniture_count=1",
        "hash": "07730cabb4"
      },
      {
        "callId": "call_01_LvM5",
        "turn": 4,
        "tool": "measure_relation",
        "args": "part_a='p15', part_b='p05', branch_id='main'",
        "result": "branch_id='main', part_a='p15', part_b='p05'",
        "hash": "943df7f99c"
      },
      {
        "callId": "call_00_H6J6",
        "turn": 5,
        "tool": "slice_section",
        "args": "part_ids=['p15'], branch_id='main', height_m=0.100",
        "result": "mode='slice_at_height', branch_id='main', h_world_m=0.100",
        "hash": "b529302f3d"
      },
      {
        "callId": "call_00_xjRL",
        "turn": 6,
        "tool": "inspect_slab_features",
        "args": "part_id='p05', mode='openings', branch_id='main'",
        "result": "branch_id='main', part_id='p05', mode='openings'",
        "hash": "ef3ad68075"
      }
    ]
  },
  "t05": {
    "taskKey": "t05",
    "displayTitle": "Task 05 · 多分支比选与窄房避障修复",
    "turns": 40,
    "toolCalls": 50,
    "visionChecks": 3,
    "verifiedNumbers": 169,
    "citations": 107,
    "visionVerdict": "Agree (8/8)",
    "featuredCalls": [
      {
        "callId": "call_00_VvHK",
        "turn": 4,
        "tool": "fork_branch",
        "args": "from_branch='main', new_branch='pos1', note='chair at u=0.70, …",
        "result": "branch_id='pos1', parent='main', note='chair at u=0.70, v=",
        "hash": "1c1678e00e"
      },
      {
        "callId": "call_00_Hjpr",
        "turn": 5,
        "tool": "transform_parts",
        "args": "branch_id='pos1', part_ids=['p15'], place_center_uv_m=[0.7, 1.…",
        "result": "branch_id='pos1', rotation_deg=0.000, pivot_world_m=None",
        "hash": "af50b25437"
      },
      {
        "callId": "call_00_HGdN",
        "turn": 6,
        "tool": "evaluate_constraints",
        "args": "branch_id='pos1', rules=['furniture_count', , min_furniture_co…",
        "result": "branch_id='pos1', all_pass=False, min_furniture_count=1",
        "hash": "98a7e3f53a"
      },
      {
        "callId": "call_00_dP29",
        "turn": 10,
        "tool": "measure_relation",
        "args": "branch_id='pos2', part_a='p15', part_b='p12'",
        "result": "branch_id='pos2', part_a='p15', part_b='p12'",
        "hash": "0a32078ffa"
      },
      {
        "callId": "call_00_ISGD",
        "turn": 12,
        "tool": "sweep_collision",
        "args": "branch_id='disp_pos2', moving_part_ids=['p15'], obstacle_part_…",
        "result": "collision_free=True, collision_step_count=0, first_collision_dis…",
        "hash": "adb6cc0246"
      }
    ]
  },
  "t06": {
    "taskKey": "t06",
    "displayTitle": "Task 06 · 墙-窗-地四态级联改模",
    "turns": 32,
    "toolCalls": 35,
    "visionChecks": 3,
    "verifiedNumbers": 129,
    "citations": 103,
    "visionVerdict": "7 一致 / 1 几何终裁",
    "featuredCalls": [
      {
        "callId": "call_00_GKOf",
        "turn": 4,
        "tool": "fork_branch",
        "args": "from_branch='main', new_branch='t06', note='Task 06 continuous…",
        "result": "branch_id='t06', parent='main', note='Task 06 continuous ",
        "hash": "3ddc337251"
      },
      {
        "callId": "call_01_vDjR",
        "turn": 6,
        "tool": "evaluate_constraints",
        "args": "branch_id='t06', rules=['furniture_count', , min_door_clearanc…",
        "result": "branch_id='t06', all_pass=False, min_furniture_count=1",
        "hash": "f907cd3cc6"
      },
      {
        "callId": "call_00_aLhC",
        "turn": 10,
        "tool": "slice_section",
        "args": "part_ids=['p03'], branch_id='t06', height_m=0.060",
        "result": "mode='slice_at_height', branch_id='t06', h_world_m=0.060",
        "hash": "208ba30c5a"
      },
      {
        "callId": "call_01_7USH",
        "turn": 12,
        "tool": "measure_relation",
        "args": "branch_id='t06', part_a='p14', part_b='p01'",
        "result": "branch_id='t06', part_a='p14', part_b='p01'",
        "hash": "0d51ccd788"
      },
      {
        "callId": "call_01_B1fw",
        "turn": 13,
        "tool": "inspect_slab_features",
        "args": "branch_id='t06', mode='openings', part_id='p08'",
        "result": "branch_id='t06', part_id='p08', mode='openings'",
        "hash": "b70c4f0e9c"
      }
    ]
  },
  "t07": {
    "taskKey": "t07",
    "displayTitle": "Task 07 · 长方体拉高与球底切平封口",
    "turns": 18,
    "toolCalls": 20,
    "visionChecks": 3,
    "verifiedNumbers": 96,
    "citations": 59,
    "visionVerdict": "6 一致 / 1 几何终裁",
    "featuredCalls": [
      {
        "callId": "call_00_0OWK",
        "turn": 2,
        "tool": "inspect_part",
        "args": "branch_id='main', part_ids=['p11', 'p17']",
        "result": "branch_id='main', part_count=2, parts=[{'branch_id': 'main', 'pa…",
        "hash": "32d3f2121c"
      },
      {
        "callId": "call_00_h9iz",
        "turn": 3,
        "tool": "fork_branch",
        "args": "from_branch='main', new_branch='b1', note='raise cube top face",
        "result": "branch_id='b1', parent='main', note='raise cube top face",
        "hash": "b696c181a9"
      },
      {
        "callId": "call_00_fVe6",
        "turn": 6,
        "tool": "inspect_slab_features",
        "args": "part_id='p17', branch_id='b2', mode='auto'",
        "result": "branch_id='b2', part_id='p17', mode='auto'",
        "hash": "f1572c574f"
      },
      {
        "callId": "call_00_YBAW",
        "turn": 7,
        "tool": "slice_section",
        "args": "part_ids=['p17'], branch_id='b2', height_m=0.500",
        "result": "mode='slice_at_height', branch_id='b2', h_world_m=0.500",
        "hash": "d9864d92b0"
      },
      {
        "callId": "call_00_KoFL",
        "turn": 9,
        "tool": "visual_check",
        "args": "image_path='views/b1_iso.png', claims=['左側的長方體比右側的球體更高', '長方體的…",
        "result": "status='ok', model='deepseek-flash', image_path='views/b1_iso.pn…",
        "hash": "3350dc5da9"
      }
    ]
  },
  "t08": {
    "taskKey": "t08",
    "displayTitle": "Task 08 · 铰链反推与 0°–90° 连续扫掠",
    "turns": 37,
    "toolCalls": 38,
    "visionChecks": 2,
    "verifiedNumbers": 138,
    "citations": 77,
    "visionVerdict": "Agree (6/6)",
    "featuredCalls": [
      {
        "callId": "call_01_xW7i",
        "turn": 4,
        "tool": "slice_section",
        "args": "part_ids=['p12', 'p02', 'p05', branch_id='main', height_m=1.00…",
        "result": "mode='slice_at_height', branch_id='main', h_world_m=1.000",
        "hash": "0dd6485e19"
      },
      {
        "callId": "call_00_v3JH",
        "turn": 5,
        "tool": "inspect_slab_features",
        "args": "branch_id='main', part_id='p05', mode='openings'",
        "result": "branch_id='main', part_id='p05', mode='openings'",
        "hash": "ef3ad68075"
      },
      {
        "callId": "call_00_UkkR",
        "turn": 7,
        "tool": "fork_branch",
        "args": "from_branch='main', new_branch='state1', note='chair kept at o…",
        "result": "branch_id='state1', parent='main', note='chair kept at origi",
        "hash": "6a1f3c4815"
      },
      {
        "callId": "call_00_VcLb",
        "turn": 8,
        "tool": "transform_parts",
        "args": "branch_id='state2', part_ids=['p15'], place_center_uv_m=[0.55,…",
        "result": "branch_id='state2', rotation_deg=0.000, pivot_world_m=None",
        "hash": "123d2b3d2a"
      },
      {
        "callId": "call_00_Dn2u",
        "turn": 10,
        "tool": "sweep_collision",
        "args": "branch_id='state1', moving_part_ids=['p12', 'p02'], obstacle_p…",
        "result": "error='validation_error', errors=[{'type': 'less_than_equal', 'l…",
        "hash": "b716ed201d"
      }
    ]
  },
  "t09": {
    "taskKey": "t09",
    "displayTitle": "Task 09 · 零元数据纯几何盲识件",
    "turns": 19,
    "toolCalls": 53,
    "visionChecks": 3,
    "verifiedNumbers": 121,
    "citations": 69,
    "visionVerdict": "6 一致 / 3 几何终裁",
    "featuredCalls": [
      {
        "callId": "call_00_VXiz",
        "turn": 3,
        "tool": "inspect_slab_features",
        "args": "part_id='p05', mode='openings', branch_id='main'",
        "result": "branch_id='main', part_id='p05', mode='openings'",
        "hash": "ef3ad68075"
      },
      {
        "callId": "call_00_dLNF",
        "turn": 4,
        "tool": "query_slab_contact",
        "args": "branch_id='main', slab_id='p05', target_id='p04'",
        "result": "target_id='p04', slab_id='p05', surface_gap_m=0.000",
        "hash": "21c10d03f3"
      },
      {
        "callId": "call_01_8IyO",
        "turn": 5,
        "tool": "measure_relation",
        "args": "branch_id='main', part_a='p02', part_b='p12'",
        "result": "branch_id='main', part_a='p02', part_b='p12'",
        "hash": "6852ab21a5"
      },
      {
        "callId": "call_00_c0DX",
        "turn": 16,
        "tool": "slice_section",
        "args": "branch_id='main', height_m=0.500, part_ids=['p03', 'p15']",
        "result": "mode='slice_at_height', branch_id='main', h_world_m=0.500",
        "hash": "23a1b4765f"
      },
      {
        "callId": "call_01_HOFe",
        "turn": 16,
        "tool": "evaluate_constraints",
        "args": "branch_id='main', min_door_clearance_m=1.000, min_furniture_co…",
        "result": "branch_id='main', all_pass=False, min_furniture_count=1",
        "hash": "ca963a12c9"
      }
    ]
  },
  "t10": {
    "taskKey": "t10",
    "displayTitle": "Task 10 · 火箭非对称三插脚盲对接",
    "turns": 27,
    "toolCalls": 32,
    "visionChecks": 4,
    "verifiedNumbers": 143,
    "citations": 75,
    "visionVerdict": "8 一致 / 2 几何终裁",
    "featuredCalls": [
      {
        "callId": "call_01_6gm5",
        "turn": 2,
        "tool": "inspect_slab_features",
        "args": "branch_id='main', part_id='p11', mode='recessed_sockets'",
        "result": "branch_id='main', part_id='p11', mode='recessed_sockets'",
        "hash": "de56a1b722"
      },
      {
        "callId": "call_00_lITx",
        "turn": 5,
        "tool": "annotate_part",
        "args": "target_id='p13', label='rocket', assembly='launch assembly'",
        "result": "target_id='p13', source_part_id='p13', is_subregion=False",
        "hash": "ce8162fa7f"
      },
      {
        "callId": "call_02_N8K0",
        "turn": 5,
        "tool": "fork_branch",
        "args": "from_branch='main', new_branch='dock', note='Rocket p13 dockin…",
        "result": "branch_id='dock', parent='main', note='Rocket p13 docking ",
        "hash": "cec374b137"
      },
      {
        "callId": "call_00_QUP6",
        "turn": 8,
        "tool": "sweep_collision",
        "args": "branch_id='dock', moving_part_ids=['p13'], obstacle_part_ids=[…",
        "result": "collision_free=True, collision_step_count=0, first_collision_dis…",
        "hash": "3cdaa7f11b"
      },
      {
        "callId": "call_00_Z6vT",
        "turn": 10,
        "tool": "slice_section",
        "args": "branch_id='dock', part_ids=['p13', 'p18'], height_m=0.385",
        "result": "mode='slice_at_height', branch_id='dock', h_world_m=0.385",
        "hash": "284a339c14"
      }
    ]
  }
};
