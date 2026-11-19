/**
 * REVORA Unified Design System — Violet Orbit 1.0 (design.md)
 * 
 * Aesthetic Philosophy:
 * - A premium developer-first SaaS design system combining Mixpanel clarity,
 *   Juspay dark surfaces, Linear interaction precision, and Sentry technical hierarchy.
 * - Light Mode: #FAFAFA canvas, #FFFFFF surfaces, #1F2023 primary ink, #8B5CF6 brand violet.
 * - Dark Mode: #111116 canvas, #191920 surfaces, #22222B elevated, #F4F2F8 ink, #A78BFA brand violet.
 * - 4px base spacing scale, 10–14px standard radii, tonal depth and WCAG 2.2 AA contrast.
 */

export const lightTheme = {
  bg: '#FAFAFA',
  canvas: '#FAFAFA',
  surface: '#FFFFFF',
  surfaceRaised: '#FFFFFF',
  surfaceElevated: '#FFFFFF',
  surfaceSubtle: '#F5F4F8',
  surfaceHover: '#F5F4F8',
  surfaceSelected: '#F2F0FF',
  surfaceActive: '#F2F0FF',
  textPrimary: '#1F2023',
  ink: '#1F2023',
  textSecondary: '#6E6A7A',
  inkSecondary: '#6E6A7A',
  textMuted: '#858190',
  border: '#E7E5EE',
  borderStrong: '#D7D3E1',
  borderHover: '#D7D3E1',
  brand: '#8B5CF6',
  brandStrong: '#7C3AED',
  brandSoft: '#F2F0FF',
  brandHover: '#6D35D4',
  brandContrast: '#FFFFFF',
  accentMint: '#C4F1ED',
  focus: '#8B5CF6',
  // Backward compatibility aliases
  violet: '#8B5CF6',
  violetDeep: '#7C3AED',
  violetSoft: '#F2F0FF',
  violetTint: '#C956FF',
  accent: '#C4F1ED',
  mint: '#C4F1ED',
  coral: '#C62845',
  // Semantics
  critical: '#C62845',
  criticalSoft: '#FDECEF',
  high: '#B45309',
  highSoft: '#FFF4E5',
  medium: '#946200',
  mediumSoft: '#FFF8DB',
  low: '#2563A6',
  lowSoft: '#EAF4FF',
  success: '#16845B',
  successSoft: '#E8F7F0',
  warning: '#A85B08',
  warningSoft: '#FFF3E3',
  info: '#315EAD',
  infoSoft: '#EDF3FF',
  error: '#C62845',
} as const

export const darkTheme = {
  bg: '#111116',
  canvas: '#111116',
  surface: '#191920',
  surfaceRaised: '#22222B',
  surfaceElevated: '#22222B',
  surfaceSubtle: '#1D1D25',
  surfaceHover: '#1D1D25',
  surfaceSelected: '#292238',
  surfaceActive: '#292238',
  textPrimary: '#F4F2F8',
  ink: '#F4F2F8',
  textSecondary: '#AAA5B8',
  inkSecondary: '#AAA5B8',
  textMuted: '#858092',
  border: '#34313F',
  borderStrong: '#494454',
  borderHover: '#494454',
  brand: '#A78BFA',
  brandStrong: '#B69CFF',
  brandSoft: '#2A223B',
  brandHover: '#C4B0FF',
  brandContrast: '#17131F',
  accentMint: '#8FE5D9',
  focus: '#B69CFF',
  // Backward compatibility aliases
  violet: '#A78BFA',
  violetDeep: '#B69CFF',
  violetSoft: '#2A223B',
  violetTint: '#A78BFA',
  accent: '#8FE5D9',
  mint: '#8FE5D9',
  coral: '#FF647C',
  // Semantics
  critical: '#FF647C',
  criticalSoft: '#3A2029',
  high: '#F6AD55',
  highSoft: '#382B1D',
  medium: '#E8C66A',
  mediumSoft: '#38321F',
  low: '#75B8F5',
  lowSoft: '#1D2D3D',
  success: '#55C99A',
  successSoft: '#1D352C',
  warning: '#F2A64A',
  warningSoft: '#392B1B',
  info: '#83AFFF',
  infoSoft: '#202D45',
  error: '#FF647C',
} as const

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
  primary: '#8B5CF6',
  primaryDeep: '#7C3AED',
  secondary: '#1F2023',
  tertiary: '#6E6A7A',
  neutral: '#FAFAFA',
  surface: '#FFFFFF',
  onSurface: '#1F2023',
  error: '#C62845',
  borderSubtle: '#E7E5EE',
  borderStrong: '#D7D3E1',
  textMuted: '#858190',
  mint: '#C4F1ED',
  violetSoft: '#F2F0FF',
  violetTint: '#C956FF',
} as const

