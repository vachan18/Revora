/**
 * REVORA Design Tokens — Adapted from Mixpanel Modern Design System
 * 
 * Aesthetic Philosophy:
 * - Clean, airy SaaS layouts on #FAFAFA canvas with pure #FFFFFF surfaces.
 * - Deep ink typography (#1F2023) with tight editorial tracking.
 * - Violet-forward product accents (#A78BFA, #7C3AED, #F2F0FF, #C956FF).
 * - Restrained borders (#E7E5EE) and soft floating elevation.
 * - Compact, functional pill controls (rounded-full) and rounded-md panels.
 */

export const colors = {
  // Mixpanel Modern Core Palette
  ink: '#1F2023',
  inkSecondary: '#6E6A7A',
  violet: '#A78BFA',
  violetDeep: '#7C3AED',
  violetSoft: '#F2F0FF',
  violetTint: '#C956FF',
  mint: '#C4F1ED',
  canvas: '#FAFAFA',
  surface: '#FFFFFF',
  border: '#E7E5EE',
  borderHover: '#D1CFDB',

  // Semantic States (WCAG AA Compliant)
  success: '#10B981',
  warning: '#F59E0B',
  error: '#FF5A5F',
  info: '#3B82F6',

  // Backwards-compatible aliases mapped to the Mixpanel Modern system
  midnight: '#FAFAFA',
  deepNavy: '#FFFFFF',
  electricViolet: '#7C3AED',
  purpleHighlight: '#A78BFA',
  white: '#1F2023',
  muted: '#6E6A7A',
  surfaceHover: '#F7F6FA',
  surfaceActive: '#F0EEF7',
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
  card: '0 1px 3px 0 rgba(31, 32, 35, 0.04), 0 1px 2px -1px rgba(31, 32, 35, 0.04)',
  cardHover: '0 4px 12px 0 rgba(31, 32, 35, 0.08), 0 2px 4px -1px rgba(31, 32, 35, 0.04)',
  elevated: '0 10px 25px -3px rgba(31, 32, 35, 0.08), 0 4px 6px -2px rgba(31, 32, 35, 0.04)',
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
  },
  high: {
    color: '#F97316',
    label: 'High',
    bg: '#FFF7ED',
    border: '#FDBA74',
    text: '#C2410C',
  },
  medium: {
    color: '#F59E0B',
    label: 'Medium',
    bg: '#FFFBEB',
    border: '#FCD34D',
    text: '#B45309',
  },
  low: {
    color: '#3B82F6',
    label: 'Low',
    bg: '#EFF6FF',
    border: '#93C5FD',
    text: '#1D4ED8',
  },
  info: {
    color: '#6E6A7A',
    label: 'Info',
    bg: '#F8FAFC',
    border: '#E2E8F0',
    text: '#475569',
  },
} as const

export type Severity = keyof typeof severity

export const reviewStatus = {
  pending: { color: '#F59E0B', label: 'Pending', bg: '#FFFBEB', text: '#B45309' },
  in_progress: { color: '#7C3AED', label: 'In Progress', bg: '#F2F0FF', text: '#6D28D9' },
  completed: { color: '#10B981', label: 'Completed', bg: '#ECFDF5', text: '#047857' },
  failed: { color: '#FF5A5F', label: 'Failed', bg: '#FEF2F2', text: '#B91C1C' },
} as const

export type ReviewStatus = keyof typeof reviewStatus
