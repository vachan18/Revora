/**
 * Getting Started checklist on the dashboard (Issue #145).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { OnboardingChecklist } from '../components/shared/onboarding-checklist'
import { onboardingApi } from '../services/api'
import type { OnboardingStatus } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

let container: HTMLDivElement
let root: Root

function status(overrides: Partial<OnboardingStatus> = {}): OnboardingStatus {
  return {
    flow: 'admin',
    completed: true,
    current_step: 1,
    total_steps: 4,
    needs_workspace: false,
    checklist: [
      { id: 'workspace', label: 'Create your workspace', done: true, href: '/onboarding' },
      { id: 'ai_provider', label: 'Connect an AI provider', done: true, href: '/settings/ai' },
      { id: 'github_app', label: 'Install the GitHub App', done: false, href: '/onboarding?step=3' },
      { id: 'repositories', label: 'Monitor a repository', done: false, href: '/repositories' },
    ],
    checklist_complete: false,
    ...overrides,
  }
}

async function render() {
  await act(async () => {
    root.render(
      <MemoryRouter>
        <OnboardingChecklist />
      </MemoryRouter>,
    )
  })
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0))
  })
}

const banner = () => container.querySelector('[data-testid="onboarding-checklist"]')
const toggle = () => container.querySelector<HTMLButtonElement>('button[aria-controls]')!

beforeEach(() => {
  window.localStorage.clear()
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
  vi.restoreAllMocks()
})

describe('OnboardingChecklist', () => {
  it('shows progress and links the unfinished items', async () => {
    vi.spyOn(onboardingApi, 'getStatus').mockResolvedValue(status())
    await render()

    expect(container.querySelector('[data-testid="onboarding-checklist-count"]')?.textContent).toBe('2/4 completed')
    const progress = container.querySelector('progress')!
    expect([progress.value, progress.max]).toEqual([2, 4])
    const links = [...container.querySelectorAll('a')].map((a) => [a.textContent, a.getAttribute('href')])
    expect(links).toEqual([
      ['Install the GitHub App', '/onboarding?step=3'],
      ['Monitor a repository', '/repositories'],
    ])
  })

  it.each([
    ['onboarding is still in progress', { completed: false }],
    ['every item is done', { checklist_complete: true }],
  ])('stays hidden while %s', async (_, overrides) => {
    vi.spyOn(onboardingApi, 'getStatus').mockResolvedValue(status(overrides))
    await render()
    expect(banner()).toBeNull()
  })

  it('stays out of the way when the status cannot be loaded', async () => {
    vi.spyOn(onboardingApi, 'getStatus').mockRejectedValue(new Error('500'))
    await render()
    expect(banner()).toBeNull()
  })

  it('collapses and remembers the choice', async () => {
    vi.spyOn(onboardingApi, 'getStatus').mockResolvedValue(status())
    await render()

    expect(toggle().getAttribute('aria-expanded')).toBe('true')
    await act(async () => toggle().click())
    expect(toggle().getAttribute('aria-expanded')).toBe('false')
    expect(container.querySelector('ul')?.hidden).toBe(true)

    await act(async () => root.unmount())
    root = createRoot(container)
    await render()
    expect(toggle().getAttribute('aria-expanded')).toBe('false')
  })

  it('still renders when storage is unavailable', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(onboardingApi, 'getStatus').mockResolvedValue(status())
    await render()

    expect(banner()).not.toBeNull()
    await act(async () => toggle().click())
    expect(toggle().getAttribute('aria-expanded')).toBe('false')
  })
})
