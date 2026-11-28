/**
 * Admin setup wizard at /onboarding (Issue #145).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { AdminOnboardingWizard } from '../pages/onboarding/admin-wizard'
import { UserContext, type UserContextValue } from '../context/user-context-def'
import {
  apiClient,
  ApiClientError,
  integrationsApi,
  onboardingApi,
  organizationApi,
  settingsApi,
} from '../services/api'
import type { DemoReviewResult, OnboardingStatus } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

let container: HTMLDivElement
let root: Root
let refreshUser: ReturnType<typeof vi.fn>

function status(overrides: Partial<OnboardingStatus> = {}): OnboardingStatus {
  return {
    flow: 'admin',
    completed: false,
    current_step: 0,
    total_steps: 4,
    needs_workspace: false,
    checklist: [
      { id: 'workspace', label: 'Create your workspace', done: true, href: '/onboarding' },
      { id: 'ai_provider', label: 'Connect an AI provider', done: false, href: '/settings/ai' },
    ],
    checklist_complete: false,
    ...overrides,
  }
}

const DEMO: DemoReviewResult = {
  filename: 'app/users.py',
  diff_text: '@@ -1,1 +1,3 @@\n import sqlite3\n+def find_user(conn, username):\n+    query = "SELECT * FROM users WHERE username = \'%s\'" % username\n',
  result: {
    commit_sha: 'sample',
    findings: [
      {
        category: 'security',
        severity: 'critical',
        file_path: 'app/users.py',
        line_start: 3,
        line_end: 3,
        title: 'Hardcoded SQL Expression with String Formatting (SQL Injection)',
        description: 'Untrusted input is formatted into SQL.',
        suggested_remediation: 'Use parameters.',
        rule_id: 'B608',
      },
    ],
    summary: { total_findings: 1, provider_used: 'deterministic-static-engine', duration_ms: 12 },
  },
  suggested_fix: 'conn.execute(query, (username,))',
  is_sample: true,
}

function mockApis(initial: OnboardingStatus) {
  vi.spyOn(onboardingApi, 'getStatus').mockResolvedValue(initial)
  vi.spyOn(onboardingApi, 'saveStep').mockImplementation(async (step) => ({ ...initial, current_step: step, needs_workspace: false }))
  vi.spyOn(organizationApi, 'getMine').mockResolvedValue({ id: 'org-1', name: 'Acme', slug: 'acme' })
  vi.spyOn(integrationsApi, 'getGithubStatus').mockResolvedValue({
    configured: false,
    webhook_configured: false,
    message: '',
    install_url: null,
  })
  vi.spyOn(onboardingApi, 'demoReview').mockResolvedValue(DEMO)
}

async function render(url = '/onboarding') {
  const value: UserContextValue = {
    user: null,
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
            <Route path="/onboarding" element={<AdminOnboardingWizard />} />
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

function heading() {
  return container.querySelector('h1')?.textContent
}

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll('button')].find((b) => b.textContent?.trim().startsWith(label))
  if (!found) throw new Error(`no button "${label}" in: ${container.textContent}`)
  return found
}

async function click(label: string) {
  await act(async () => button(label).click())
  await flush()
}

function input(name: string): HTMLInputElement {
  const el = container.querySelector<HTMLInputElement>(`input[name="${name}"]`)
  if (!el) throw new Error(`missing input ${name}`)
  return el
}

async function type(name: string, value: string) {
  await act(async () => {
    const el = input(name)
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set?.call(el, value)
    el.dispatchEvent(new Event('input', { bubbles: true }))
  })
}

beforeEach(() => {
  refreshUser = vi.fn(async () => null)
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
  apiClient.clearToken()
  vi.restoreAllMocks()
})

describe('AdminOnboardingWizard', () => {
  it('requires a workspace name and offers no skip before the workspace exists', async () => {
    mockApis(status({ needs_workspace: true }))
    const setup = vi.spyOn(onboardingApi, 'setupWorkspace')
    await render()

    expect(heading()).toBe('Set up your workspace')
    expect(container.textContent).not.toContain('Skip to dashboard')
    await click('Save and continue')

    expect(setup).not.toHaveBeenCalled()
    expect(container.textContent).toContain('Enter a name for your workspace.')
    expect(input('organization_name').getAttribute('aria-invalid')).toBe('true')
  })

  it('creates the workspace, adopts the new session and moves on', async () => {
    mockApis(status({ needs_workspace: true }))
    const setup = vi.spyOn(onboardingApi, 'setupWorkspace').mockResolvedValue({
      organization_id: 'org-new',
      organization_name: 'Initech',
      review_preset: 'strict_security',
      tech_stack: ['python'],
      organization_created: true,
      session: { access_token: 'token-with-org' },
    })
    const setToken = vi.spyOn(apiClient, 'setToken')
    await render()

    await type('organization_name', 'Initech')
    await act(async () => container.querySelector<HTMLInputElement>('input[value="python"]')?.click())
    await act(async () => container.querySelector<HTMLInputElement>('input[value="strict_security"]')?.click())
    await click('Save and continue')

    expect(setup).toHaveBeenCalledWith({
      organization_name: 'Initech',
      tech_stack: ['python'],
      review_preset: 'strict_security',
    })
    expect(setToken).toHaveBeenCalledWith('token-with-org')
    expect(refreshUser).toHaveBeenCalled()
    expect(heading()).toBe('Connect an AI review engine')
    expect(container.querySelector('[aria-current="step"]')?.textContent).toContain('AI provider')
  })

  it('keeps entered data when going back and forward', async () => {
    mockApis(status())
    vi.spyOn(onboardingApi, 'setupWorkspace').mockResolvedValue({
      organization_id: 'org-1',
      organization_name: 'Acme Labs',
      review_preset: 'high_speed',
      tech_stack: ['go'],
      organization_created: false,
      session: null,
    })
    await render()

    expect(input('organization_name').value).toBe('Acme')
    await type('organization_name', 'Acme Labs')
    await act(async () => container.querySelector<HTMLInputElement>('input[value="go"]')?.click())
    await act(async () => container.querySelector<HTMLInputElement>('input[value="high_speed"]')?.click())
    await click('Save and continue')
    // No provider yet, so the AI step reads "Do this later" instead of "Continue".
    await click('Do this later')
    expect(heading()).toBe('Connect GitHub')
    await click('Back')
    await click('Back')

    expect(heading()).toBe('Set up your workspace')
    expect(input('organization_name').value).toBe('Acme Labs')
    expect(container.querySelector<HTMLInputElement>('input[value="go"]')?.checked).toBe(true)
    expect(container.querySelector<HTMLInputElement>('input[value="high_speed"]')?.checked).toBe(true)
  })

  it('skips to the dashboard and records the skip', async () => {
    mockApis(status({ current_step: 1 }))
    const complete = vi.spyOn(onboardingApi, 'complete').mockResolvedValue(status({ completed: true }))
    await render()

    await click('Skip to dashboard')

    expect(complete).toHaveBeenCalledWith(true)
    expect(refreshUser).toHaveBeenCalled()
    expect(container.textContent).toBe('dashboard')
  })

  it('clears the API key after a failed save and shows the error', async () => {
    mockApis(status({ current_step: 1 }))
    vi.spyOn(settingsApi, 'createAiProvider').mockRejectedValue(new ApiClientError('Invalid API key', 422))
    await render()

    await type('api_key', 'sk-test-not-a-real-key')
    await act(async () => container.querySelector<HTMLFormElement>('form')?.requestSubmit())
    await flush()

    expect(container.textContent).toContain('Invalid API key')
    expect(input('api_key').value).toBe('')
  })

  it('tests the new provider connection inline', async () => {
    mockApis(status({ current_step: 1 }))
    const create = vi.spyOn(settingsApi, 'createAiProvider').mockResolvedValue({
      id: 'prov-1',
      provider_name: 'groq',
      model_name: 'llama-3.3-70b-versatile',
      api_base_url: null,
      masked_api_key: 'gsk_****abcd',
      is_active: true,
      is_default: true,
    })
    const test = vi.spyOn(settingsApi, 'testAiProvider').mockResolvedValue({
      id: 'prov-1',
      provider_name: 'groq',
      model_name: 'llama-3.3-70b-versatile',
      healthy: true,
      message: 'Responded in 210 ms',
    })
    await render()

    await type('api_key', 'gsk-test-key')
    await act(async () => container.querySelector<HTMLFormElement>('form')?.requestSubmit())
    await flush()
    expect(create).toHaveBeenCalledWith(expect.objectContaining({ provider_name: 'groq', is_default: true }))
    expect(container.querySelector('input[name="api_key"]')).toBeNull()
    expect(container.textContent).toContain('gsk_****abcd')
    expect(container.textContent).not.toContain('gsk-test-key')

    await click('Test connection')
    expect(test).toHaveBeenCalledWith('prov-1')
    expect(container.textContent).toContain('Connection works: Responded in 210 ms')
  })

  it('explains an unconfigured GitHub App instead of showing a broken install link', async () => {
    mockApis(status({ current_step: 2 }))
    await render()
    expect(heading()).toBe('Connect GitHub')
    expect(container.textContent).toContain('not configured on this REVORA server')
    expect(container.querySelector('a[href*="github.com/apps"]')).toBeNull()
  })

  it('opens the deep-linked step and finishes from the demo review', async () => {
    mockApis(status())
    const complete = vi.spyOn(onboardingApi, 'complete').mockResolvedValue(status({ completed: true }))
    await render('/onboarding?step=4')

    expect(heading()).toBe('See REVORA review a pull request')
    expect(container.querySelectorAll('[data-testid="demo-finding"]')).toHaveLength(1)
    expect(container.textContent).toContain('Sample PR')
    await click('Apply suggested fix')
    expect(container.querySelector('[data-testid="demo-fix"]')?.textContent).toContain('(username,)')

    await click('Finish setup')
    expect(complete).toHaveBeenCalledWith(false)
    expect(container.textContent).toBe('dashboard')
  })

  it('shows a retryable error when progress cannot be loaded', async () => {
    const getStatus = vi.spyOn(onboardingApi, 'getStatus').mockRejectedValueOnce(new Error('Network down'))
    await render()
    expect(container.textContent).toContain('Network down')
    getStatus.mockResolvedValue(status())
    vi.spyOn(organizationApi, 'getMine').mockResolvedValue({ id: 'org-1', name: 'Acme', slug: 'acme' })
    await click('Retry')
    expect(heading()).toBe('Set up your workspace')
  })
})
