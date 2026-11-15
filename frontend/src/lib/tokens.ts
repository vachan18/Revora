/**
 * REVORA Design Tokens — Adapted from Mixpanel Modern Design System
 * 
 * Aesthetic Philosophy:
 * - Dual-Theme Foundation (Light + Dark)
 * - Light Mode: Clean, airy SaaS layouts on #FAFAFA canvas with pure #FFFFFF surfaces and deep ink typography (#1F2023).
 * - Dark Mode: Refined, non-pure-black #111116 canvas with #191920 surfaces, #22222B elevated layers, and #F4F2F8 ink.
 * - Violet-forward product accents (#A78BFA, #7C3AED, #F2F0FF, #C956FF).
 * - High-contrast readable code diffs and inline finding cards.
 * - Compact, functional pill controls (rounded-full) and rounded-md panels.
 */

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
  canvas: '#111116',
  surface: '#191920',
  surfaceElevated: '#22222B',
  surfaceHover: '#22222C',
  surfaceActive: '#2B2A38',
  ink: '#F4F2F8',
  inkSecondary: '#AAA5B8',
  border: '#34313F',
  borderHover: '#484457',
  violet: '#A78BFA',
  violetDeep: '#8B5CF6',
  violetSoft: 'rgba(167, 139, 250, 0.12)',
  violetTint: '#C956FF',
  accent: '#8FE5D9',
  mint: '#8FE5D9',
  coral: '#FF5A5F',
  success: '#10B981',
  warning: '#F59E0B',
  error: '#FF5A5F',
  info: '#3B82F6',
} as const

export const themeTokens = {
  light: lightTheme,
  dark: darkTheme,
} as const

export const colors = {
  ...lightTheme,
  // Backwards-compatible aliases
  midnight: '#FAFAFA',
  deepNavy: '#FFFFFF',
  electricViolet: '#7C3AED',
  purpleHighlight: '#A78BFA',
  white: '#1F2023',
  muted: '#6E6A7A',
} as const

export const typography = {
  headlineDisplay: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '48px',
    lineHeight: '57.6px',
    letterSpacing: '-0.03em',
    fontWeight: '700',
  },
  headlineLg: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '36px',
    lineHeight: '44px',
    letterSpacing: '-0.025em',
    fontWeight: '700',
  },
  headlineMd: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '28px',
    lineHeight: '34px',
    letterSpacing: '-0.02em',
    fontWeight: '600',
  },
  headlineSm: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '21px',
    lineHeight: '26px',
    letterSpacing: '-0.015em',
    fontWeight: '600',
  },
  bodyLg: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '18px',
    lineHeight: '28px',
    letterSpacing: '-0.01em',
    fontWeight: '400',
  },
  bodyMd: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '16px',
    lineHeight: '25.6px',
    letterSpacing: '0em',
    fontWeight: '400',
  },
  bodySm: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '14px',
    lineHeight: '22px',
    letterSpacing: '0.01em',
    fontWeight: '400',
  },
  labelLg: {
    fontFamily: "system-ui, -apple-system, sans-serif",
    fontSize: '14px',
    lineHeight: '20px',
    fontWeight: '500',
  },
  labelMd: {
    fontFamily: "system-ui, -apple-system, sans-serif",
    fontSize: '12px',
    lineHeight: '16px',
    fontWeight: '500',
  },
  labelSm: {
    fontFamily: "system-ui, -apple-system, sans-serif",
    fontSize: '11px',
    lineHeight: '14px',
    letterSpacing: '0.02em',
    fontWeight: '600',
  },
  code: {
    fontFamily: "'JetBrains Mono', 'Fira Code', ui-monospace, monospace",
    fontSize: '13px',
    lineHeight: '20px',
  },
} as const

export const spacing = {
  xs: '6px',
  sm: '14px',
  md: '24px',
  lg: '48px',
  xl: '96px',
} as const

export const rounded = {
  none: '0px',
  sm: '4px',
  md: '10px',
  lg: '16px',
  xl: '24px',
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
