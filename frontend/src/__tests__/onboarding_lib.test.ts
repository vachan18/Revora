/**
 * Onboarding routing rules, ?step= deep links, profile parsing and the shared diff parser (Issue #145).
 */
import { describe, it, expect } from 'vitest'
import { getOnboardingPath, getPostAuthDestination, GITHUB_LOGIN_PATTERN, readStepParam } from '../lib/onboarding'
import { parseUnifiedDiff } from '../lib/diff'
import { parseUser } from '../context/user-context-def'
import type { User, UserRole } from '../types'

function makeUser(role: UserRole, onboarding_completed: boolean): User {
  return {
    id: `user-${role}`,
    email: `${role}@acme.dev`,
    full_name: null,
    role,
    is_active: true,
    organization_id: 'org-1',
    created_at: '',
    updated_at: '',
    onboarding_completed,
    onboarding_step: 0,
    github_login: null,
    github_login_verified: false,
  }
}

describe('getOnboardingPath', () => {
  it('sends unfinished admins to the setup wizard', () => {
    expect(getOnboardingPath(makeUser('admin', false))).toBe('/onboarding')
  })

  it.each(['member', 'viewer'] as const)('sends an unfinished %s to the welcome tour', (role) => {
    expect(getOnboardingPath(makeUser(role, false))).toBe('/welcome')
  })

  it('returns null once onboarding is complete', () => {
    expect(getOnboardingPath(makeUser('admin', true))).toBeNull()
  })
})

describe('getPostAuthDestination', () => {
  it('prefers onboarding over the requested page while unfinished', () => {
    expect(getPostAuthDestination(makeUser('member', false), '/pull-requests/42')).toBe('/welcome')
  })

  it('keeps the requested page once onboarding is complete', () => {
    expect(getPostAuthDestination(makeUser('admin', true), '/pull-requests/42')).toBe('/pull-requests/42')
  })

  it('falls back to the requested page when the profile could not be loaded', () => {
    expect(getPostAuthDestination(null, '/dashboard')).toBe('/dashboard')
  })
})

describe('readStepParam', () => {
  it('maps a 1-based step to a 0-based index', () => {
    expect(readStepParam('3', 4)).toBe(2)
  })

  it.each([null, '', '0', '5', '-1', '2.5', 'abc'])('ignores %s', (value) => {
    expect(readStepParam(value, 4)).toBeNull()
  })
})

describe('GITHUB_LOGIN_PATTERN', () => {
  it.each(['octocat', 'octo-cat', 'a', 'A1-b2', 'a'.repeat(39)])('accepts %s', (login) => {
    expect(GITHUB_LOGIN_PATTERN.test(login)).toBe(true)
  })

  it.each(['', '-octo', 'octo-', 'oc--to', 'octo cat', 'octo/cat', 'a'.repeat(40)])('rejects "%s"', (login) => {
    expect(GITHUB_LOGIN_PATTERN.test(login)).toBe(false)
  })
})

describe('parseUser onboarding fields', () => {
  const base = { id: 'u1', email: 'a@acme.dev', role: 'member' }

  it('reads onboarding state from the profile', () => {
    const user = parseUser({
      ...base,
      onboarding_completed: false,
      onboarding_step: 2,
      github_login: 'octocat',
      github_login_verified: true,
    })
    expect(user).toMatchObject({
      onboarding_completed: false,
      onboarding_step: 2,
      github_login: 'octocat',
      github_login_verified: true,
    })
  })

  it('treats a profile without onboarding fields as onboarded, so nobody is trapped in the wizard', () => {
    const user = parseUser(base)
    expect(user.onboarding_completed).toBe(true)
    expect(user.onboarding_step).toBe(0)
    expect(user.github_login).toBeNull()
    expect(user.github_login_verified).toBe(false)
  })

  it('rejects malformed step values instead of trusting them', () => {
    expect(parseUser({ ...base, onboarding_step: -3 }).onboarding_step).toBe(0)
    expect(parseUser({ ...base, onboarding_step: '2' }).onboarding_step).toBe(0)
  })
})

describe('parseUnifiedDiff', () => {
  it('numbers added lines and drops file headers and the trailing newline', () => {
    const lines = parseUnifiedDiff(
      'diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,3 @@\n import os\n+\n+print(os.sep)\n',
    )
    expect(lines.map((l) => [l.type, l.newLineNumber])).toEqual([
      ['header', null],
      ['normal', 1],
      ['add', 2],
      ['add', 3],
    ])
    expect(lines[3].content).toBe('print(os.sep)')
  })

  it('tracks old line numbers on deletions', () => {
    const lines = parseUnifiedDiff('@@ -10,2 +10,1 @@\n-old\n keep')
    expect(lines.map((l) => [l.type, l.oldLineNumber, l.newLineNumber])).toEqual([
      ['header', null, null],
      ['del', 10, null],
      ['normal', 11, 10],
    ])
  })

  it('returns nothing for an empty patch', () => {
    expect(parseUnifiedDiff(null)).toEqual([])
  })
})
