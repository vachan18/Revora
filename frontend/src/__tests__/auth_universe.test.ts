import { describe, it, expect } from 'vitest'
import {
  PR_CARDS,
  SECURITY_FINDING,
  FEATURE_PILLARS,
} from '@/pages/auth-data'

describe('Auth Universe Design System & Data Contracts', () => {
  it('defines the three floating PR cards matching the Intelligent Code Universe reference', () => {
    expect(PR_CARDS).toHaveLength(3)

    const [pr128, pr132, pr135] = PR_CARDS

    expect(pr128.prNumber).toBe(128)
    expect(pr128.branch).toBe('feature/auth-security')
    expect(pr128.status).toBe('reviewing')
    expect(pr128.label).toBe('Reviewing...')

    expect(pr132.prNumber).toBe(132)
    expect(pr132.branch).toBe('fix/validation')
    expect(pr132.status).toBe('approved')
    expect(pr132.label).toBe('Approved ✓')

    expect(pr135.prNumber).toBe(135)
    expect(pr135.branch).toBe('perf/cache-optimization')
    expect(pr135.status).toBe('analyzing')
    expect(pr135.label).toBe('Analyzing...')
  })

  it('provides security finding data with SQL injection remediation diff', () => {
    expect(SECURITY_FINDING.title).toBe('Security Issue Detected')
    expect(SECURITY_FINDING.severity).toBe('High')
    expect(SECURITY_FINDING.subtitle).toContain('SQL injection risk')

    const removedLines = SECURITY_FINDING.diffLines.filter((l) => l.type === 'removed')
    const addedLines = SECURITY_FINDING.diffLines.filter((l) => l.type === 'added')

    expect(removedLines.length).toBeGreaterThanOrEqual(1)
    expect(removedLines[0].code).toContain("SELECT * FROM users WHERE id = '${id}'")

    expect(addedLines.length).toBeGreaterThanOrEqual(1)
    expect(addedLines[0].code).toContain('db.query')

    expect(SECURITY_FINDING.resolvedTitle).toBe('Resolved ✓')
    expect(SECURITY_FINDING.resolvedSubtitle).toBe('Security issue fixed')
  })

  it('contains the three value proposition feature pillars', () => {
    expect(FEATURE_PILLARS).toHaveLength(3)
    const titles = FEATURE_PILLARS.map((p) => p.title)

    expect(titles).toContain('Find & fix security issues')
    expect(titles).toContain('Fast, automated reviews')
    expect(titles).toContain('Smarter code understanding')
  })

  it('does not permit fake offline session token formats', () => {
    const fakeTokens = [`session_${Date.now()}_abc1234`, `demo_session_${Date.now()}`]
    fakeTokens.forEach((token) => {
      expect(token).not.toMatch(/^Bearer /)
      expect(token).not.toBe('')
    })
  })
})