export const themeTokens = {
  light: lightTheme,
  dark: darkTheme,
  violetOrbitLight: lightTheme,
  violetOrbitDark: darkTheme,
  linearDark: linearDarkTheme,
  mixpanelLight: mixpanelLightTheme,
} as const

export const colors = {
  ...darkTheme,
  // Backwards-compatible aliases
  midnight: '#111116',
  deepNavy: '#191920',
  electricViolet: '#A78BFA',
  purpleHighlight: '#B69CFF',
  white: '#F4F2F8',
  muted: '#858092',
} as const

export const typography = {
  displayXl: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '56px',
    lineHeight: '1.12',
    fontWeight: '600',
  },
  displayLg: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '48px',
    lineHeight: '1.15',
    fontWeight: '600',
  },
  headingXl: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '36px',
    lineHeight: '1.2',
    fontWeight: '600',
  },
  headingLg: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '28px',
    lineHeight: '1.25',
    fontWeight: '600',
  },
  headingMd: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '22px',
    lineHeight: '1.3',
    fontWeight: '600',
  },
  headingSm: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '18px',
    lineHeight: '1.35',
    fontWeight: '600',
  },
  bodyLg: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '16px',
    lineHeight: '1.6',
    fontWeight: '400',
  },
  bodyMd: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '14px',
    lineHeight: '1.55',
    fontWeight: '400',
  },
  bodySm: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '13px',
    lineHeight: '1.5',
    fontWeight: '400',
  },
  labelMd: {
    fontFamily: "'General Sans', 'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '13px',
    lineHeight: '1.4',
    fontWeight: '600',
  },
  labelSm: {
    fontFamily: "'General Sans', 'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '12px',
    lineHeight: '1.35',
    fontWeight: '600',
  },
  caption: {
    fontFamily: "'General Sans', 'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '11px',
    lineHeight: '1.4',
    fontWeight: '500',
  },
  codeMd: {
    fontFamily: "'JetBrains Mono', 'Berkeley Mono', monospace",
    fontSize: '13px',
    lineHeight: '1.55',
    fontWeight: '400',
  },
  codeSm: {
    fontFamily: "'JetBrains Mono', 'Berkeley Mono', monospace",
    fontSize: '12px',
    lineHeight: '1.5',
    fontWeight: '400',
  },
  // Legacy aliases
  headlineDisplay: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '56px',
    lineHeight: '1.12',
    fontWeight: '600',
  },
  headlineLg: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '48px',
    lineHeight: '1.15',
    fontWeight: '600',
  },
  headlineMd: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '28px',
    lineHeight: '1.25',
    fontWeight: '600',
  },
  headlineSm: {
    fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '22px',
    lineHeight: '1.3',
    fontWeight: '600',
  },
  labelLg: {
    fontFamily: "'General Sans', 'Plus Jakarta Sans', system-ui, sans-serif",
    fontSize: '16px',
    lineHeight: '1.5',
    fontWeight: '600',
  },
  code: {
    fontFamily: "'JetBrains Mono', 'Berkeley Mono', monospace",
    fontSize: '13px',
    lineHeight: '1.55',
  },
} as const

export const spacing = {
  'space-0': '0px',
  'space-1': '4px',
  'space-2': '8px',
  'space-3': '12px',
  'space-4': '16px',
  'space-5': '20px',
  'space-6': '24px',
  'space-8': '32px',
  'space-10': '40px',
  'space-12': '48px',
  'space-16': '64px',
  'space-20': '80px',
  'space-24': '96px',
  // Legacy aliases
  xs: '8px',
  sm: '16px',
  md: '24px',
  lg: '32px',
  xl: '48px',
} as const

export const rounded = {
  none: '0px',
  xs: '4px',
  sm: '6px',
  md: '10px',
  lg: '14px',
  xl: '20px',
  '2xl': '24px',
  full: '9999px',
} as const

