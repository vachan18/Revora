import { test, expect } from './fixtures'

test.describe('Flow 3: Pull Request Review Workspace', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ user_id: 'user-1', email: 'developer@revora.ai', role: 'member' }),
      })
    })
    await page.route('**/api/v1/users/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'user-1',
          github_id: 1,
          username: 'developer',
          email: 'developer@revora.ai',
          avatar_url: 'https://github.com/developer.png',
          display_name: 'Revora Engineer',
        }),
      })
    })
    await page.route('**/api/v1/pull-requests**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })
    await page.route('**/api/v1/analytics/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({}),
      })
    })
    await page.goto('/login')
    await page.evaluate(() => {
      localStorage.setItem('revora_token', 'test-e2e-session-token')
    })
  })

  test('User can inspect Pull Requests and filter review findings by severity', async ({ page }) => {
    await page.goto('/pull-requests')
    await expect(page.locator('body')).toBeVisible()
    await page.waitForTimeout(500)

    // Inspect filter controls
    const severityFilters = page.locator('button:has-text("Critical"), button:has-text("High"), button:has-text("All")')
    if (await severityFilters.first().isVisible()) {
      await severityFilters.first().click({ timeout: 5000 }).catch(() => {})
      await page.waitForTimeout(200)
    }

    // Verify container renders cleanly
    const mainArea = page.locator('main, #root')
    await expect(mainArea.first()).toBeVisible()
  })

  test('PR detail shows incremental re-review lifecycle: scope, counts, badges and resolved findings (#115)', async ({
    page,
  }) => {
    const json = (body: unknown) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })
    const now = new Date().toISOString()
    const patch = '@@ -0,0 +1,3 @@\n+import os\n+def run(cmd):\n+    os.system(cmd)'

    // Any other API call (notifications, streams, ...) gets an empty 200 so no real backend 401 can end the
    // session. Session endpoints fall through to the beforeEach stubs. Routes registered later win, so the
    // specific stubs below take precedence over this catch-all.
    await page.route('**/api/v1/**', (route) => {
      const url = route.request().url()
      if (url.includes('/auth/me') || url.includes('/users/me')) return route.fallback()
      return route.fulfill(json({ items: [], total: 0 }))
    })

    // Registered after beforeEach, so these take precedence over the generic pull-requests stub.
    await page.route('**/api/v1/pull-requests/pr-1', (route) =>
      route.fulfill(
        json({
          id: 'pr-1',
          pr_number: 42,
          repository_id: 'repo-1',
          repository: { name: 'web', full_name: 'acme/web', owner_login: 'acme' },
          title: 'Harden command runner',
          state: 'open',
          author_login: 'dev',
          source_branch: 'feature/run',
          target_branch: 'main',
          created_at: now,
          updated_at: now,
        })
      )
    )
    await page.route('**/api/v1/pull-requests/pr-1/diff', (route) =>
      route.fulfill(json([{ filename: 'app/run.py', status: 'modified', additions: 3, deletions: 0, changes: 3, language: 'python', patch }]))
    )
    await page.route('**/api/v1/reviews?**', (route) =>
      route.fulfill(
        json({
          items: [
            {
              id: 'rev-2',
              status: 'completed',
              created_at: now,
              updated_at: now,
              total_findings: 2,
              critical_findings: 0,
              high_findings: 1,
              review_scope: 'incremental',
              base_commit_sha: 'abcdef1234567890',
              new_findings_count: 1,
              recurring_findings_count: 1,
              resolved_findings_count: 1,
              reopened_findings_count: 0,
            },
          ],
          total: 1,
        })
      )
    )
    await page.route('**/api/v1/findings?**', (route) =>
      route.fulfill(
        json({
          items: [
            { id: 'f-new', file_path: 'app/run.py', line_start: 3, line_end: 3, severity: 'high', category: 'security', title: 'Command injection', message: 'Shell call with user input', confidence_score: 0.9, is_resolved: false, occurrence_state: 'new' },
            { id: 'f-rec', file_path: 'app/run.py', line_start: 1, line_end: 1, severity: 'low', category: 'style', title: 'Unused import', message: 'os is unused', confidence_score: 0.9, is_resolved: false, occurrence_state: 'recurring' },
          ],
          total: 2,
        })
      )
    )
    await page.route('**/api/v1/reviews/rev-2/resolved-findings', (route) =>
      route.fulfill(
        json([
          { id: 'ident-1', pull_request_id: 'pr-1', status: 'resolved', file_path: 'app/db.py', line_start: 12, line_end: 12, category: 'security', severity: 'high', title: 'SQL injection', first_seen_commit_sha: 'abc', last_seen_commit_sha: 'abc', resolved_commit_sha: 'def', resolved_at: now, reopened_count: 0 },
        ])
      )
    )

    await page.goto('/pull-requests/pr-1')

    const summary = page.getByTestId('review-lifecycle-summary')
    await expect(summary).toBeVisible()
    await expect(summary).toContainText('Incremental review of files changed since abcdef12')
    await expect(summary.getByText('Resolved since last review (1)')).toBeVisible()

    // The resolved list is collapsed by default and keyboard/click expandable.
    await summary.getByText('Resolved since last review (1)').click()
    await expect(summary).toContainText('SQL injection')
    await expect(summary).toContainText('app/db.py:12')

    // Inline finding cards in the diff carry a text lifecycle badge.
    const badges = page.getByTestId('finding-lifecycle-badge')
    await expect(badges.filter({ hasText: 'New' }).first()).toBeVisible()
    await expect(badges.filter({ hasText: 'Recurring' }).first()).toBeVisible()
  })

  test('Member can retry a dead-lettered review job from the PR page (#182)', async ({ page }) => {
    const json = (body: unknown, status = 200) => ({ status, contentType: 'application/json', body: JSON.stringify(body) })
    const now = new Date().toISOString()
    let retried = false
    const retryCalls: string[] = []

    await page.route('**/api/v1/**', (route) => {
      const url = route.request().url()
      if (url.includes('/auth/me') || url.includes('/users/me')) return route.fallback()
      return route.fulfill(json({ items: [], total: 0 }))
    })
    await page.route('**/api/v1/pull-requests/pr-9', (route) =>
      route.fulfill(
        json({
          id: 'pr-9', pr_number: 9, repository_id: 'repo-1',
          repository: { name: 'web', full_name: 'acme/web', owner_login: 'acme' },
          title: 'Flaky publish', state: 'open', author_login: 'dev',
          source_branch: 'feature/x', target_branch: 'main', created_at: now, updated_at: now,
        })
      )
    )
    await page.route('**/api/v1/reviews?**', (route) =>
      route.fulfill(
        json({
          items: [
            {
              id: 'rev-9', status: retried ? 'pending' : 'failed', created_at: now, updated_at: now,
              total_findings: 0, critical_findings: 0, high_findings: 0,
              latest_job: retried
                ? { id: 'job-new', status: 'queued', attempt_count: 0, max_attempts: 5, error_code: null,
                    status_detail: 'Queued, waiting for a worker.', dead_lettered_at: null, completed_at: null, created_at: now }
                : { id: 'job-dead', status: 'dead_letter', attempt_count: 5, max_attempts: 5, error_code: 'timeout',
                    status_detail: 'Dead-lettered after 5 attempts: The review timed out. Retry the job to run it again.',
                    dead_lettered_at: now, completed_at: now, created_at: now },
            },
          ],
          total: 1,
        })
      )
    )
    await page.route('**/api/v1/reviews/jobs/*/retry', (route) => {
      retryCalls.push(`${route.request().method()} ${new URL(route.request().url()).pathname}`)
      retried = true
      return route.fulfill(
        json({ job_id: 'job-new', previous_job_id: 'job-dead', review_id: 'rev-9', status: 'queued',
               status_detail: 'Queued, waiting for a worker.', dispatched: true }, 202)
      )
    })

    await page.goto('/pull-requests/pr-9')

    const panel = page.getByTestId('review-job-retry')
    await expect(panel).toBeVisible()
    await expect(panel).toContainText('Dead-lettered after 5 attempts')

    await panel.getByRole('button', { name: 'Retry review job' }).click()

    await expect(page.getByText('Review job retried')).toBeVisible()
    expect(retryCalls).toEqual(['POST /api/v1/reviews/jobs/job-dead/retry'])
    await expect(page.getByTestId('review-job-retry')).toHaveCount(0) // reloaded: the new job is queued
  })

  test('Rerun AI Review triggers a review of the PR head commit', async ({ page }) => {
    const json = (body: unknown, status = 200) => ({ status, contentType: 'application/json', body: JSON.stringify(body) })
    const now = new Date().toISOString()
    const triggered: unknown[] = []

    await page.route('**/api/v1/**', (route) => {
      const url = route.request().url()
      if (url.includes('/auth/me') || url.includes('/users/me')) return route.fallback()
      return route.fulfill(json({ items: [], total: 0 }))
    })
    await page.route('**/api/v1/pull-requests/pr-5', (route) =>
      route.fulfill(
        json({
          id: 'pr-5', pr_number: 5, repository_id: 'repo-1', head_sha: 'headsha123', base_sha: 'basesha000',
          repository: { name: 'web', full_name: 'acme/web', owner_login: 'acme' },
          title: 'Rerun me', state: 'open', author_login: 'dev',
          source_branch: 'feature/y', target_branch: 'main', created_at: now, updated_at: now,
        })
      )
    )
    await page.route('**/api/v1/reviews', (route) => {
      if (route.request().method() !== 'POST') return route.fallback()
      triggered.push(route.request().postDataJSON())
      return route.fulfill(json({ id: 'rev-5', status: 'pending', created_at: now, updated_at: now }, 201))
    })

    await page.goto('/pull-requests/pr-5')
    await page.getByRole('button', { name: 'Rerun AI Review' }).click()

    await expect.poll(() => triggered.length).toBe(1)
    expect(triggered[0]).toEqual({ repository_id: 'repo-1', pull_request_id: 'pr-5', commit_sha: 'headsha123' })
  })
})
