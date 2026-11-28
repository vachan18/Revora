/**
 * Sign-in loads the real user profile before the app shell renders (Issue #228).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { AuthPage } from '../pages/auth'
import { UserContext, type UserContextValue } from '../context/user-context-def'
import { ApiClientError, apiClient, authApi } from '../services/api'
import type { User } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

const admin: User = {
  id: 'user-admin',
  email: 'ada@acme.dev',
  full_name: 'Ada Admin',
  role: 'admin',
  is_active: true,
  organization_id: 'org-1',
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-01T00:00:00Z',
  onboarding_completed: true,
  onboarding_step: 0,
  github_login: null,
  github_login_verified: false,
}

let container: HTMLDivElement
let root: Root
let events: string[]

function makeContext(): UserContextValue {
  return {
    user: null,
    status: 'unauthenticated',
    loading: false,
    error: null,
    refreshUser: vi.fn(async () => {
      events.push('refreshUser')
      return admin
    }),
    clearUser: vi.fn(),
  }
}

const Dashboard: React.FC = () => {
  events.push('dashboard')
  return <div>dashboard</div>
}

async function renderAuth(value: UserContextValue, url: string) {
  await act(async () => {
    root.render(
      <UserContext.Provider value={value}>
        <MemoryRouter initialEntries={[url]}>
          <Routes>
            <Route path="/login" element={<AuthPage />} />
            <Route path="/dashboard" element={<Dashboard />} />
          </Routes>
        </MemoryRouter>
      </UserContext.Provider>,
    )
  })
}

function typeInto(selector: string, value: string) {
  const input = container.querySelector<HTMLInputElement>(selector)
  if (!input) throw new Error(`missing ${selector}`)
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
  setter?.call(input, value)
  input.dispatchEvent(new Event('input', { bubbles: true }))
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  events = []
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

describe('AuthPage profile refresh', () => {
  it('email/password sign-in refreshes the profile before navigating into the app', async () => {
    // Generated per run so no credential-shaped literal is committed.
    const password = crypto.randomUUID()
    const login = vi.spyOn(authApi, 'login').mockResolvedValue({ access_token: 'token-abc', token_type: 'bearer' } as never)
    const value = makeContext()
    await renderAuth(value, '/login')

    await act(async () => {
      typeInto('#auth-email', 'ada@acme.dev')
      typeInto('#auth-password', password)
    })
    await act(async () => {
      container.querySelector<HTMLButtonElement>('button[type="submit"]')?.click()
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000)
    })

    expect(login).toHaveBeenCalledWith('ada@acme.dev', password)
    expect(value.refreshUser).toHaveBeenCalledTimes(1)
    expect(container.textContent).toContain('dashboard')
    expect(events.indexOf('refreshUser')).toBeLessThan(events.indexOf('dashboard'))
  })

  it('GitHub OAuth callback refreshes the profile before navigating into the app', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({ access_token: 'token-oauth' })
    const value = makeContext()
    await renderAuth(value, '/login?code=handoff-123')
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000)
    })

    expect(post).toHaveBeenCalledWith('/auth/github/exchange', { code: 'handoff-123' })
    expect(value.refreshUser).toHaveBeenCalledTimes(1)
    expect(container.textContent).toContain('dashboard')
    expect(events.indexOf('refreshUser')).toBeLessThan(events.indexOf('dashboard'))
  })

  it('does not refresh the profile when sign-in fails', async () => {
    vi.spyOn(authApi, 'login').mockRejectedValue(new ApiClientError('Invalid credentials', 401))
    const value = makeContext()
    await renderAuth(value, '/login')

    await act(async () => {
      typeInto('#auth-email', 'ada@acme.dev')
      typeInto('#auth-password', crypto.randomUUID())
    })
    await act(async () => {
      container.querySelector<HTMLButtonElement>('button[type="submit"]')?.click()
    })

    expect(value.refreshUser).not.toHaveBeenCalled()
    expect(container.textContent).toContain('Invalid credentials')
  })
})
