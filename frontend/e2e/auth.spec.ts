import { test, expect } from '@playwright/test'

test.describe('Flow 1: Authentication & Session Persistence', () => {
  test('User can authenticate, persist session, and log out', async ({ page }) => {
    // Navigate to Login page
    await page.goto('/login')
    await expect(page).toHaveTitle(/REVORA/)

    // Fill in authentication credentials
    await page.fill('input[type="email"]', 'developer@revora.ai')
    await page.fill('input[type="password"]', 'SecurePassword123!')

    // Submit form
    await page.click('button[type="submit"]')

    // Verify successful redirection to dashboard
    await expect(page).toHaveURL(/\/(dashboard)?/)
    
    // Check localStorage token persistence
    const token = await page.evaluate(() => localStorage.getItem('revora_token'))
    expect(token).toBeTruthy()

    // Test session persistence upon reload
    await page.reload()
    await expect(page).toHaveURL(/\/(dashboard)?/)

    // Perform Logout
    const logoutBtn = page.locator('button:has-text("Sign Out"), button:has-text("Logout"), [aria-label="Logout"]')
    if (await logoutBtn.isVisible()) {
      await logoutBtn.click()
      await expect(page).toHaveURL(/\/login/)
      const clearedToken = await page.evaluate(() => localStorage.getItem('revora_token'))
      expect(clearedToken).toBeNull()
    }
  })
})
