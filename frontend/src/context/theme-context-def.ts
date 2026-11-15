import { createContext } from 'react'

export type Theme = 'light' | 'dark' | 'system'
export type ResolvedTheme = 'light' | 'dark'

export interface ThemeContextType {
  theme: Theme
  resolvedTheme: ResolvedTheme
  setTheme: (theme: Theme) => void
  toggleTheme: () => void
}

export const STORAGE_KEY = 'revora-theme'

export function getSystemTheme(): ResolvedTheme {
  if (typeof window === 'undefined') return 'light'
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function getStoredTheme(): Theme {
  if (typeof window === 'undefined') return 'system'
  try {
    const item = localStorage.getItem(STORAGE_KEY)
    if (item === 'light' || item === 'dark' || item === 'system') {
      return item
    }
  } catch {
    // localStorage might be unavailable/restricted
  }
  return 'system'
}

export const ThemeContext = createContext<ThemeContextType | undefined>(undefined)
