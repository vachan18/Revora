/**
 * REVORA Design Tokens — Linear Dark Design System (design.md)
 * 
 * Aesthetic Philosophy:
 * - A stark, product-led dark system with crisp typography, subtle depth, and a restrained accent.
 * - Neutral #08090a canvas, #0f1011 surface panels, #f7f8f8 primary ink, and #8b9098 muted text.
 * - Primary cool violet-blue accent (#7170ff) used with precision.
 * - Border-subtle #ffffff14 for crisp boundaries.
 * - Compact pill controls (rounded-full) and disciplined rounded-lg (9px) cards.
 */

export const linearDarkTheme = {
  primary: '#7170ff',
  secondary: '#f7f8f8',
  tertiary: '#9aa0a6',
  neutral: '#08090a',
  surface: '#0f1011',
  onSurface: '#f7f8f8',
  error: '#ff5a5f',
  borderSubtle: '#ffffff14',
  borderStrong: '#e5e5e6',
  textMuted: '#8b9098',
} as const

export const mixpanelLightTheme = {
  primary: '#A78BFA',
  primaryDeep: '#7C3AED',
  secondary: '#1F2023',
  tertiary: '#6E6A7A',
  neutral: '#FAFAFA',
  surface: '#FFFFFF',
  onSurface: '#1F2023',
  error: '#FF5A5F',
  borderSubtle: '#E7E5EE',
  borderStrong: '#1F2023',
  textMuted: '#6E6A7A',
  mint: '#C4F1ED',
  violetSoft: '#F2F0FF',
  violetTint: '#C956FF',
} as const

export const lightTheme = {
  canvas: '#FAFAFA',
  surface: '#FFFFFF',
  surfaceElevated: '#FFFFFF',
  surfaceHover: '#F8F7FC',
  surfaceActive: '#F2F0FF',
  ink: '#1F2023',
  inkSecondary: '#6E6A7A',
  border: '#E7E5EE',
  borderHover: '#D1CFDB',
  violet: '#A78BFA',
  violetDeep: '#7C3AED',
  violetSoft: '#F2F0FF',
  violetTint: '#C956FF',
  accent: '#C4F1ED',
  mint: '#C4F1ED',
  coral: '#FF5A5F',
  success: '#10B981',
  warning: '#F59E0B',
  error: '#FF5A5F',
  info: '#3B82F6',
} as const

export const darkTheme = {
  canvas: '#08090a',
  surface: '#0f1011',
  surfaceElevated: '#151618',
  surfaceHover: '#161719',
  surfaceActive: '#1e1f22',
  ink: '#f7f8f8',
  inkSecondary: '#8b9098',
  border: '#ffffff14',
  borderHover: '#ffffff24',
  borderStrong: '#e5e5e6',
  violet: '#7170ff',
  violetDeep: '#7170ff',
  violetSoft: 'rgba(113, 112, 255, 0.12)',
  violetTint: '#7170ff',
  accent: '#7170ff',
  mint: '#8fe5d9',
  coral: '#ff5a5f',
  success: '#10b981',
  warning: '#f59e0b',
  error: '#ff5a5f',
  info: '#7170ff',
} as const

export const themeTokens = {
  light: lightTheme,
  dark: darkTheme,
  linearDark: linearDarkTheme,
  mixpanelLight: mixpanelLightTheme,
} as const

export const colors = {
  ...darkTheme,
  // Backwards-compatible aliases
  midnight: '#08090a',
  deepNavy: '#0f1011',
  electricViolet: '#7170ff',
  purpleHighlight: '#7170ff',
  white: '#f7f8f8',
  muted: '#8b9098',
} as const

