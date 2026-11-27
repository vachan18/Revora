import { test, expect, readWebStorage, trackRefreshCalls } from './fixtures'

test.describe('Flow 1: Authentication & Session Persistence', () => {
  test('Sign-up starts blank, sends the organization, and surfaces a taken organization name', async ({ page }) => {
    // Generated per run so no credential-shaped literal is committed (secret scanners flag those).
    const password = crypto.randomUUID()
    let registerBody: Record<string, unknown> | null = null
    await page.route('**/api/v1/auth/register', async (route) => {
      registerBody = route.request().postDataJSON() as Record<string, unknown>
      await route.fulfill({
        status: 409,
        contentType: 'application/json',
        body: JSON.stringify({
          error: {
            code: 'CONFLICT',
            message: "Organization 'Acme Corp' already exists. Ask one of its admins to invite you, or choose a different organization name.",
          },
        }),
      })
    })

    await page.goto('/login')
    // No credentials are pre-filled on a production login form.
    await expect(page.locator('#auth-email')).toHaveValue('')
    await expect(page.locator('#auth-password')).toHaveValue('')

    await page.getByRole('button', { name: 'Sign up' }).click()
    await expect(page.locator('#auth-fullname')).toHaveValue('')
    await expect(page.getByLabel(/Organization/)).toBeVisible()

    await page.fill('#auth-fullname', 'Dana Builder')
    await page.getByLabel(/Organization/).fill('  Acme Corp  ')
    await page.fill('#auth-email', 'dana@acme.dev')
    await page.fill('#auth-password', password)
    await page.click('button[type="submit"]')

    await expect(page.getByText(/already exists\. Ask one of its admins to invite you/)).toBeVisible()
    expect(registerBody).toEqual({
      email: 'dana@acme.dev',
      password,
      full_name: 'Dana Builder',
      organization_name: 'Acme Corp',
    })
    await expect(page).toHaveURL(/\/login/)
  })

  test('Protected routes reject anonymous and expired sessions', async ({ page }) => {
    // The app root no longer hosts a landing page; it funnels into the protected app.
    await page.goto('/')
    await expect(page).toHaveURL(/\/login/)
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/login/)

    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Invalid or expired token', status_code: 401 }),
      })
    })
    // Expired refresh cookie: session restore is rejected.
    await page.route('**/api/v1/auth/refresh', async (route) => {
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Refresh token expired', status_code: 401 }),
      })
    })
    // A token persisted by an older build is purged and never trusted (Issue #218).
    await page.evaluate(() => {
      localStorage.setItem('revora_token', 'legacy-expired-token')
    })
    await page.goto('/repositories')
    await expect(page).toHaveURL(/\/login/)
    await expect.poll(() =>
      page.evaluate(() => localStorage.getItem('revora_token')),
    ).toBeNull()
  })

  test('User can authenticate, persist session, and log out', async ({ page }) => {
    await page.route('**/api/v1/auth/login', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          access_token: 'backend-issued-access-token',
          refresh_token: 'backend-issued-refresh-token',
          token_type: 'bearer',
          expires_in_seconds: 86400,
          user_id: 'user-1',
          email: 'developer@revora.ai',
          role: 'member',
        }),
      })
    })
    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user_id: 'user-1',
          email: 'developer@revora.ai',
          role: 'member',
        }),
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
    await page.route('**/api/v1/analytics/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({}),
      })
    })
    await page.route('**/api/v1/pull-requests**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })
    await page.route('**/api/v1/repositories**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })
    await page.route('**/api/v1/reviews**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })
    await page.route('**/api/v1/auth/logout', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ message: 'Successfully logged out and session revoked.' }),
      })
    })
    // Navigate to Login page
    await page.goto('/login')
    await expect(page).toHaveTitle(/REVORA/)

    // Fill in authentication credentials
    await page.fill('input[type="email"]', 'developer@revora.ai')
    await page.fill('input[type="password"]', 'SecurePassword123!')

    // Submit form
    await page.click('button[type="submit"]')

    // Verify successful redirection to dashboard
    await expect(page).toHaveURL(/\/dashboard/)

    // The access token is held in memory only, never in Web Storage (Issue #218)
    expect(await readWebStorage(page)).not.toContain('backend-issued-access-token')

    // Session survives a reload through the HttpOnly cookie set at login, with no token rotation
    const refreshCalls = trackRefreshCalls(page)
    await page.reload()
    await expect(page).toHaveURL(/\/dashboard/)
    expect(refreshCalls()).toBe(0)
    expect(await readWebStorage(page)).not.toContain('access-token')

    // Perform Logout
    await page.goto('/settings')
    const logoutBtn = page.locator('button:has-text("Sign Out"), button:has-text("Logout"), [aria-label="Logout"]').first()
    await expect(logoutBtn).toBeVisible()
    await logoutBtn.click()
    await expect(page).toHaveURL(/\/login/)
    expect(await readWebStorage(page)).not.toContain('access-token')
  })

  test('A ?token= URL parameter is never accepted as a session (Issue #218)', async ({ page }) => {
    await page.goto('/login?token=attacker-supplied-jwt')
    await expect(page).toHaveURL(/\/login$/)
    expect(await readWebStorage(page)).not.toContain('attacker-supplied-jwt')

    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/login/)
  })

  test('Auth Universe split-screen displays brand cosmos and interactive remediation preview', async ({ page }) => {
    // Set large viewport to test desktop split-screen
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto('/auth')

    // Verify brand heading in left panel
    await expect(page.getByText('Ship better code.')).toBeVisible()
    await expect(page.getByText('Build with confidence.')).toBeVisible()

    // Verify floating PR badges
    await expect(page.getByText('PR #128')).toBeVisible()
    await expect(page.getByText('feature/auth-security')).toBeVisible()
    await expect(page.getByText('PR #132')).toBeVisible()
    await expect(page.getByText('fix/validation')).toBeVisible()
    await expect(page.getByText('PR #135')).toBeVisible()

    // Verify Security Finding Card
    await expect(page.getByText('Security Issue Detected')).toBeVisible()
    await expect(page.getByText('SQL injection risk in user query')).toBeVisible()
    await expect(page.getByText('Resolved ✓')).toBeVisible()

    // Test interactive "Apply Fix" toggle
    const applyFixBtn = page.getByRole('button', { name: 'Apply Fix' })
    await expect(applyFixBtn).toBeVisible()
    await applyFixBtn.click()

    // After applying fix, button updates to "Revert Diff" and resolved state is active
    await expect(page.getByRole('button', { name: 'Revert Diff' })).toBeVisible()
    await expect(page.locator('code').filter({ hasText: 'db.query' }).first()).toBeVisible()

    // Revert fix
    await page.getByRole('button', { name: 'Revert Diff' }).click()
    await expect(page.getByRole('button', { name: 'Apply Fix' })).toBeVisible()
  })

  test('Authentication panel supports password visibility toggle, modal recovery, and sign-up mode switch', async ({ page }) => {
    await page.goto('/auth')

    // Verify Welcome back header and primary GitHub CTA
    await expect(page.getByText('Welcome back')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Sign in with GitHub' })).toBeVisible()

    // Test password visibility toggle
    const passwordInput = page.locator('#auth-password')
    await expect(passwordInput).toHaveAttribute('type', 'password')

    const toggleBtn = page.getByRole('button', { name: 'Toggle password visibility' })
    await toggleBtn.click()
    await expect(passwordInput).toHaveAttribute('type', 'text')

    await toggleBtn.click()
    await expect(passwordInput).toHaveAttribute('type', 'password')

    // Test Forgot Password modal
    await page.getByRole('button', { name: 'Forgot password?' }).click()
    await expect(page.getByText('Password Recovery')).toBeVisible()
    await page.getByRole('button', { name: 'Got it' }).click()
    await expect(page.getByText('Password Recovery')).not.toBeVisible()

    // Test GitHub App Connection modal & Escape key handling (intercept fallback when unconfigured)
    await page.route('**/api/v1/auth/github/url', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          configured: false,
          url: null,
          message: 'GITHUB_CLIENT_ID is not configured in backend environment.',
        }),
      })
    })

    await page.getByRole('button', { name: 'Sign in with GitHub' }).click()
    await expect(page.getByText('GitHub App Connection Mode')).toBeVisible()
    await expect(page.getByText('GitHub OAuth Client ID Not Yet Configured in .env')).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.getByText('GitHub App Connection Mode')).not.toBeVisible()

    await page.unroute('**/api/v1/auth/github/url')

    // Test Sign Up mode toggle
    await page.getByRole('button', { name: 'Sign up' }).click()
    await expect(page.getByText('Create an account')).toBeVisible()
    await expect(page.locator('#auth-fullname')).toBeVisible()

    // Switch back to Sign in
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await expect(page.getByText('Welcome back')).toBeVisible()
  })

  test('Preserves intended deep-link route after anonymous login', async ({ page }) => {
    // The session is the HttpOnly cookie set by /auth/login: until then /auth/me is 401.
    let signedIn = false
    await page.route('**/api/v1/auth/login', async (route) => {
      signedIn = true
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          access_token: 'redirect-test-token',
          token_type: 'bearer',
          expires_in_seconds: 3600,
          user_id: 'user-1',
          email: 'developer@revora.ai',
          role: 'member',
        }),
      })
    })
    await page.route('**/api/v1/auth/me', async (route) => {
      if (!signedIn) {
        await route.fulfill({
          status: 401,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Not authenticated', status_code: 401 }),
        })
        return
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user_id: 'user-1',
          email: 'developer@revora.ai',
          role: 'member',
        }),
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
          role: 'member',
        }),
      })
    })
    await page.route('**/api/v1/repositories**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })

    // 1. Anonymous user attempts to visit /repositories
    await page.goto('/repositories')
    await expect(page).toHaveURL(/\/login\?from=%2Frepositories/)

    // 2. Authenticate
    await page.fill('input[type="email"]', 'developer@revora.ai')
    await page.fill('input[type="password"]', 'SecurePassword123!')
    await page.click('button[type="submit"]')

    // 3. User should be redirected to the intended route (/repositories), not /dashboard
    await expect(page).toHaveURL(/\/repositories/)
  })

  test('Role-restricted pages fail closed with 403 ForbiddenState without clearing session', async ({ page }) => {
    // Active viewer session carried by HttpOnly cookies (stubbed /auth/me below)
    const refreshCalls = trackRefreshCalls(page)

    await page.route('**/api/v1/auth/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user_id: 'viewer-1',
          email: 'viewer@revora.ai',
          role: 'viewer',
        }),
      })
    })
    await page.route('**/api/v1/users/me', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'viewer-1',
          github_id: 2,
          username: 'viewer',
          email: 'viewer@revora.ai',
          avatar_url: 'https://github.com/viewer.png',
          display_name: 'Revora Viewer',
          role: 'viewer',
        }),
      })
    })
    await page.route('**/api/v1/analytics/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({}),
      })
    })
    await page.route('**/api/v1/pull-requests**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })
    await page.route('**/api/v1/repositories**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })
    await page.route('**/api/v1/reviews**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], total: 0 }),
      })
    })

    // Navigate to admin-only route (/settings/ai)
    await page.goto('/settings/ai')

    // Verify 403 ForbiddenState renders
    const forbidden = page.locator('[data-testid="forbidden-state"]')
    await expect(forbidden).toBeVisible()
    await expect(page.getByText('HTTP 403 Forbidden')).toBeVisible()
    await expect(page.getByText('Access Restricted (403)')).toBeVisible()

    // Click "Dashboard" in ForbiddenState to navigate back safely
    await forbidden.getByRole('button', { name: 'Dashboard' }).click()
    await expect(page).toHaveURL(/\/dashboard/)
    await expect(page.locator('[data-testid="forbidden-state"]')).not.toBeVisible()

    // The 403 did NOT end the session: no refresh or re-login was triggered
    expect(refreshCalls()).toBe(0)
    expect(await readWebStorage(page)).toBe('{}{}')
  })
})
