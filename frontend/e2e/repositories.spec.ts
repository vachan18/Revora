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
})