export const typography = {
  headlineDisplay: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '72px',
    lineHeight: '86px',
    letterSpacing: '-1.408px',
    fontWeight: '510',
  },
  headlineLg: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '49px',
    lineHeight: '72px',
    letterSpacing: '-1.584px',
    fontWeight: '510',
  },
  headlineMd: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '33px',
    lineHeight: '40px',
    letterSpacing: '-0.24px',
    fontWeight: '510',
  },
  headlineSm: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '22px',
    lineHeight: '28px',
    letterSpacing: '0px',
    fontWeight: '510',
  },
  bodyLg: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '16px',
    lineHeight: '24px',
    letterSpacing: '-0.165px',
    fontWeight: '400',
  },
  bodyMd: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '15px',
    lineHeight: '24px',
    letterSpacing: '-0.165px',
    fontWeight: '400',
  },
  bodySm: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '13px',
    lineHeight: '20px',
    letterSpacing: '-0.08px',
    fontWeight: '400',
  },
  labelLg: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '16px',
    lineHeight: '24px',
    letterSpacing: '-0.02px',
    fontWeight: '510',
  },
  labelMd: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '14px',
    lineHeight: '20px',
    letterSpacing: '-0.01px',
    fontWeight: '510',
  },
  labelSm: {
    fontFamily: "'Inter Variable', 'Inter', system-ui, sans-serif",
    fontSize: '12px',
    lineHeight: '16px',
    letterSpacing: '0px',
    fontWeight: '510',
  },
  codeSm: {
    fontFamily: "'Berkeley Mono', 'JetBrains Mono', monospace",
    fontSize: '12px',
    lineHeight: '16px',
    letterSpacing: '0px',
    fontWeight: '400',
  },
  code: {
    fontFamily: "'Berkeley Mono', 'JetBrains Mono', 'Fira Code', ui-monospace, monospace",
    fontSize: '12px',
    lineHeight: '16px',
  },
} as const

export const spacing = {
  xs: '8px',
  sm: '20px',
  md: '36px',
  lg: '48px',
  xl: '78px',
} as const

export const rounded = {
  none: '0px',
  sm: '4px',
  md: '8px',
  lg: '9px',
  xl: '12px',
  full: '9999px',
} as const

export const shadows = {
  card: 'var(--theme-shadow-card)',
  cardHover: '0 4px 12px 0 var(--color-border)',
  elevated: 'var(--theme-shadow-elevated)',
  glow: '0 0 24px rgba(167, 139, 250, 0.25)',
  glowViolet: '0 0 32px rgba(201, 86, 255, 0.2)',
} as const

export const severity = {
  critical: {
    color: '#FF5A5F',
    label: 'Critical',
    bg: '#FEF2F2',
    border: '#FCA5A5',
    text: '#991B1B',
    darkBg: 'rgba(255, 90, 95, 0.15)',
    darkBorder: 'rgba(255, 90, 95, 0.35)',
    darkText: '#FCA5A5',
  },
  high: {
    color: '#F97316',
    label: 'High',
    bg: '#FFF7ED',
    border: '#FDBA74',
    text: '#C2410C',
    darkBg: 'rgba(249, 115, 22, 0.15)',
    darkBorder: 'rgba(249, 115, 22, 0.35)',
    darkText: '#FDBA74',
  },
  medium: {
    color: '#F59E0B',
    label: 'Medium',
    bg: '#FFFBEB',
    border: '#FCD34D',
    text: '#B45309',
    darkBg: 'rgba(245, 158, 11, 0.15)',
    darkBorder: 'rgba(245, 158, 11, 0.35)',
    darkText: '#FCD34D',
  },
  low: {
    color: '#3B82F6',
    label: 'Low',
    bg: '#EFF6FF',
    border: '#93C5FD',
    text: '#1D4ED8',
    darkBg: 'rgba(59, 130, 246, 0.15)',
    darkBorder: 'rgba(59, 130, 246, 0.35)',
    darkText: '#93C5FD',
  },
  info: {
    color: '#6E6A7A',
    label: 'Info',
    bg: '#F8FAFC',
    border: '#E2E8F0',
    text: '#475569',
    darkBg: 'rgba(170, 165, 184, 0.15)',
    darkBorder: 'rgba(170, 165, 184, 0.35)',
    darkText: '#AAA5B8',
  },
} as const

export type Severity = keyof typeof severity

export const reviewStatus = {
  pending: {
    color: '#F59E0B',
    label: 'Pending',
    bg: '#FFFBEB',
    text: '#B45309',
    darkBg: 'rgba(245, 158, 11, 0.15)',
    darkText: '#FCD34D',
  },
  in_progress: {
    color: '#7C3AED',
    label: 'In Progress',
    bg: '#F2F0FF',
    text: '#6D28D9',
    darkBg: 'rgba(167, 139, 250, 0.15)',
    darkText: '#C4B5FD',
  },
  completed: {
    color: '#10B981',
    label: 'Completed',
    bg: '#ECFDF5',
    text: '#047857',
    darkBg: 'rgba(16, 185, 129, 0.15)',
    darkText: '#6EE7B7',
  },
  failed: {
    color: '#FF5A5F',
    label: 'Failed',
    bg: '#FEF2F2',
    text: '#B91C1C',
    darkBg: 'rgba(255, 90, 95, 0.15)',
    darkText: '#FCA5A5',
  },
} as const

export type ReviewStatus = keyof typeof reviewStatus
