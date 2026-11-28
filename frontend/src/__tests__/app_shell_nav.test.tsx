/**
 * App shell renders the real signed-in user and gates navigation on the real role (Issue #228).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { Sidebar } from '../components/layout/sidebar'
import { MobileNav } from '../components/layout/mobile-nav'
import { AppLayout } from '../components/layout/app-layout'
import { UserContext, type UserContextValue, type UserStatus } from '../context/user-context-def'
import type { User, UserRole } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

vi.mock('../hooks/useTelemetry', () => ({
  useTelemetry: () => ({ criticalCount: 0, highCount: 0 }),
}))

vi.mock('../hooks/useSharedNotificationStream', () => ({
  useSharedNotificationStream: () => ({ unreadCount: 0, notifications: [] }),
}))

vi.mock('../context/notification-stream-context', () => ({
  NotificationStreamProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

vi.mock('../hooks/useTheme', () => ({
  useTheme: () => ({ theme: 'light', resolvedTheme: 'light', setTheme: vi.fn() }),
}))

const PLACEHOLDER = /Revora Engineer|@developer/

function makeUser(role: UserRole): User {
  return {
    id: `user-${role}`,
    email: `${role}.person@acme.dev`,
    full_name: `${role[0].toUpperCase()}${role.slice(1)} Person`,
    role,
    is_active: true,
    organization_id: 'org-1',
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
    onboarding_completed: true,
    onboarding_step: 0,
    github_login: null,
    github_login_verified: false,
  }
}

function makeContext(user: User | null, status: UserStatus, overrides: Partial<UserContextValue> = {}): UserContextValue {
  return {
    user,
    status,
    loading: status === 'loading',
    error: status === 'error' ? 'Service unavailable' : null,
    refreshUser: vi.fn(async () => user),
    clearUser: vi.fn(),
    ...overrides,
  }
}

let container: HTMLDivElement
let root: Root

beforeEach(() => {
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
  vi.restoreAllMocks()
})

async function renderNav(value: UserContextValue, nav: 'sidebar' | 'mobile') {
  await act(async () => {
    root.render(
      <UserContext.Provider value={value}>
        <MemoryRouter initialEntries={['/dashboard']}>
          {nav === 'sidebar' ? <Sidebar /> : <MobileNav open onClose={() => {}} />}
        </MemoryRouter>
      </UserContext.Provider>,
    )
  })
}

const linkLabels = () => Array.from(container.querySelectorAll('nav a')).map((a) => a.textContent?.trim() ?? '')

describe.each(['sidebar', 'mobile'] as const)('%s navigation', (nav) => {
  it('shows AI Usage, AI Settings and Settings to an admin', async () => {
    await renderNav(makeContext(makeUser('admin'), 'authenticated'), nav)
    const labels = linkLabels()
    expect(labels).toEqual(expect.arrayContaining(['AI Usage', 'AI Settings', 'Settings']))
  })

  it('shows Settings but no AI admin items to a member', async () => {
    await renderNav(makeContext(makeUser('member'), 'authenticated'), nav)
    const labels = linkLabels()
    expect(labels).toContain('Settings')
    expect(labels).not.toContain('AI Usage')
    expect(labels).not.toContain('AI Settings')
  })

  it('shows none of the restricted items to a viewer', async () => {
    await renderNav(makeContext(makeUser('viewer'), 'authenticated'), nav)
    const labels = linkLabels()
    expect(labels).not.toContain('Settings')
    expect(labels).not.toContain('AI Usage')
    expect(labels).not.toContain('AI Settings')
    expect(labels).toContain('Dashboard')
  })

  it('hides role-gated items and shows no placeholder identity while the profile loads', async () => {
    await renderNav(makeContext(null, 'loading'), nav)
    const labels = linkLabels()
    expect(labels).not.toContain('Settings')
    expect(labels).not.toContain('AI Usage')
    expect(container.textContent).not.toMatch(PLACEHOLDER)
    expect(container.querySelector('[data-testid="user-identity-loading"]')).not.toBeNull()
  })

  it("shows the real user's name and handle", async () => {
    await renderNav(makeContext(makeUser('admin'), 'authenticated'), nav)
    expect(container.textContent).toContain('Admin Person')
    expect(container.textContent).toContain('@admin.person')
    expect(container.textContent).not.toMatch(PLACEHOLDER)
  })

  it('falls back to the email when the user has no full name', async () => {
    await renderNav(makeContext({ ...makeUser('member'), full_name: null }, 'authenticated'), nav)
    expect(container.textContent).toContain('member.person@acme.dev')
  })

  it('shows a neutral note instead of a fake user when the profile failed to load', async () => {
    await renderNav(makeContext(null, 'error'), nav)
    expect(container.textContent).toContain('Profile unavailable')
    expect(container.textContent).not.toMatch(PLACEHOLDER)
  })
})

describe('AppLayout', () => {
  async function renderLayout(value: UserContextValue) {
    await act(async () => {
      root.render(
        <UserContext.Provider value={value}>
          <MemoryRouter initialEntries={['/dashboard']}>
            <Routes>
              <Route element={<AppLayout />}>
                <Route path="/dashboard" element={<div>dashboard</div>} />
              </Route>
            </Routes>
          </MemoryRouter>
        </UserContext.Provider>,
      )
    })
  }

  it('loads the profile on mount when it is still marked as signed out (stale from the login page)', async () => {
    const value = makeContext(null, 'unauthenticated')
    await renderLayout(value)
    expect(value.refreshUser).toHaveBeenCalledTimes(1)
  })

  it('does not refetch when the profile is already loaded', async () => {
    const value = makeContext(makeUser('admin'), 'authenticated')
    await renderLayout(value)
    expect(value.refreshUser).not.toHaveBeenCalled()
  })

  it('shows an error with a Retry button when /users/me failed', async () => {
    const value = makeContext(null, 'error')
    await renderLayout(value)
    const alert = container.querySelector('[role="alert"]')
    expect(alert?.textContent).toContain("couldn't load your profile")
    const retry = Array.from(alert?.querySelectorAll('button') ?? []).find((b) => b.textContent?.includes('Retry'))
    expect(retry).toBeDefined()

    await act(async () => retry?.click())
    expect(value.refreshUser).toHaveBeenCalledTimes(1)
  })
})
