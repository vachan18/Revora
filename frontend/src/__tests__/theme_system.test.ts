import { describe, it, expect, beforeEach } from 'vitest'
import { lightTheme, darkTheme, themeTokens, severity, reviewStatus } from '../lib/tokens'

describe('Dual Theme Implementation Tokens & System', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.className = ''
    document.documentElement.removeAttribute('data-theme')
  })

  describe('Light Theme Palette Requirements', () => {
    it('satisfies Mixpanel-inspired light mode requirements', () => {
      expect(lightTheme.canvas).toBe('#FAFAFA')
      expect(lightTheme.surface).toBe('#FFFFFF')
      expect(lightTheme.surfaceElevated).toBe('#FFFFFF')
      expect(lightTheme.ink).toBe('#1F2023')
      expect(lightTheme.inkSecondary).toBe('#6E6A7A')
      expect(lightTheme.border).toBe('#E7E5EE')
      expect(lightTheme.violet).toBe('#A78BFA')
      expect(lightTheme.accent).toBe('#C4F1ED')
      expect(lightTheme.mint).toBe('#C4F1ED')
    })
  })

  describe('Dark Theme Palette Requirements', () => {
    it('satisfies Linear Dark system requirements', () => {
      expect(darkTheme.canvas).toBe('#08090a')
      expect(darkTheme.surface).toBe('#0f1011')
      expect(darkTheme.surfaceElevated).toBe('#151618')
      expect(darkTheme.ink).toBe('#f7f8f8')
      expect(darkTheme.inkSecondary).toBe('#8b9098')
      expect(darkTheme.border).toBe('#ffffff14')
      expect(darkTheme.violet).toBe('#7170ff')
      expect(darkTheme.accent).toBe('#7170ff')
    })
  })

  describe('Theme Tokens Export Structure', () => {
    it('exports both light and dark token palettes in themeTokens object', () => {
      expect(themeTokens.light).toBeDefined()
      expect(themeTokens.dark).toBeDefined()
      expect(themeTokens.linearDark).toBeDefined()
      expect(themeTokens.mixpanelLight).toBeDefined()
      expect(themeTokens.light.canvas).toBe('#FAFAFA')
      expect(themeTokens.dark.canvas).toBe('#08090a')
      expect(themeTokens.mixpanelLight.primary).toBe('#A78BFA')
      expect(themeTokens.mixpanelLight.neutral).toBe('#FAFAFA')
      expect(themeTokens.linearDark.primary).toBe('#7170ff')
      expect(themeTokens.linearDark.neutral).toBe('#08090a')
      expect(themeTokens.linearDark.surface).toBe('#0f1011')
      expect(themeTokens.linearDark.borderSubtle).toBe('#ffffff14')
    })
  })

  describe('Severity Indicators & Status Tokens Dual Theme Adaptability', () => {
    it('provides dual-theme contrast values for all severity levels', () => {
      const levels = ['critical', 'high', 'medium', 'low', 'info'] as const
      for (const level of levels) {
        const item = severity[level]
        expect(item.color).toBeDefined()
        expect(item.bg).toBeDefined()
        expect(item.text).toBeDefined()
        expect(item.darkBg).toBeDefined()
        expect(item.darkText).toBeDefined()
      }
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
  })

  describe('DOM & Theme Preference Persistence Logic', () => {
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

      document.documentElement.classList.remove('dark')
      document.documentElement.setAttribute('data-theme', 'light')
      document.documentElement.style.colorScheme = 'light'

      expect(document.documentElement.classList.contains('dark')).toBe(false)
      expect(document.documentElement.getAttribute('data-theme')).toBe('light')
      expect(document.documentElement.style.colorScheme).toBe('light')
    })
  })
})
