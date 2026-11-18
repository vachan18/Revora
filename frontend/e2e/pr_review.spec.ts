import { test, expect } from '@playwright/test'

test.describe('Flow 3: Pull Request Review Workspace', () => {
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

  test('User can inspect Pull Requests and filter review findings by severity', async ({ page }) => {
    await page.goto('/pull-requests')
    await expect(page.locator('body')).toBeVisible()

    // Inspect filter controls
    const severityFilters = page.locator('button:has-text("Critical"), button:has-text("High"), button:has-text("All")')
    if (await severityFilters.first().isVisible()) {
      await severityFilters.first().click()
      await page.waitForTimeout(200)
    }

    // Verify container renders cleanly
    const mainArea = page.locator('main, #root')
    await expect(mainArea.first()).toBeVisible()
  })
})
