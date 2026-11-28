import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { ReviewJobRetry } from '../components/shared/review-job-retry'
import { isRetryableJob } from '../lib/review-job'
import { ToastContext, type ToastContextValue } from '../context/toast-context-def'
import { UserContext, type UserContextValue } from '../context/user-context-def'
import { apiClient, reviewApi, ApiClientError } from '../services/api'
import type { ReviewJobRetryResponse, ReviewJobSummary, UserRole } from '../types'

type OnRetried = (result: ReviewJobRetryResponse) => Promise<void>

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

const deadJob: ReviewJobSummary = {
  id: 'job-1',
  status: 'dead_letter',
  attempt_count: 5,
  max_attempts: 5,
  error_code: 'timeout',
  status_detail: 'Dead-lettered after 5 attempts: The review timed out. Retry the job to run it again.',
  dead_lettered_at: '2026-11-26T10:00:00Z',
  completed_at: '2026-11-26T10:00:00Z',
  created_at: '2026-11-26T09:00:00Z',
}

function makeToast(): ToastContextValue {
  return {
    toasts: [],
    showToast: vi.fn(),
    dismissToast: vi.fn(),
    clearAllToasts: vi.fn(),
    success: vi.fn(),
    error: vi.fn(),
    warning: vi.fn(),
    info: vi.fn(),
    critical: vi.fn(),
  }
}

let container: HTMLDivElement
let root: Root

beforeEach(() => {
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(() => {
  act(() => root.unmount())
  container.remove()
  vi.restoreAllMocks()
})

function render(
  job: ReviewJobSummary | null,
  { role = 'member', toast = makeToast(), onRetried = vi.fn<OnRetried>() }: { role?: UserRole; toast?: ToastContextValue; onRetried?: ReturnType<typeof vi.fn<OnRetried>> } = {},
) {
  const userValue: UserContextValue = {
    user: {
      id: 'user-1',
      email: 'dev@revora.test',
      full_name: 'Test Dev',
      role,
      is_active: true,
      organization_id: 'org-1',
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
      onboarding_completed: true,
      onboarding_step: 0,
      github_login: null,
      github_login_verified: false,
    },
    status: 'authenticated',
    loading: false,
    error: null,
    refreshUser: async () => null,
    clearUser: () => {},
  }
  act(() => {
    root.render(
      <UserContext.Provider value={userValue}>
        <ToastContext.Provider value={toast}>
          <ReviewJobRetry job={job} onRetried={onRetried} />
        </ToastContext.Provider>
      </UserContext.Provider>,
    )
  })
  return { toast, onRetried }
}

const retryButton = () =>
  Array.from(container.querySelectorAll('button')).find((b) => b.textContent?.includes('Retry'))

describe('ReviewJobRetry (Issue #182)', () => {
  it('only treats failed and dead-lettered jobs as retryable', () => {
    expect(isRetryableJob(deadJob)).toBe(true)
    expect(isRetryableJob({ ...deadJob, status: 'failed' })).toBe(true)
    for (const status of ['queued', 'processing', 'completed', 'cancelled'] as const) {
      expect(isRetryableJob({ ...deadJob, status })).toBe(false)
    }
    expect(isRetryableJob(null)).toBe(false)
    expect(isRetryableJob(undefined)).toBe(false)
  })

  it('renders nothing when the latest job is not retryable', () => {
    render({ ...deadJob, status: 'completed' })
    expect(container.querySelector('[data-testid="review-job-retry"]')).toBeNull()
    render(null)
    expect(container.querySelector('[data-testid="review-job-retry"]')).toBeNull()
  })

  it('shows the status detail and a retry button for members', () => {
    render(deadJob, { role: 'member' })
    expect(container.textContent).toContain('dead-lettered')
    expect(container.textContent).toContain(deadJob.status_detail)
    expect(retryButton()).toBeDefined()
  })

  it('hides the retry button from viewers but still explains the failure', () => {
    render({ ...deadJob, status: 'failed' }, { role: 'viewer' })
    expect(container.textContent).toContain('Review job failed')
    expect(retryButton()).toBeUndefined()
  })

  it('retries the job, toasts success and notifies the page', async () => {
    const result = {
      job_id: 'job-2', previous_job_id: 'job-1', review_id: 'rev-1',
      status: 'queued' as const, status_detail: 'Queued, waiting for a worker.', dispatched: true,
    }
    const retry = vi.spyOn(reviewApi, 'retryJob').mockResolvedValue(result)
    const { toast, onRetried } = render(deadJob, { role: 'admin' })

    await act(async () => {
      retryButton()!.click()
    })

    expect(retry).toHaveBeenCalledWith('job-1')
    expect(toast.success).toHaveBeenCalledTimes(1)
    expect(onRetried).toHaveBeenCalledWith(result)
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('disables the button while the retry is in flight', async () => {
    let resolve!: (v: never) => void
    vi.spyOn(reviewApi, 'retryJob').mockReturnValue(new Promise((r) => { resolve = r as typeof resolve }))
    render(deadJob)

    await act(async () => {
      retryButton()!.click()
    })
    const button = retryButton()!
    expect(button.disabled).toBe(true)
    expect(button.getAttribute('aria-busy')).toBe('true')
    await act(async () => {
      resolve({ job_id: 'j', previous_job_id: 'job-1', review_id: 'r', status: 'queued', status_detail: '', dispatched: true } as never)
    })
    expect(retryButton()!.disabled).toBe(false)
  })

  it('shows the backend conflict message when the retry is rejected', async () => {
    vi.spyOn(reviewApi, 'retryJob').mockRejectedValue(
      new ApiClientError('A newer job already exists for this review; retry that job instead.', 409, 'CONFLICT'),
    )
    const { toast, onRetried } = render(deadJob)

    await act(async () => {
      retryButton()!.click()
    })

    expect(toast.error).toHaveBeenCalledWith('Retry failed', 'A newer job already exists for this review; retry that job instead.')
    expect(onRetried).not.toHaveBeenCalled()
  })
})

describe('reviewApi.retryJob', () => {
  it('posts to the retry endpoint and surfaces the {error:{message}} body on failure', async () => {
    apiClient.clearToken()
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      statusText: 'Conflict',
      json: async () => ({ error: { code: 'CONFLICT', message: "Review job is 'queued'; only failed or dead-lettered jobs can be retried.", details: null } }),
    })
    globalThis.fetch = mockFetch

    const error = (await reviewApi.retryJob('job/1').catch((e: unknown) => e)) as ApiClientError
    expect(mockFetch.mock.calls[0][0]).toContain('/reviews/jobs/job%2F1/retry')
    expect(mockFetch.mock.calls[0][1].method).toBe('POST')
    expect(error).toBeInstanceOf(ApiClientError)
    expect(error.status).toBe(409)
    expect(error.code).toBe('CONFLICT')
    expect(error.message).toContain("only failed or dead-lettered jobs can be retried")
  })
})
