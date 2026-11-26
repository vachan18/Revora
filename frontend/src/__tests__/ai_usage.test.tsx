import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { AIUsagePage } from '../pages/ai-usage'
import { AIBudgetCard } from '../components/shared/ai-budget-card'
import { ReviewAIUsage } from '../components/shared/review-ai-usage'
import { aiUsageApi, ApiClientError } from '../services/api'
import { formatMs, formatRate, formatUsd } from '../lib/ai-usage-format'
import { validateBudgetForm } from '../lib/ai-budget'
import type {
  AIBudgetStatus,
  AIModelQualityReport,
  AIReviewCost,
  AIUsageSummary,
  AIUsageTotals,
  ReviewAIUsage as ReviewAIUsageData,
} from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

const totals: AIUsageTotals = {
  calls: 4,
  successful_calls: 3,
  failed_calls: 1,
  skipped_calls: 1,
  cache_hits: 0,
  fallback_calls: 1,
  unpriced_calls: 1,
  input_tokens: 12_500,
  output_tokens: 1_250,
  cost_usd: 1.25,
  error_rate: 0.25,
  fallback_rate: 0.3333,
  avg_latency_ms: 1200,
  p50_latency_ms: 1000,
  p95_latency_ms: 3000,
}

const summary: AIUsageSummary = {
  window_days: 30,
  window_start: '2026-10-27T00:00:00Z',
  window_end: '2026-11-26T00:00:00Z',
  totals,
  by_model: [
    { provider: 'openai', model: 'gpt-5', calls: 2, failed_calls: 0, fallback_calls: 1, unpriced_calls: 0,
      input_tokens: 5000, output_tokens: 500, cost_usd: 1.25, error_rate: 0, p95_latency_ms: 3000 },
    { provider: 'anthropic', model: 'mystery-model', calls: 1, failed_calls: 0, fallback_calls: 0, unpriced_calls: 1,
      input_tokens: 100, output_tokens: 10, cost_usd: null, error_rate: 0, p95_latency_ms: 900 },
  ],
  by_operation: [{ operation: 'review', calls: 4, cost_usd: 1.25 }],
  daily: [
    { date: '2026-11-25', calls: 1, cost_usd: 0.25 },
    { date: '2026-11-26', calls: 3, cost_usd: 1.0 },
  ],
}

const reviews: AIReviewCost[] = [
  { review_id: 'rev-1', pull_request_id: 'pr-1', pr_number: 42, pr_title: 'Add billing', repository_id: 'repo-1',
    repository_name: 'acme/api', first_call_at: '2026-11-26T10:00:00Z', calls: 3, failed_calls: 1, fallback_calls: 1,
    unpriced_calls: 0, cost_usd: 1.25, total_latency_ms: 4500 },
]

const models: AIModelQualityReport = {
  window_days: 30,
  models: [
    { provider: 'openai', model: 'gpt-5', findings: 10, confirmed_findings: 8, dismissed_false_positives: 2,
      false_positive_rate: 0.2, accuracy: 0.8, review_calls: 2, reviews: 1, cost_usd: 1.25,
      avg_cost_per_review_usd: 1.25, p95_latency_ms: 3000,
      benchmark: { run_id: 'b1', created_at: '2026-11-20T00:00:00Z', dataset_version: '2026-11-26', mode: 'ai',
        case_count: 16, precision: 0.9, recall: 0.8, f1_score: 0.85, false_positive_rate: 0.1, passed_gates: true } },
  ],
}

const budget: AIBudgetStatus = {
  budget: { monthly_budget_usd: 100, warning_threshold_pct: 80, critical_threshold_pct: 100, enabled: true },
  month_start: '2026-11-01T00:00:00Z',
  spend_usd: 85,
  unpriced_calls: 1,
  utilization_pct: 85,
  level: 'warning',
}

const flush = () =>
  act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0))
  })

function typeInto(input: HTMLInputElement, value: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
  setter.call(input, value)
  input.dispatchEvent(new Event('input', { bubbles: true }))
}

