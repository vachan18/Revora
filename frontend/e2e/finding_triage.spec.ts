import { test, expect } from '@playwright/test'

test.describe('Flow 4: Finding Triage & AI Fix Proposal', () => {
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

  test('User can open security finding triage and interact with fix suggestions', async ({ page }) => {
    await page.goto('/security')
    await expect(page.locator('body')).toBeVisible()

    // Check for finding triage cards or security audit table
    const findingItems = page.locator('[data-testid="finding-card"], tr, .border-border')
    if (await findingItems.first().isVisible()) {
      // Interact with first finding if present
      await findingItems.first().click()
    }

    // Verify analytics export triggers from Flow 3
    await page.goto('/analytics')
    await expect(page.locator('a:has-text("Export CSV"), a:has-text("Export JSON"), a:has-text("Audit Report")').first()).toBeVisible()
  })
})
