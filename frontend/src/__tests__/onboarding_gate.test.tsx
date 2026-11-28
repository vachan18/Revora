/**
 * OnboardingGate sends unfinished users to their role's onboarding flow (Issue #145).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { OnboardingGate } from '../components/onboarding-gate'
import { UserContext, type UserContextValue, type UserStatus } from '../context/user-context-def'
import type { User, UserRole } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

let container: HTMLDivElement
let root: Root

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

function ctx(user: User | null, status: UserStatus): UserContextValue {
  return { user, status, loading: status === 'loading', error: null, refreshUser: vi.fn(), clearUser: vi.fn() }
}

async function renderAt(value: UserContextValue, path = '/pull-requests/7') {
  await act(async () => {
    root.render(
      <UserContext.Provider value={value}>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route element={<OnboardingGate />}>
              <Route path="/pull-requests/7" element={<div>pr page</div>} />
            </Route>
            <Route path="/onboarding" element={<div>admin wizard</div>} />
            <Route path="/welcome" element={<div>welcome tour</div>} />
          </Routes>
        </MemoryRouter>
      </UserContext.Provider>,
    )
  })
}

beforeEach(() => {
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
})

describe('OnboardingGate', () => {
  it('redirects an unfinished admin deep link to the setup wizard', async () => {
    await renderAt(ctx(makeUser('admin', false), 'authenticated'))
    expect(container.textContent).toBe('admin wizard')
  })

  it.each(['member', 'viewer'] as const)('redirects an unfinished %s to the welcome tour', async (role) => {
    await renderAt(ctx(makeUser(role, false), 'authenticated'))
    expect(container.textContent).toBe('welcome tour')
  })

  it('lets a user who finished onboarding through to the requested page', async () => {
    await renderAt(ctx(makeUser('member', true), 'authenticated'))
    expect(container.textContent).toBe('pr page')
  })

  it('keeps the known user in place while the profile is refetched', async () => {
    await renderAt(ctx(makeUser('admin', true), 'loading'))
    expect(container.textContent).toBe('pr page')
  })

  it('shows a loader, not the page, before the first profile arrives', async () => {
    await renderAt(ctx(null, 'loading'))
    expect(container.querySelector('[data-testid="onboarding-gate-loading"]')).not.toBeNull()
    expect(container.textContent).not.toContain('pr page')
  })

  it('steps aside without a profile so session and error handling apply', async () => {
    await renderAt(ctx(null, 'error'))
    expect(container.textContent).toBe('pr page')
  })
})