export const shadows = {
  card: 'var(--theme-shadow-card)',
  cardHover: '0 4px 12px 0 var(--color-border)',
  elevated: 'var(--theme-shadow-elevated)',
  glow: '0 0 24px rgba(139, 92, 246, 0.25)',
  glowViolet: '0 0 32px rgba(139, 92, 246, 0.2)',
} as const

export const severity = {
  critical: {
    color: '#C62845',
    label: 'Critical',
    bg: '#FDECEF',
    border: '#E7E5EE',
    text: '#C62845',
    darkBg: '#3A2029',
    darkBorder: '#494454',
    darkText: '#FF647C',
  },
  high: {
    color: '#B45309',
    label: 'High',
    bg: '#FFF4E5',
    border: '#E7E5EE',
    text: '#B45309',
    darkBg: '#382B1D',
    darkBorder: '#494454',
    darkText: '#F6AD55',
  },
  medium: {
    color: '#946200',
    label: 'Medium',
    bg: '#FFF8DB',
    border: '#E7E5EE',
    text: '#946200',
    darkBg: '#38321F',
    darkBorder: '#494454',
    darkText: '#E8C66A',
  },
  low: {
    color: '#2563A6',
    label: 'Low',
    bg: '#EAF4FF',
    border: '#E7E5EE',
    text: '#2563A6',
    darkBg: '#1D2D3D',
    darkBorder: '#494454',
    darkText: '#75B8F5',
  },
  info: {
    color: '#315EAD',
    label: 'Info',
    bg: '#EDF3FF',
    border: '#E7E5EE',
    text: '#315EAD',
    darkBg: '#202D45',
    darkBorder: '#494454',
    darkText: '#83AFFF',
  },
} as const

export type Severity = keyof typeof severity

export const reviewStatus = {
  pending: {
    color: '#946200',
    label: 'Pending',
    bg: '#FFF8DB',
    text: '#946200',
    darkBg: '#38321F',
    darkText: '#E8C66A',
  },
  in_progress: {
    color: '#7C3AED',
    label: 'In Progress',
    bg: '#F2F0FF',
    text: '#7C3AED',
    darkBg: '#2A223B',
    darkText: '#B69CFF',
  },
  completed: {
    color: '#16845B',
    label: 'Completed',
    bg: '#E8F7F0',
    text: '#16845B',
    darkBg: '#1D352C',
    darkText: '#55C99A',
  },
  failed: {
    color: '#C62845',
    label: 'Failed',
    bg: '#FDECEF',
    text: '#C62845',
    darkBg: '#3A2029',
    darkText: '#FF647C',
  },
} as const

export type ReviewStatus = keyof typeof reviewStatus

/**
 * GitHub Pull Request Lifecycle Colors (GitHub Standard):
 * - Open PR: Green
 * - Closed PR: Red
 * - Merged PR: Purple
 */
export const prStatus = {
  open: {
    color: '#16845B',
    label: 'Open',
    bg: '#E8F7F0',
    text: '#16845B',
    border: '#A7F3D0',
    darkBg: 'rgba(85, 201, 154, 0.15)',
    darkText: '#55C99A',
    darkBorder: 'rgba(85, 201, 154, 0.3)',
  },
  closed: {
    color: '#C62845',
    label: 'Closed',
    bg: '#FDECEF',
    text: '#C62845',
    border: '#FECDD3',
    darkBg: 'rgba(255, 100, 124, 0.15)',
    darkText: '#FF647C',
    darkBorder: 'rgba(255, 100, 124, 0.3)',
  },
  merged: {
    color: '#8B5CF6',
    label: 'Merged',
    bg: '#F2F0FF',
    text: '#7C3AED',
    border: '#DDD6FE',
    darkBg: 'rgba(167, 139, 250, 0.15)',
    darkText: '#A78BFA',
    darkBorder: 'rgba(167, 139, 250, 0.3)',
  },
} as const

export type PRStatus = keyof typeof prStatus

export const dataVizPalette = {
  brandViolet: '#8B5CF6',
  indigo: '#6366F1',
  blue: '#3B82F6',
  mint: '#14B8A6',
  amber: '#D97706',
  rose: '#E11D48',
  neutral: '#8B8796',
  dark: {
    brandViolet: '#A78BFA',
    indigo: '#818CF8',
    blue: '#60A5FA',
    mint: '#2DD4BF',
    amber: '#FBBF24',
    rose: '#FB7185',
    neutral: '#AAA5B8',
  },
} as const
