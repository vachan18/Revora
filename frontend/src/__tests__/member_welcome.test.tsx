/**
 * Member and viewer welcome tour at /welcome (Issue #145).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { MemberWelcome } from '../pages/onboarding/member-welcome'
import { UserContext, type UserContextValue } from '../context/user-context-def'
import { ApiClientError, onboardingApi, organizationApi, repositoryApi } from '../services/api'
import type { OnboardingStatus, User } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

let container: HTMLDivElement
let root: Root
let refreshUser: ReturnType<typeof vi.fn>

const member: User = {
  id: 'user-dev',
  email: 'dev@acme.dev',
  full_name: 'Dee Developer',
  role: 'member',
  is_active: true,
  organization_id: 'org-1',
  created_at: '',
  updated_at: '',
  onboarding_completed: false,
  onboarding_step: 0,
  github_login: null,
  github_login_verified: false,
}

const STATUS: OnboardingStatus = {
  flow: 'member',
  completed: false,
  current_step: 0,
  total_steps: 3,
  needs_workspace: false,
  checklist: [],
  checklist_complete: false,
}

async function render(user: User, url = '/welcome') {
  const value: UserContextValue = {
    user,
    status: 'authenticated',
    loading: false,
    error: null,
    refreshUser: refreshUser as unknown as UserContextValue['refreshUser'],
    clearUser: vi.fn(),
  }
  await act(async () => {
    root.render(
      <UserContext.Provider value={value}>
        <MemoryRouter initialEntries={[url]}>
          <Routes>
            <Route path="/welcome" element={<MemberWelcome />} />
            <Route path="/dashboard" element={<div>dashboard</div>} />
          </Routes>
        </MemoryRouter>
      </UserContext.Provider>,
    )
  })
  await flush()
}

async function flush() {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0))
  })
}

async function click(label: string) {
  const found = [...container.querySelectorAll('button')].find((b) => b.textContent?.trim().startsWith(label))
  if (!found) throw new Error(`no button "${label}" in: ${container.textContent}`)
  await act(async () => found.click())
  await flush()
}

async function typeLogin(value: string) {
  await act(async () => {
    const el = container.querySelector<HTMLInputElement>('input[name="github_login"]')!
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set?.call(el, value)
    el.dispatchEvent(new Event('input', { bubbles: true }))
  })
}

async function submitLogin() {
  await act(async () => container.querySelector<HTMLFormElement>('form')?.requestSubmit())
  await flush()
}

beforeEach(() => {
  refreshUser = vi.fn(async () => member)
  vi.spyOn(onboardingApi, 'getStatus').mockResolvedValue(STATUS)
  vi.spyOn(onboardingApi, 'saveStep').mockResolvedValue(STATUS)
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
  vi.restoreAllMocks()
})

describe('MemberWelcome', () => {
  it('introduces the team and connected repositories', async () => {
    vi.spyOn(organizationApi, 'getMine').mockResolvedValue({ id: 'org-1', name: 'Acme', slug: 'acme' })
    vi.spyOn(organizationApi, 'listMembers').mockResolvedValue([
      { id: 'user-dev', email: 'dev@acme.dev', full_name: 'Dee Developer', role: 'member', is_active: true },
      { id: 'user-ada', email: 'ada@acme.dev', full_name: 'Ada Admin', role: 'admin', is_active: true },
      { id: 'user-old', email: 'old@acme.dev', full_name: 'Gone', role: 'member', is_active: false },
    ])
    vi.spyOn(repositoryApi, 'list').mockResolvedValue({
      items: [{ id: 'r1', full_name: 'acme/api' }],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    } as never)
    await render(member)

    expect(container.textContent).toContain('Acme · 2 members')
    expect(container.textContent).toContain('Dee Developer (you)')
    expect(container.textContent).not.toContain('Gone')
    expect(container.textContent).toContain('acme/api')
  })

  it('does not call organization endpoints for a user without an organization', async () => {
    const getMine = vi.spyOn(organizationApi, 'getMine')
    await render({ ...member, organization_id: null })
    expect(getMine).not.toHaveBeenCalled()
    expect(container.textContent).toContain('You are not part of an organization yet')
  })

  it('validates the GitHub username before calling the API', async () => {
    const link = vi.spyOn(onboardingApi, 'linkGithub')
    await render(member, '/welcome?step=2')

    await typeLogin('-not-valid-')
    await submitLogin()

    expect(link).not.toHaveBeenCalled()
    expect(container.textContent).toContain('Use letters, numbers and single hyphens')
    expect(container.querySelector('input[name="github_login"]')?.getAttribute('aria-invalid')).toBe('true')
  })

  it('links the username and reports a conflict from the server', async () => {
    const link = vi
      .spyOn(onboardingApi, 'linkGithub')
      .mockRejectedValueOnce(new ApiClientError('That GitHub username is already linked to another REVORA account.', 409))
      .mockResolvedValueOnce({ ...member, github_login: 'octocat' })
    await render(member, '/welcome?step=2')

    await typeLogin('@OctoCat')
    await submitLogin()
    expect(link).toHaveBeenCalledWith('OctoCat')
    expect(container.textContent).toContain('already linked to another REVORA account')

    await submitLogin()
    expect(refreshUser).toHaveBeenCalled()
    expect(container.textContent).toContain('GitHub username saved.')
  })

  it('shows a verified link as confirmed without an input', async () => {
    await render({ ...member, github_login: 'octocat', github_login_verified: true }, '/welcome?step=2')
    expect(container.querySelector('input[name="github_login"]')).toBeNull()
    expect(container.textContent).toContain('verified through GitHub sign-in')
  })

  it('finishes the tour and lands on the dashboard', async () => {
    vi.spyOn(onboardingApi, 'demoReview').mockRejectedValue(new Error('offline'))
    const complete = vi.spyOn(onboardingApi, 'complete').mockResolvedValue({ ...STATUS, completed: true })
    await render(member, '/welcome?step=3')

    expect(container.textContent).toContain('Could not run the sample review: offline')
    await click('Finish tour')

    expect(complete).toHaveBeenCalledWith(false)
    expect(container.textContent).toBe('dashboard')
  })
})
