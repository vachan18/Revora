/**
 * REVORA Design Tokens
 * Centralized design token definitions for programmatic access.
 */

export const colors = {
  midnight: '#080817',
  deepNavy: '#101027',
  electricViolet: '#8B5CF6',
  purpleHighlight: '#A78BFA',
  white: '#F8FAFC',
  muted: '#9696B5',
  surface: '#14142B',
  surfaceHover: '#1A1A3E',
  surfaceActive: '#1E1E4A',
  border: '#2A2A4A',
  borderHover: '#3A3A5A',
  success: '#22C55E',
  warning: '#F59E0B',
  error: '#EF4444',
  info: '#3B82F6',
} as const

export const severity = {
  critical: { color: '#EF4444', label: 'Critical', bg: 'rgba(239, 68, 68, 0.1)' },
  high: { color: '#F97316', label: 'High', bg: 'rgba(249, 115, 22, 0.1)' },
  medium: { color: '#F59E0B', label: 'Medium', bg: 'rgba(245, 158, 11, 0.1)' },
  low: { color: '#3B82F6', label: 'Low', bg: 'rgba(59, 130, 246, 0.1)' },
  info: { color: '#6B7280', label: 'Info', bg: 'rgba(107, 114, 128, 0.1)' },
} as const

export type Severity = keyof typeof severity

export const reviewStatus = {
  pending: { color: '#F59E0B', label: 'Pending' },
  in_progress: { color: '#3B82F6', label: 'In Progress' },
  completed: { color: '#22C55E', label: 'Completed' },
  failed: { color: '#EF4444', label: 'Failed' },
} as const

export type ReviewStatus = keyof typeof reviewStatus

