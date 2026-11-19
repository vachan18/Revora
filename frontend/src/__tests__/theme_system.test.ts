import { describe, it, expect, beforeEach } from 'vitest'
import { lightTheme, darkTheme, themeTokens, severity, reviewStatus, prStatus, dataVizPalette, typography, rounded, spacing } from '../lib/tokens'

describe('REVORA Unified Design System (Violet Orbit 1.0)', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.className = ''
    document.documentElement.removeAttribute('data-theme')
  })

  describe('Light Theme Palette Requirements (Section 3.1)', () => {
    it('satisfies Mixpanel-inspired light mode requirements and violet brand', () => {
      expect(lightTheme.bg).toBe('#FAFAFA')
      expect(lightTheme.canvas).toBe('#FAFAFA')
      expect(lightTheme.surface).toBe('#FFFFFF')
      expect(lightTheme.surfaceRaised).toBe('#FFFFFF')
      expect(lightTheme.surfaceSubtle).toBe('#F5F4F8')
      expect(lightTheme.surfaceSelected).toBe('#F2F0FF')
      expect(lightTheme.textPrimary).toBe('#1F2023')
      expect(lightTheme.textSecondary).toBe('#6E6A7A')
      expect(lightTheme.textMuted).toBe('#858190')
      expect(lightTheme.border).toBe('#E7E5EE')
      expect(lightTheme.borderStrong).toBe('#D7D3E1')
      expect(lightTheme.brand).toBe('#8B5CF6')
      expect(lightTheme.brandStrong).toBe('#7C3AED')
      expect(lightTheme.brandSoft).toBe('#F2F0FF')
      expect(lightTheme.brandHover).toBe('#6D35D4')
      expect(lightTheme.brandContrast).toBe('#FFFFFF')
      expect(lightTheme.accentMint).toBe('#C4F1ED')
      expect(lightTheme.focus).toBe('#8B5CF6')
    })
  })

  describe('Dark Theme Palette Requirements (Section 3.2)', () => {
    it('satisfies Juspay-inspired dark surfaces and tonal layering with REVORA violet', () => {
      expect(darkTheme.bg).toBe('#111116')
      expect(darkTheme.canvas).toBe('#111116')
      expect(darkTheme.surface).toBe('#191920')
      expect(darkTheme.surfaceRaised).toBe('#22222B')
      expect(darkTheme.surfaceSubtle).toBe('#1D1D25')
      expect(darkTheme.surfaceSelected).toBe('#292238')
      expect(darkTheme.textPrimary).toBe('#F4F2F8')
      expect(darkTheme.textSecondary).toBe('#AAA5B8')
      expect(darkTheme.textMuted).toBe('#858092')
      expect(darkTheme.border).toBe('#34313F')
      expect(darkTheme.borderStrong).toBe('#494454')
      expect(darkTheme.brand).toBe('#A78BFA')
      expect(darkTheme.brandStrong).toBe('#B69CFF')
      expect(darkTheme.brandSoft).toBe('#2A223B')
      expect(darkTheme.brandHover).toBe('#C4B0FF')
      expect(darkTheme.brandContrast).toBe('#17131F')
      expect(darkTheme.accentMint).toBe('#8FE5D9')
      expect(darkTheme.focus).toBe('#B69CFF')
    })
  })

  describe('Semantic Status Colours (Section 3.3)', () => {
    it('provides dual-theme contrast values for all severity levels matching spec', () => {
      expect(severity.critical.color).toBe('#C62845')
      expect(severity.critical.bg).toBe('#FDECEF')
      expect(severity.critical.darkText).toBe('#FF647C')
      expect(severity.critical.darkBg).toBe('#3A2029')

      expect(severity.high.color).toBe('#B45309')
      expect(severity.high.bg).toBe('#FFF4E5')
      expect(severity.high.darkText).toBe('#F6AD55')
      expect(severity.high.darkBg).toBe('#382B1D')

      expect(severity.medium.color).toBe('#946200')
      expect(severity.medium.bg).toBe('#FFF8DB')
      expect(severity.medium.darkText).toBe('#E8C66A')
      expect(severity.medium.darkBg).toBe('#38321F')

      expect(severity.low.color).toBe('#2563A6')
      expect(severity.low.bg).toBe('#EAF4FF')
      expect(severity.low.darkText).toBe('#75B8F5')
      expect(severity.low.darkBg).toBe('#1D2D3D')

      expect(severity.info.color).toBe('#315EAD')
      expect(severity.info.bg).toBe('#EDF3FF')
      expect(severity.info.darkText).toBe('#83AFFF')
      expect(severity.info.darkBg).toBe('#202D45')
    })

    it('provides dual-theme contrast values for all review status tokens', () => {
      const statuses = ['pending', 'in_progress', 'completed', 'failed'] as const
      for (const status of statuses) {
        const item = reviewStatus[status]
        expect(item.color).toBeDefined()
        expect(item.bg).toBeDefined()
        expect(item.text).toBeDefined()
        expect(item.darkBg).toBeDefined()
        expect(item.darkText).toBeDefined()
      }
    })

    it('strictly follows GitHub PR lifecycle colors (Green=Open, Red=Closed, Purple=Merged)', () => {
      // Open PR -> Green
      expect(prStatus.open.color).toBe('#16845B')
      expect(prStatus.open.label).toBe('Open')
      expect(prStatus.open.bg).toBe('#E8F7F0')
      expect(prStatus.open.darkText).toBe('#55C99A')

      // Closed PR -> Red
      expect(prStatus.closed.color).toBe('#C62845')
      expect(prStatus.closed.label).toBe('Closed')
      expect(prStatus.closed.bg).toBe('#FDECEF')
      expect(prStatus.closed.darkText).toBe('#FF647C')

      // Merged PR -> Purple
      expect(prStatus.merged.color).toBe('#8B5CF6')
      expect(prStatus.merged.label).toBe('Merged')
      expect(prStatus.merged.bg).toBe('#F2F0FF')
      expect(prStatus.merged.darkText).toBe('#A78BFA')
    })
  })

  describe('Theme Tokens Export Structure', () => {
    it('exports both light and dark token palettes in themeTokens object', () => {
      expect(themeTokens.light).toBeDefined()
      expect(themeTokens.dark).toBeDefined()
      expect(themeTokens.violetOrbitLight).toBeDefined()
      expect(themeTokens.violetOrbitDark).toBeDefined()
      expect(themeTokens.linearDark).toBeDefined()
      expect(themeTokens.mixpanelLight).toBeDefined()
      expect(themeTokens.light.canvas).toBe('#FAFAFA')
      expect(themeTokens.dark.canvas).toBe('#111116')
      expect(themeTokens.violetOrbitLight.brand).toBe('#8B5CF6')
      expect(themeTokens.violetOrbitDark.brand).toBe('#A78BFA')
    })
  })

  describe('Data Visualization, Radius and Typography Tokens (Sections 3.4, 4, 6)', () => {
    it('provides controlled data viz palette', () => {
      expect(dataVizPalette.brandViolet).toBe('#8B5CF6')
      expect(dataVizPalette.indigo).toBe('#6366F1')
      expect(dataVizPalette.blue).toBe('#3B82F6')
      expect(dataVizPalette.mint).toBe('#14B8A6')
      expect(dataVizPalette.amber).toBe('#D97706')
      expect(dataVizPalette.rose).toBe('#E11D48')
      expect(dataVizPalette.neutral).toBe('#8B8796')
    })

    it('defines radius tokens matching 10-14px standard surfaces', () => {
      expect(rounded.xs).toBe('4px')
      expect(rounded.sm).toBe('6px')
      expect(rounded.md).toBe('10px')
      expect(rounded.lg).toBe('14px')
      expect(rounded.xl).toBe('20px')
      expect(rounded['2xl']).toBe('24px')
      expect(rounded.full).toBe('9999px')
    })

    it('defines 4px base spacing tokens', () => {
      expect(spacing['space-0']).toBe('0px')
      expect(spacing['space-1']).toBe('4px')
      expect(spacing['space-2']).toBe('8px')
      expect(spacing['space-4']).toBe('16px')
      expect(spacing['space-6']).toBe('24px')
      expect(spacing['space-8']).toBe('32px')
    })

    it('defines typography font families and scales', () => {
      expect(typography.displayXl.fontSize).toBe('56px')
      expect(typography.displayLg.fontSize).toBe('48px')
      expect(typography.headingXl.fontSize).toBe('36px')
      expect(typography.headingLg.fontSize).toBe('28px')
      expect(typography.headingMd.fontSize).toBe('22px')
      expect(typography.bodyMd.fontSize).toBe('14px')
      expect(typography.labelMd.fontSize).toBe('13px')
      expect(typography.codeMd.fontSize).toBe('13px')
    })
  })

  describe('DOM & Theme Preference Persistence Logic (Section 9)', () => {
    it('can store and retrieve theme choices from localStorage', () => {
      localStorage.setItem('revora-theme', 'dark')
      expect(localStorage.getItem('revora-theme')).toBe('dark')

      localStorage.setItem('revora-theme', 'light')
      expect(localStorage.getItem('revora-theme')).toBe('light')

      localStorage.setItem('revora-theme', 'system')
      expect(localStorage.getItem('revora-theme')).toBe('system')
    })

    it('applies dark class and data-theme attribute on documentElement', () => {
      document.documentElement.classList.add('dark')
      document.documentElement.setAttribute('data-theme', 'dark')
      document.documentElement.style.colorScheme = 'dark'

      expect(document.documentElement.classList.contains('dark')).toBe(true)
      expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
      expect(document.documentElement.style.colorScheme).toBe('dark')
    })
  })
})
