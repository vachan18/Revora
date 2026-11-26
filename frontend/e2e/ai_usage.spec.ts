import { test, expect, type Page } from '@playwright/test'

// Issue #117: AI usage dashboard (admin), budget settings (admin), per-review AI cost panel (any repo member).

const json = (body: unknown, status = 200) => ({ status, contentType: 'application/json', body: JSON.stringify(body) })

const summary = {
  window_days: 30,
  window_start: '2026-10-27T00:00:00Z',
  window_end: '2026-11-26T00:00:00Z',
  totals: {
    calls: 12, successful_calls: 11, failed_calls: 1, skipped_calls: 2, cache_hits: 1, fallback_calls: 2,
    unpriced_calls: 1, input_tokens: 120000, output_tokens: 9000, cost_usd: 4.2, error_rate: 0.0833,
    fallback_rate: 0.1818, avg_latency_ms: 1800, p50_latency_ms: 1500, p95_latency_ms: 4200,
  },
  by_model: [
    { provider: 'anthropic', model: 'claude-sonnet-4-5', calls: 10, failed_calls: 1, fallback_calls: 0,
      unpriced_calls: 0, input_tokens: 100000, output_tokens: 8000, cost_usd: 4.2, error_rate: 0.1, p95_latency_ms: 4200 },
    { provider: 'ollama', model: 'local-llm', calls: 2, failed_calls: 0, fallback_calls: 2, unpriced_calls: 1,
      input_tokens: 20000, output_tokens: 1000, cost_usd: null, error_rate: 0, p95_latency_ms: 2500 },
  ],
  by_operation: [
    { operation: 'review', calls: 10, cost_usd: 4.0 },
    { operation: 'fix_suggestion', calls: 2, cost_usd: 0.2 },
  ],
  daily: [
    { date: '2026-11-24', calls: 4, cost_usd: 1.2 },
    { date: '2026-11-25', calls: 8, cost_usd: 3.0 },
  ],
}  // prettier-ignore

const budget = {
  budget: { monthly_budget_usd: 5, warning_threshold_pct: 80, critical_threshold_pct: 100, enabled: true },
  month_start: '2026-11-01T00:00:00Z',
  spend_usd: 4.2,
  unpriced_calls: 1,
  utilization_pct: 84,
  level: 'warning',
}

async function signInAs(page: Page, role: 'admin' | 'member') {
  // Catch-all first: later routes take precedence, so the specific stubs below win.
  await page.route('**/api/v1/**', (route) => route.fulfill(json({ items: [], total: 0 })))
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(json({ user_id: 'user-1', email: 'dev@revora.ai', role, organization_id: 'org-1' }))
  )
  await page.route('**/api/v1/users/me', (route) =>
    route.fulfill(json({ id: 'user-1', email: 'dev@revora.ai', role, display_name: 'Dev' }))
  )
  await page.goto('/login')
  await page.evaluate(() => localStorage.setItem('revora_token', 'test-e2e-session-token'))
}

