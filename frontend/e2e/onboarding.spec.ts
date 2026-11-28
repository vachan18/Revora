import { test, expect, readWebStorage, type Page } from './fixtures'

/**
 * Role-based onboarding (Issue #145): admin setup wizard, member welcome tour, dashboard checklist.
 * The backend is stubbed statefully so completing onboarding changes what /users/me returns.
 */

type Role = 'admin' | 'member'

interface Backend {
  completed: boolean
  step: number
  requests: { path: string; body: unknown }[]
}

const DEMO = {
  filename: 'app/users.py',
  diff_text:
    "@@ -1,1 +1,4 @@\n import sqlite3\n+\n+def find_user(conn, username):\n+    query = \"SELECT id FROM users WHERE username = '%s'\" % username\n",
  result: {
    commit_sha: 'sample',
    findings: [
      {
        category: 'security',
        severity: 'critical',
        file_path: 'app/users.py',
        line_start: 4,
        line_end: 4,
        title: 'Hardcoded SQL Expression with String Formatting (SQL Injection)',
        description: 'User input is formatted straight into a SQL query.',
        suggested_remediation: 'Use a parameterized query.',
        rule_id: 'B608',
      },
    ],
    summary: { total_findings: 1, provider_used: 'deterministic-static-engine', duration_ms: 9 },
  },
  suggested_fix: 'conn.execute("SELECT id FROM users WHERE username = ?", (username,))',
  is_sample: true,
}

async function json(route: import('@playwright/test').Route, body: unknown, status = 200) {
  await route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
}

async function stubBackend(page: Page, role: Role): Promise<Backend> {
  const backend: Backend = { completed: false, step: 0, requests: [] }
  const flow = role === 'admin' ? 'admin' : 'member'
  const checklist = () =>
    role === 'admin'
      ? [
          { id: 'workspace', label: 'Create your workspace', done: true, href: '/onboarding' },
          { id: 'ai_provider', label: 'Connect an AI provider', done: false, href: '/settings/ai' },
          { id: 'github_app', label: 'Install the GitHub App', done: false, href: '/onboarding?step=3' },
          { id: 'repositories', label: 'Monitor a repository', done: false, href: '/repositories' },
        ]
      : [
          { id: 'github_link', label: 'Link your GitHub account', done: false, href: '/welcome?step=2' },
          { id: 'tour', label: 'Take the 60-second review tour', done: backend.completed, href: '/welcome?step=3' },
        ]
  const status = () => ({
    flow,
    completed: backend.completed,
    current_step: backend.step,
    total_steps: role === 'admin' ? 4 : 3,
    needs_workspace: false,
    checklist: checklist(),
    checklist_complete: false,
  })

  await page.route('**/api/v1/auth/me', (route) =>
    json(route, { user_id: `user-${role}`, email: `${role}@acme.dev`, role, organization_id: 'org-1' }),
  )
  await page.route('**/api/v1/users/me', (route) =>
    json(route, {
      id: `user-${role}`,
      email: `${role}@acme.dev`,
      full_name: role === 'admin' ? 'Ada Admin' : 'Dee Developer',
      role,
      is_active: true,
      organization_id: 'org-1',
      created_at: '2026-11-29T00:00:00Z',
      updated_at: '2026-11-29T00:00:00Z',
      onboarding_completed: backend.completed,
      onboarding_step: backend.step,
      github_login: null,
      github_login_verified: false,
    }),
  )
  await page.route('**/api/v1/users/me/onboarding**', async (route) => {
    const url = new URL(route.request().url())
    const body = route.request().postDataJSON?.() ?? null
    backend.requests.push({ path: url.pathname, body })
    if (url.pathname.endsWith('/onboarding/step')) backend.step = (body as { step: number }).step
    if (url.pathname.endsWith('/onboarding/complete')) backend.completed = true
    if (url.pathname.endsWith('/onboarding/workspace')) {
      return json(route, {
        organization_id: 'org-1',
        organization_name: (body as { organization_name: string }).organization_name,
        review_preset: (body as { review_preset: string }).review_preset,
        tech_stack: (body as { tech_stack: string[] }).tech_stack,
        organization_created: false,
        session: null,
      })
    }
    if (url.pathname.endsWith('/onboarding/demo-review')) return json(route, DEMO)
    return json(route, status())
  })
  await page.route('**/api/v1/users/me/github-link', async (route) => {
    const body = route.request().postDataJSON() as { github_login: string }
    backend.requests.push({ path: '/github-link', body })
    return json(route, {})
  })
  await page.route('**/api/v1/organizations/me', (route) => json(route, { id: 'org-1', name: 'Acme', slug: 'acme' }))
  await page.route('**/api/v1/organizations/me/members', (route) =>
    json(route, [
      { id: 'user-member', email: 'member@acme.dev', full_name: 'Dee Developer', role: 'member', is_active: true },
      { id: 'user-admin', email: 'admin@acme.dev', full_name: 'Ada Admin', role: 'admin', is_active: true },
    ]),
  )
  await page.route('**/api/v1/repositories**', (route) =>
    json(route, { items: [{ id: 'r1', full_name: 'acme/api' }], total: 1, page: 1, page_size: 10, total_pages: 1 }),
  )
  await page.route('**/api/v1/integrations/github/status', (route) =>
    json(route, { configured: false, webhook_configured: false, message: 'not configured', install_url: null }),
  )
  await page.route('**/api/v1/settings/ai-providers', (route) =>
    json(route, { detail: 'Invalid API key' }, 422),
  )
  await page.route('**/api/v1/analytics/**', (route) => json(route, {}))
  return backend
}

