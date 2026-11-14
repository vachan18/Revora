import { describe, it, expect } from 'vitest'
import { cn, formatRelativeTime } from '../lib/utils'

describe('Frontend Utils', () => {
  it('combines class names cleanly with cn()', () => {
    const isHidden = false
    const result = cn('px-4 py-2', 'bg-blue-500', undefined, isHidden && 'hidden', 'text-white')
    expect(result).toBe('px-4 py-2 bg-blue-500 text-white')
  })

  it('formats relative timestamps correctly', () => {
    const now = new Date().toISOString()
    expect(formatRelativeTime(now)).toContain('just now')

    const oneHourAgo = new Date(Date.now() - 3600 * 1000).toISOString()
    expect(formatRelativeTime(oneHourAgo)).toContain('1h ago')

    const oneDayAgo = new Date(Date.now() - 86400 * 1000).toISOString()
    expect(formatRelativeTime(oneDayAgo)).toContain('1d ago')
  })
})