test.describe('AI usage and cost (#117)', () => {
  test('admin sees spend against budget, model quality and switches the window', async ({ page }) => {
    await signInAs(page, 'admin')
    const summaryWindows: string[] = []
    await page.route('**/api/v1/ai-usage/summary**', (route) => {
      summaryWindows.push(new URL(route.request().url()).searchParams.get('days') ?? '')
      return route.fulfill(json(summary))
    })
    await page.route('**/api/v1/ai-usage/reviews**', (route) =>
      route.fulfill(
        json([
          { review_id: 'rev-1', pull_request_id: 'pr-1', pr_number: 42, pr_title: 'Add billing', repository_id: 'r',
            repository_name: 'acme/api', first_call_at: '2026-11-25T10:00:00Z', calls: 5, failed_calls: 1,
            fallback_calls: 1, unpriced_calls: 0, cost_usd: 2.5, total_latency_ms: 9000 },
        ])  // prettier-ignore
      )
    )
    await page.route('**/api/v1/ai-usage/models**', (route) =>
      route.fulfill(
        json({
          window_days: 30,
          models: [
            { provider: 'anthropic', model: 'claude-sonnet-4-5', findings: 20, confirmed_findings: 15,
              dismissed_false_positives: 5, false_positive_rate: 0.25, accuracy: 0.75, review_calls: 10, reviews: 4,
              cost_usd: 4.0, avg_cost_per_review_usd: 1.0, p95_latency_ms: 4200,
              benchmark: { run_id: 'b', created_at: '2026-11-20T00:00:00Z', dataset_version: '2026-11-26', mode: 'ai',
                case_count: 16, precision: 0.9, recall: 0.8, f1_score: 0.85, false_positive_rate: 0.1, passed_gates: true } },
          ],
        })  // prettier-ignore
      )
    )
    await page.route('**/api/v1/ai-usage/budget', (route) => route.fulfill(json(budget)))

    await page.goto('/ai-usage')

    await expect(page.getByRole('heading', { name: 'AI Usage & Cost' })).toBeVisible()
    const banner = page.getByTestId('ai-budget-banner')
    await expect(banner).toContainText('Approaching budget')
    await expect(banner).toContainText('$4.20 of $5.00')
    await expect(page.getByRole('progressbar', { name: 'Monthly AI budget used' })).toHaveAttribute('aria-valuenow', '84')

    const sonnetRow = page.getByRole('row').filter({ hasText: 'claude-sonnet-4-5' })
    await expect(sonnetRow).toContainText('25.0%') // production false-positive rate
    await expect(sonnetRow).toContainText('0.85') // benchmark F1
    const localRow = page.getByRole('row').filter({ hasText: 'local-llm' })
    await expect(localRow).toContainText('—') // unpriced, never $0
    await expect(page.getByRole('link', { name: '#42 Add billing' })).toHaveAttribute('href', '/pull-requests/pr-1')

    await page.getByRole('button', { name: '7 days' }).click()
    await expect(page.getByRole('button', { name: '7 days' })).toHaveAttribute('aria-pressed', 'true')
    await expect.poll(() => summaryWindows.at(-1)).toBe('7')
    expect(summaryWindows[0]).toBe('30')

    // Admin navigation exposes the page.
    await expect(page.getByRole('link', { name: 'AI Usage' }).first()).toBeVisible()
  })

  test('members cannot open the organization AI usage page', async ({ page }) => {
    await signInAs(page, 'member')
    let usageRequested = false
    await page.route('**/api/v1/ai-usage/**', (route) => {
      usageRequested = true
      return route.fulfill(json({ error: { message: 'Requires one of roles' } }, 403))
    })

    await page.goto('/ai-usage')
    await expect(page.getByTestId('forbidden-state')).toBeVisible()
    await expect(page.getByRole('link', { name: 'AI Usage' })).toHaveCount(0)
    expect(usageRequested).toBe(false)
  })

  test('admin saves a monthly budget from AI Settings', async ({ page }) => {
    await signInAs(page, 'admin')
    await page.route('**/api/v1/settings/ai-providers', (route) => route.fulfill(json([])))
    let saved: unknown = null
    await page.route('**/api/v1/ai-usage/budget', (route) => {
      if (route.request().method() === 'PUT') {
        saved = route.request().postDataJSON()
        return route.fulfill(json({ ...budget, budget: { ...budget.budget, monthly_budget_usd: 50 }, utilization_pct: 8.4, level: 'ok' }))
      }
      return route.fulfill(json(budget))
    })

    await page.goto('/settings/ai')
    const card = page.getByTestId('ai-budget-card')
    await expect(card.getByLabel('Monthly budget (USD)')).toHaveValue('5')

    // Client-side validation blocks an inverted threshold pair.
    await card.getByLabel('Critical at (%)').fill('50')
    await card.getByRole('button', { name: 'Save budget' }).click()
    await expect(card.getByRole('alert')).toContainText('higher than the warning threshold')
    expect(saved).toBeNull()

    await card.getByLabel('Critical at (%)').fill('100')
    await card.getByLabel('Monthly budget (USD)').fill('50')
    await card.getByRole('button', { name: 'Save budget' }).click()
    await expect(card).toContainText('AI budget saved.')
    expect(saved).toEqual({ monthly_budget_usd: 50, warning_threshold_pct: 80, critical_threshold_pct: 100, enabled: true })
    await expect(card.getByTestId('ai-budget-status')).toContainText('8%')
  })

  test('PR detail shows the review AI cost and each provider attempt to a member', async ({ page }) => {
    await signInAs(page, 'member')
    const now = new Date().toISOString()
    await page.route('**/api/v1/pull-requests/pr-1', (route) =>
      route.fulfill(
        json({
          id: 'pr-1', pr_number: 42, repository_id: 'repo-1',
          repository: { name: 'api', full_name: 'acme/api', owner_login: 'acme' }, title: 'Add billing', state: 'open',
          author_login: 'dev', source_branch: 'feature', target_branch: 'main', created_at: now, updated_at: now,
        })  // prettier-ignore
      )
    )
    await page.route('**/api/v1/pull-requests/pr-1/diff', (route) => route.fulfill(json([])))
    await page.route('**/api/v1/reviews?**', (route) =>
      route.fulfill(
        json({ items: [{ id: 'rev-1', status: 'completed', created_at: now, updated_at: now, total_findings: 0 }], total: 1 })
      )
    )
    await page.route('**/api/v1/reviews/rev-1/ai-usage', (route) =>
      route.fulfill(
        json({
          review_id: 'rev-1',
          truncated: false,
          totals: { ...summary.totals, calls: 2, failed_calls: 1, fallback_calls: 1, unpriced_calls: 0, cost_usd: 0.03 },
          calls: [
            { id: 'c1', created_at: now, operation: 'review', provider: 'anthropic', model: 'claude-sonnet-4-5',
              outcome: 'error', error_category: 'rate_limited', http_status: 429, cache_status: null, is_fallback: false,
              failover_position: 0, job_attempt: 1, input_tokens: null, output_tokens: null, cost_usd: null,
              pricing_status: 'no_usage', latency_ms: 250 },
            { id: 'c2', created_at: now, operation: 'review', provider: 'openai', model: 'gpt-5', outcome: 'success',
              error_category: null, http_status: null, cache_status: null, is_fallback: true, failover_position: 1,
              job_attempt: 1, input_tokens: 1500, output_tokens: 120, cost_usd: 0.03, pricing_status: 'priced',
              latency_ms: 3100 },
          ],
        })  // prettier-ignore
      )
    )

    await page.goto('/pull-requests/pr-1')
    const panel = page.getByTestId('review-ai-usage')
    await expect(panel).toBeVisible()
    await expect(panel).toContainText('$0.03')
    await expect(panel).toContainText('3.4 s')

    await panel.getByText('2 provider attempt(s)').click()
    await expect(panel).toContainText('rate limited (HTTP 429)')
    await expect(panel).toContainText('openai/gpt-5')
    await expect(panel.getByText('Fallback', { exact: true }).last()).toBeVisible()
  })
})