describe('AI usage formatting and validation (Issue #117)', () => {
  it('never shows an unpriced cost as $0', () => {
    expect(formatUsd(null)).toBe('—')
    expect(formatUsd(0)).toBe('$0.00')
    expect(formatUsd(0.0042)).toBe('$0.0042')
    expect(formatUsd(1234.5)).toMatch(/^\$1,?234\.50$/)
    expect(formatRate(null)).toBe('—')
    expect(formatRate(0.25)).toBe('25.0%')
    expect(formatMs(850)).toBe('850 ms')
    expect(formatMs(3000)).toBe('3.0 s')
  })

  it('validates the budget form like the server does', () => {
    const ok = { amount: '250.50', warning: '80', critical: '100', enabled: true }
    expect(validateBudgetForm(ok)).toBeNull()
    expect(validateBudgetForm({ ...ok, amount: '' })).toMatch(/greater than \$0/)
    expect(validateBudgetForm({ ...ok, amount: '0' })).toMatch(/greater than \$0/)
    expect(validateBudgetForm({ ...ok, amount: '10.001' })).toMatch(/two decimal/)
    expect(validateBudgetForm({ ...ok, amount: '2000000' })).toMatch(/at most/)
    expect(validateBudgetForm({ ...ok, warning: '0' })).toMatch(/Warning threshold/)
    expect(validateBudgetForm({ ...ok, critical: '500' })).toMatch(/Critical threshold/)
    expect(validateBudgetForm({ ...ok, warning: '90', critical: '90' })).toMatch(/higher than the warning/)
  })
})

