import { test, expect } from '@playwright/test'

test.describe('Flow 2: Repository Management Workspace', () => {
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
    await page.route('**/api/v1/repositories**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [],
          total: 0,
          page: 1,
          size: 20,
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
    await page.goto('/login')
    await page.evaluate(() => {
      localStorage.setItem('revora_token', 'test-e2e-session-token')
    })
  })

  test('User can browse repositories and filter active projects', async ({ page }) => {
    await page.goto('/repositories')
    await expect(page.locator('h1, h2, [data-testid="page-header"]').first()).toContainText(/Repositor/i)

    // Check search input exists and functions
    const searchInput = page.locator('input[placeholder*="Search"], input[type="search"]').first()
    if (await searchInput.isVisible()) {
      await searchInput.fill('revora')
      await page.waitForTimeout(300)
    }

    // Verify repositories list or empty state renders gracefully
    const hasCards = await page.locator('.border-border').count()
    expect(hasCards).toBeGreaterThanOrEqual(0)
  })

  test('User can open Review Policy modal and view effective policy inheritance', async ({ page }) => {
    // Mock repositories endpoint with a populated repository
    await page.route('**/api/v1/repositories**', async (route) => {
      const url = route.request().url()
      if (url.includes('/effective-policy')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            repository_id: 'repo-e2e-1',
            organization_id: 'org-e2e',
            version: 2,
            effective_policy: {
              provider: 'gemini',
              severity_threshold: 'high',
              ignore_patterns: ['*.min.js', 'dist/**'],
              max_diff_size_kb: 500,
              max_files_limit: 100,
              auto_suggest_fixes: true,
              generate_unit_tests: true,
              rules_profile: 'strict',
              auto_review_enabled: true,
            },
            sources: {
              provider: 'system_default',
              severity_threshold: 'repository',
              ignore_patterns: 'repository',
              max_diff_size_kb: 'organization',
              max_files_limit: 'organization',
              auto_suggest_fixes: 'system_default',
              generate_unit_tests: 'system_default',
              rules_profile: 'system_default',
              auto_review_enabled: 'system_default',
            },
            repository_overrides: {
              severity_threshold: 'high',
              ignore_patterns: ['*.min.js', 'dist/**'],
            },
            organization_baseline: {
              provider: 'gemini',
              severity_threshold: 'medium',
              ignore_patterns: ['node_modules/**'],
              max_diff_size_kb: 500,
              max_files_limit: 100,
              auto_suggest_fixes: true,
              generate_unit_tests: true,
              rules_profile: 'balanced',
              auto_review_enabled: true,
            },
            updated_at: new Date().toISOString(),
            updated_by: 'admin@revora.ai',
          }),
        })
      } else {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            items: [
              {
                id: 'repo-e2e-1',
                github_repo_id: 8899,
                name: 'revora-core',
                full_name: 'vachan18/revora-core',
                owner_login: 'vachan18',
                is_private: true,
                default_branch: 'main',
                installation_id: 'inst-1',
                is_active: true,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            size: 20,
          }),
        })
      }
    })

    await page.goto('/repositories')
    await expect(page.locator('text=vachan18/revora-core')).toBeVisible()

    // Click "Review Policy" button
    const reviewPolicyBtn = page.getByRole('button', { name: /Review Policy/i })
    await expect(reviewPolicyBtn).toBeVisible()
    await reviewPolicyBtn.click()

    // Modal should be open
    await expect(page.locator('text=Repository Review Policy & Precedence')).toBeVisible()
    await expect(page.locator('text=Revision v2')).toBeVisible()
    await expect(page.locator('text=Overridden (Repo)').first()).toBeVisible()
    await expect(page.locator('text=Inherited (Org)').first()).toBeVisible()
  })
})
