export type VideoThemeId = 'dark-hud' | 'light-tsinghua';

export interface VideoThemeTokens {
  id: VideoThemeId;
  canvasBg: string;
  canvasGridCss: string;
  topBarBg: string;
  topBarBorder: string;
  topBarText: string;
  chipPendingBg: string;
  chipPendingText: string;
  chipActiveBg: string;
  chipActiveText: string;
  chipDoneBg: string;
  chipDoneText: string;
  panelBg: string;
  panelBorder: string;
  cardHeaderGrad1: string;
  cardHeaderGrad2: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  codeRowBg: string;
  codeRowActiveBg: string;
  codeRowBorder: string;
  accentCyan: string;
  accentPurple: string;
  accentEmerald: string;
  accentAmber: string;
  subtitleBg: string;
  subtitleBorder: string;
  subtitleText: string;
  threeBg: string;
  threeGridCell: string;
  threeGridSection: string;
  wallColor: string;
  wallEdge: string;
}

export const VIDEO_THEMES: Record<VideoThemeId, VideoThemeTokens> = {
  'dark-hud': {
    id: 'dark-hud',
    canvasBg: '#060B18',
    canvasGridCss:
      'radial-gradient(circle at 28% 35%, rgba(56, 189, 248, 0.11), transparent 52%), radial-gradient(circle at 82% 20%, rgba(139, 92, 246, 0.14), transparent 48%), linear-gradient(180deg, #050914 0%, #091024 100%)',
    topBarBg: 'rgba(10, 17, 36, 0.94)',
    topBarBorder: 'rgba(56, 189, 248, 0.28)',
    topBarText: '#F8FAFC',
    chipPendingBg: 'rgba(30, 41, 59, 0.75)',
    chipPendingText: '#94A3B8',
    chipActiveBg: 'linear-gradient(90deg, #0284C7 0%, #7C3AED 100%)',
    chipActiveText: '#FFFFFF',
    chipDoneBg: 'rgba(5, 150, 105, 0.24)',
    chipDoneText: '#34D399',
    panelBg: 'rgba(11, 19, 40, 0.90)',
    panelBorder: 'rgba(71, 85, 105, 0.48)',
    cardHeaderGrad1: 'linear-gradient(90deg, #0369A1 0%, #4F46E5 100%)',
    cardHeaderGrad2: 'linear-gradient(90deg, #6D28D9 0%, #0284C7 100%)',
    textPrimary: '#F8FAFC',
    textSecondary: '#CBD5E1',
    textMuted: '#94A3B8',
    codeRowBg: 'rgba(15, 23, 42, 0.82)',
    codeRowActiveBg: 'rgba(14, 116, 144, 0.30)',
    codeRowBorder: 'rgba(56, 189, 248, 0.35)',
    accentCyan: '#38BDF8',
    accentPurple: '#A78BFA',
    accentEmerald: '#34D399',
    accentAmber: '#FBBF24',
    subtitleBg: 'rgba(8, 14, 30, 0.92)',
    subtitleBorder: 'rgba(56, 189, 248, 0.42)',
    subtitleText: '#FFFFFF',
    threeBg: '#080F22',
    threeGridCell: '#162447',
    threeGridSection: '#1E3A8A',
    wallColor: '#CBD5E1',
    wallEdge: '#64748B',
  },
  'light-tsinghua': {
    id: 'light-tsinghua',
    canvasBg: '#F4F6FB',
    canvasGridCss:
      'radial-gradient(circle at 25% 30%, rgba(112, 48, 160, 0.06), transparent 55%), linear-gradient(180deg, #F8FAFC 0%, #EEF2F9 100%)',
    topBarBg: 'linear-gradient(90deg, #7030A0 0%, #513F9D 52%, #225CAF 100%)',
    topBarBorder: 'rgba(81, 63, 157, 0.3)',
    topBarText: '#FFFFFF',
    chipPendingBg: 'rgba(255, 255, 255, 0.16)',
    chipPendingText: 'rgba(255, 255, 255, 0.78)',
    chipActiveBg: '#FFFFFF',
    chipActiveText: '#513F9D',
    chipDoneBg: '#10B981',
    chipDoneText: '#FFFFFF',
    panelBg: '#FFFFFF',
    panelBorder: '#CBD5E1',
    cardHeaderGrad1: 'linear-gradient(90deg, #7030A0 0%, #513F9D 100%)',
    cardHeaderGrad2: 'linear-gradient(90deg, #0284C7 0%, #225CAF 100%)',
    textPrimary: '#0F172A',
    textSecondary: '#334155',
    textMuted: '#64748B',
    codeRowBg: '#F8FAFC',
    codeRowActiveBg: '#EFF6FF',
    codeRowBorder: '#93C5FD',
    accentCyan: '#0284C7',
    accentPurple: '#7030A0',
    accentEmerald: '#059669',
    accentAmber: '#D97706',
    subtitleBg: '#F4F1FD',
    subtitleBorder: 'rgba(112, 48, 160, 0.38)',
    subtitleText: '#1E1B4B',
    threeBg: '#F6F8FC',
    threeGridCell: '#E2E8F0',
    threeGridSection: '#CBD5E1',
    wallColor: '#F1F5F9',
    wallEdge: '#64748B',
  },
};