describe('AI usage UI (Issue #117)', () => {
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

  const renderPage = async () => {
    act(() => {
      root.render(
        <MemoryRouter>
          <AIUsagePage />
        </MemoryRouter>
      )
    })
    await flush()
  }

  it('shows spend, budget status, models with benchmark quality and the costliest reviews', async () => {
    vi.spyOn(aiUsageApi, 'getSummary').mockResolvedValue(summary)
    vi.spyOn(aiUsageApi, 'getTopReviews').mockResolvedValue(reviews)
    vi.spyOn(aiUsageApi, 'getModels').mockResolvedValue(models)
    vi.spyOn(aiUsageApi, 'getBudget').mockResolvedValue(budget)
    await renderPage()

    const text = container.textContent || ''
    expect(text).toContain('Approaching budget')
    expect(text).toContain('$85.00 of $100.00')
    expect(text).toContain('1 unpriced call(s) not included')
    expect(text).toContain('25.0%') // error rate
    expect(text).toContain('3.0 s') // p95
    expect(text).toContain('0.85') // benchmark F1
    expect(text).toContain('gates passed')
    expect(container.querySelector('[role="progressbar"]')?.getAttribute('aria-valuenow')).toBe('85')

    const unpricedRow = Array.from(container.querySelectorAll('tr')).find((r) => r.textContent?.includes('mystery-model'))
    expect(unpricedRow?.textContent).toContain('—')
    expect(unpricedRow?.textContent).not.toContain('$0.00')

    const prLink = container.querySelector('a[href="/pull-requests/pr-1"]')
    expect(prLink?.textContent).toBe('#42 Add billing')
  })

  it('reloads for the selected window', async () => {
    const getSummary = vi.spyOn(aiUsageApi, 'getSummary').mockResolvedValue(summary)
    vi.spyOn(aiUsageApi, 'getTopReviews').mockResolvedValue(reviews)
    vi.spyOn(aiUsageApi, 'getModels').mockResolvedValue(models)
    vi.spyOn(aiUsageApi, 'getBudget').mockResolvedValue(budget)
    await renderPage()
    expect(getSummary).toHaveBeenLastCalledWith(30)

    const week = Array.from(container.querySelectorAll('button')).find((b) => b.textContent === '7 days')!
    act(() => week.click())
    await flush()
    expect(getSummary).toHaveBeenLastCalledWith(7)
    expect(week.getAttribute('aria-pressed')).toBe('true')
  })

  it('shows an empty state when there were no AI calls', async () => {
    const empty = { ...summary, by_model: [], by_operation: [], daily: [],
      totals: { ...totals, calls: 0, skipped_calls: 0, cache_hits: 0, cost_usd: null } }  // prettier-ignore
    vi.spyOn(aiUsageApi, 'getSummary').mockResolvedValue(empty)
    vi.spyOn(aiUsageApi, 'getTopReviews').mockResolvedValue([])
    vi.spyOn(aiUsageApi, 'getModels').mockResolvedValue({ window_days: 30, models: [] })
    vi.spyOn(aiUsageApi, 'getBudget').mockResolvedValue({ ...budget, budget: null, level: 'unconfigured', utilization_pct: null })
    await renderPage()

    const text = container.textContent || ''
    expect(text).toContain('No AI calls in this window')
    expect(text).toContain('No budget set')
  })

  it('shows a retryable error state', async () => {
    const getSummary = vi.spyOn(aiUsageApi, 'getSummary').mockRejectedValueOnce(new ApiClientError('Server unavailable', 503))
    vi.spyOn(aiUsageApi, 'getTopReviews').mockResolvedValue(reviews)
    vi.spyOn(aiUsageApi, 'getModels').mockResolvedValue(models)
    vi.spyOn(aiUsageApi, 'getBudget').mockResolvedValue(budget)
    await renderPage()
    expect(container.textContent).toContain('AI usage unavailable')
    expect(container.textContent).toContain('Server unavailable')

    getSummary.mockResolvedValue(summary)
    const retry = Array.from(container.querySelectorAll('button')).find((b) => b.textContent === 'Retry Action')!
    act(() => retry.click())
    await flush()
    expect(container.textContent).toContain('Approaching budget')
  })

  it('shows the error state for an unexpected payload instead of crashing', async () => {
    vi.spyOn(aiUsageApi, 'getSummary').mockResolvedValue({ items: [] } as unknown as AIUsageSummary)
    vi.spyOn(aiUsageApi, 'getTopReviews').mockResolvedValue(reviews)
    vi.spyOn(aiUsageApi, 'getModels').mockResolvedValue(models)
    vi.spyOn(aiUsageApi, 'getBudget').mockResolvedValue(budget)
    await renderPage()
    expect(container.textContent).toContain('AI usage unavailable')
  })

  describe('budget card', () => {
    const renderCard = async () => {
      act(() => {
        root.render(
          <MemoryRouter>
            <AIBudgetCard />
          </MemoryRouter>
        )
      })
      await flush()
    }

    it('loads the current budget and saves a valid change', async () => {
      vi.spyOn(aiUsageApi, 'getBudget').mockResolvedValue(budget)
      const update = vi.spyOn(aiUsageApi, 'updateBudget').mockResolvedValue({ ...budget, level: 'ok', utilization_pct: 42.5,
        budget: { ...budget.budget!, monthly_budget_usd: 200 } })  // prettier-ignore
      await renderCard()

      const amount = container.querySelector<HTMLInputElement>('#ai-budget-amount')!
      expect(amount.value).toBe('100')
      expect(container.querySelector('[data-testid="ai-budget-status"]')?.textContent).toContain('85%')

      act(() => typeInto(amount, '200'))
      await act(async () => {
        container.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      })
      await flush()

      expect(update).toHaveBeenCalledWith({
        monthly_budget_usd: 200,
        warning_threshold_pct: 80,
        critical_threshold_pct: 100,
        enabled: true,
      })
      expect(container.textContent).toContain('AI budget saved.')
      expect(container.querySelector('[data-testid="ai-budget-status"]')?.textContent).toContain('43%')
    })

    it('blocks invalid input before calling the API', async () => {
      vi.spyOn(aiUsageApi, 'getBudget').mockResolvedValue(budget)
      const update = vi.spyOn(aiUsageApi, 'updateBudget')
      await renderCard()

      act(() => typeInto(container.querySelector<HTMLInputElement>('#ai-budget-critical')!, '50'))
      await act(async () => {
        container.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      })
      expect(update).not.toHaveBeenCalled()
      expect(container.querySelector('[role="alert"]')?.textContent).toContain('higher than the warning threshold')
    })

    it('shows server errors and a retryable load failure', async () => {
      const getBudget = vi.spyOn(aiUsageApi, 'getBudget').mockRejectedValueOnce(new Error('down'))
      await renderCard()
      expect(container.textContent).toContain('The AI budget could not be loaded.')

      getBudget.mockResolvedValue(budget)
      const retry = Array.from(container.querySelectorAll('button')).find((b) => b.textContent === 'Retry')!
      act(() => retry.click())
      await flush()
      expect(container.querySelector<HTMLInputElement>('#ai-budget-amount')?.value).toBe('100')

      vi.spyOn(aiUsageApi, 'updateBudget').mockRejectedValue(new ApiClientError('Requires one of roles', 403))
      await act(async () => {
        container.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      })
      await flush()
      expect(container.querySelector('[role="alert"]')?.textContent).toContain('Requires one of roles')
    })
  })

  describe('per-review panel', () => {
    const usage: ReviewAIUsageData = {
      review_id: 'rev-1',
      truncated: false,
      totals: { ...totals, calls: 2, failed_calls: 1, unpriced_calls: 0, cost_usd: 0.02 },
      calls: [
        { id: 'c1', created_at: '2026-11-26T10:00:00Z', operation: 'review', provider: 'anthropic',
          model: 'claude-sonnet-4-5', outcome: 'error', error_category: 'rate_limited', http_status: 429,
          cache_status: null, is_fallback: false, failover_position: 0, job_attempt: 1, input_tokens: null,
          output_tokens: null, cost_usd: null, pricing_status: 'no_usage', latency_ms: 200 },
        { id: 'c2', created_at: '2026-11-26T10:00:01Z', operation: 'review', provider: 'openai', model: 'gpt-5',
          outcome: 'success', error_category: null, http_status: null, cache_status: null, is_fallback: true,
          failover_position: 1, job_attempt: 2, input_tokens: 1000, output_tokens: 100, cost_usd: 0.02,
          pricing_status: 'priced', latency_ms: 2800 },
      ],
    }  // prettier-ignore

    it('shows cost, latency and each provider attempt', async () => {
      vi.spyOn(aiUsageApi, 'getReviewUsage').mockResolvedValue(usage)
      act(() => root.render(<ReviewAIUsage reviewId="rev-1" />))
      await flush()

      const stats = Array.from(container.querySelectorAll('dl > div')).map((d) => d.textContent)
      expect(stats).toContain('Est. cost$0.02')
      expect(stats).toContain('AI time3.0 s')
      const text = container.textContent || ''
      expect(text).toContain('2 provider attempt(s)')
      expect(text).toContain('rate limited (HTTP 429)')
      expect(text).toContain('Fallback')
      expect(text).toContain('attempt 2')
    })

    it('renders nothing when the review made no AI calls', async () => {
      vi.spyOn(aiUsageApi, 'getReviewUsage').mockResolvedValue({ ...usage, calls: [] })
      act(() => root.render(<ReviewAIUsage reviewId="rev-1" />))
      await flush()
      expect(container.innerHTML).toBe('')
    })

    it('renders nothing instead of crashing on an unexpected payload', async () => {
      vi.spyOn(aiUsageApi, 'getReviewUsage').mockResolvedValue({ items: [], total: 0 } as unknown as ReviewAIUsageData)
      act(() => root.render(<ReviewAIUsage reviewId="rev-1" />))
      await flush()
      expect(container.innerHTML).toBe('')
    })

    it('offers a retry when loading fails', async () => {
      const get = vi.spyOn(aiUsageApi, 'getReviewUsage').mockRejectedValueOnce(new Error('boom'))
      act(() => root.render(<ReviewAIUsage reviewId="rev-1" />))
      await flush()
      expect(container.textContent).toContain('could not be loaded')

      get.mockResolvedValue(usage)
      act(() => Array.from(container.querySelectorAll('button')).find((b) => b.textContent === 'Retry')!.click())
      await flush()
      expect(container.textContent).toContain('2 provider attempt(s)')
    })
  })
})
