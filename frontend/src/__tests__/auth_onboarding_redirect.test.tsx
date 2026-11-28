/**
 * After sign-in, unfinished users land in their role's onboarding flow (Issue #145).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { AuthPage } from '../pages/auth'
import { UserContext, type UserContextValue } from '../context/user-context-def'
import { apiClient, authApi } from '../services/api'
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

function ctx(profile: User | null): UserContextValue {
  return {
    user: null,
    status: 'unauthenticated',
    loading: false,
    error: null,
    refreshUser: vi.fn(async () => profile),
    clearUser: vi.fn(),
  }
}

async function renderAuth(value: UserContextValue, url: string) {
  await act(async () => {
    root.render(
      <UserContext.Provider value={value}>
        <MemoryRouter initialEntries={[url]}>
          <Routes>
            <Route path="/login" element={<AuthPage />} />
            <Route path="/dashboard" element={<div>dashboard</div>} />
            <Route path="/pull-requests/9" element={<div>requested page</div>} />
            <Route path="/onboarding" element={<div>admin wizard</div>} />
            <Route path="/welcome" element={<div>welcome tour</div>} />
          </Routes>
        </MemoryRouter>
      </UserContext.Provider>,
    )
  })
}

function typeInto(selector: string, value: string) {
  const input = container.querySelector<HTMLInputElement>(selector)
  if (!input) throw new Error(`missing ${selector}`)
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set?.call(input, value)
  input.dispatchEvent(new Event('input', { bubbles: true }))
}

async function signInWithEmail(value: UserContextValue, url = '/login') {
  vi.spyOn(authApi, 'login').mockResolvedValue({ access_token: 'token-abc', token_type: 'bearer' } as never)
  await renderAuth(value, url)
  await act(async () => {
    typeInto('#auth-email', 'someone@acme.dev')
    typeInto('#auth-password', crypto.randomUUID())
  })
  await act(async () => {
    container.querySelector<HTMLButtonElement>('button[type="submit"]')?.click()
  })
  await act(async () => {
    await vi.advanceTimersByTimeAsync(1000)
  })
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
  apiClient.clearToken()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('post-sign-in onboarding redirect', () => {
  it('sends a new admin to the setup wizard', async () => {
    await signInWithEmail(ctx(makeUser('admin', false)))
    expect(container.textContent).toBe('admin wizard')
  })

  it('sends a new member to the welcome tour even when a page was requested', async () => {
    await signInWithEmail(ctx(makeUser('member', false)), '/login?from=%2Fpull-requests%2F9')
    expect(container.textContent).toBe('welcome tour')
  })

  it('takes a returning user straight to the requested page', async () => {
    await signInWithEmail(ctx(makeUser('admin', true)), '/login?from=%2Fpull-requests%2F9')
    expect(container.textContent).toBe('requested page')
  })

  it('takes a returning user to the dashboard by default', async () => {
    await signInWithEmail(ctx(makeUser('viewer', true)))
    expect(container.textContent).toBe('dashboard')
  })

  it('applies the same rule after GitHub sign-in', async () => {
    vi.spyOn(apiClient, 'post').mockResolvedValue({ access_token: 'token-oauth' })
    await renderAuth(ctx(makeUser('admin', false)), '/login?code=handoff-1')
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000)
    })
    expect(container.textContent).toBe('admin wizard')
  })
})