test.describe('Onboarding: admin setup wizard', () => {
  test('a new admin is routed to the wizard, completes it, and lands on the dashboard', async ({ page }) => {
    const backend = await stubBackend(page, 'admin')
    await page.goto('/dashboard')

    await expect(page).toHaveURL(/\/onboarding$/)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Set up your workspace')
    await expect(page.getByLabel('Workspace name')).toHaveValue('Acme')

    await page.getByLabel('Workspace name').fill('Acme Engineering')
    await page.getByLabel('Python').check()
    await page.getByLabel('Strict security').check()
    await page.getByRole('button', { name: 'Save and continue' }).click()

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Connect an AI review engine')
    await expect(page.getByRole('heading', { level: 1 })).toBeFocused()

    // A rejected key is never kept: not in the field, not in Web Storage.
    const secret = `sk-e2e-${Date.now()}`
    await page.getByLabel('API Secret Key').fill(secret)
    await page.getByRole('button', { name: 'Save provider' }).click()
    await expect(page.getByRole('alert')).toContainText('Invalid API key')
    await expect(page.getByLabel('API Secret Key')).toHaveValue('')
    expect(await readWebStorage(page)).not.toContain(secret)

    await page.getByRole('button', { name: 'Do this later' }).click()
    await expect(page.getByText('not configured on this REVORA server')).toBeVisible()
    await page.getByRole('button', { name: 'Continue' }).click()

    await expect(page.getByText('Sample PR')).toBeVisible()
    await expect(page.getByTestId('demo-finding')).toContainText(
      'Hardcoded SQL Expression with String Formatting (SQL Injection)',
    )
    await page.getByRole('button', { name: 'Apply suggested fix' }).click()
    await expect(page.getByTestId('demo-fix')).toContainText('(username,)')

    await page.getByRole('button', { name: 'Finish setup' }).click()
    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page.getByTestId('onboarding-checklist-count')).toHaveText('1/4 completed')

    const workspace = backend.requests.find((r) => r.path.endsWith('/workspace'))
    expect(workspace?.body).toEqual({
      organization_name: 'Acme Engineering',
      tech_stack: ['python'],
      review_preset: 'strict_security',
    })
    expect(backend.requests.find((r) => r.path.endsWith('/complete'))?.body).toEqual({ skipped: false })
  })

  test('skipping goes to the dashboard and leaves the checklist there', async ({ page }) => {
    const backend = await stubBackend(page, 'admin')
    backend.step = 1
    await page.goto('/onboarding')

    await page.getByRole('button', { name: 'Skip to dashboard' }).click()
    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page.getByTestId('onboarding-checklist')).toBeVisible()
    expect(backend.requests.find((r) => r.path.endsWith('/complete'))?.body).toEqual({ skipped: true })

    // A returning user is no longer redirected.
    await page.goto('/pull-requests')
    await expect(page).toHaveURL(/\/pull-requests$/)
  })

  test('the workspace step works with the keyboard alone', async ({ page }) => {
    const backend = await stubBackend(page, 'admin')
    await page.goto('/onboarding')
    await expect(page.getByLabel('Workspace name')).toHaveValue('Acme')

    await page.getByLabel('Workspace name').focus()
    await page.keyboard.press('ControlOrMeta+a')
    await page.keyboard.type('Keyboard Co')
    await page.keyboard.press('Tab')
    await expect(page.getByLabel('Python')).toBeFocused()
    await page.keyboard.press('Space')
    await expect(page.getByLabel('Python')).toBeChecked()
    await page.getByLabel('Workspace name').focus()
    await page.keyboard.press('Enter')

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Connect an AI review engine')
    expect(backend.requests.find((r) => r.path.endsWith('/workspace'))?.body).toMatchObject({
      organization_name: 'Keyboard Co',
      tech_stack: ['python'],
    })
  })

  test('the wizard fits a phone screen without horizontal scrolling', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 })
    await stubBackend(page, 'admin')
    await page.goto('/onboarding')
    await expect(page.getByText('Step 1 of 4: Workspace')).toBeVisible()

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    expect(overflow).toBeLessThanOrEqual(0)
    // The form scrolls vertically on a phone; the primary action must still be reachable and fully on screen.
    const save = page.getByRole('button', { name: 'Save and continue' })
    await save.scrollIntoViewIfNeeded()
    await expect(save).toBeInViewport({ ratio: 1 })
  })
})

test.describe('Onboarding: member welcome tour', () => {
  test('a new member is welcomed, links GitHub, takes the tour and lands on the dashboard', async ({ page }) => {
    const backend = await stubBackend(page, 'member')
    await page.goto('/dashboard')

    await expect(page).toHaveURL(/\/welcome$/)
    await expect(page.getByText('Acme · 2 members')).toBeVisible()
    await expect(page.getByText('acme/api')).toBeVisible()
    await page.getByRole('button', { name: 'Continue' }).click()

    await page.getByLabel('GitHub username').fill('-bad-')
    await page.getByRole('button', { name: 'Link account' }).click()
    await expect(page.getByText('Use letters, numbers and single hyphens')).toBeVisible()
    await page.getByLabel('GitHub username').fill('octocat')
    await page.getByRole('button', { name: 'Link account' }).click()
    await expect(page.getByText('GitHub username saved.')).toBeVisible()

    await page.getByRole('button', { name: 'Continue' }).click()
    await expect(page.getByText('Reviews start on their own')).toBeVisible()
    await page.getByRole('button', { name: 'Finish tour' }).click()

    await expect(page).toHaveURL(/\/dashboard$/)
    expect(backend.requests.find((r) => r.path === '/github-link')?.body).toEqual({ github_login: 'octocat' })
  })

  test('a member cannot open the admin wizard', async ({ page }) => {
    await stubBackend(page, 'member')
    await page.goto('/onboarding')
    await expect(page.getByText('Set up your workspace')).toHaveCount(0)
  })
})
