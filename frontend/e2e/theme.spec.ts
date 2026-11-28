import { test, expect } from './fixtures'

test.describe('Flow 5: Dual Theme Switching & Persistence', () => {
  test('User can switch theme via UI toggle and settings, persisting across reload', async ({ page }) => {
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
          email: 'developer@revora.ai',
          full_name: 'Dana Developer',
          role: 'member',
        }),
      })
    })
    await page.route('**/api/v1/settings**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({}),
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

    // '/' redirects straight into the app
    await page.goto('/')
    await expect(page).toHaveURL(/\/dashboard$/)

    // Verify initial HTML attributes
    const html = page.locator('html')
    await expect(html).toBeVisible()

    // Find and click the theme toggle button in header
    const themeToggle = page.locator('header button[aria-label^="Theme switcher"]')
    await expect(themeToggle).toBeVisible()
    await themeToggle.click()

    // Select Dark from the menu
    const darkOption = page.locator('[role="menuitem"]:has-text("Dark")').first()
    await expect(darkOption).toBeVisible()
    await darkOption.click()

    // Verify dark class and data-theme attribute
    await expect(html).toHaveClass(/dark/)
    await expect(html).toHaveAttribute('data-theme', 'dark')

    // Reload page to verify persistence without flash
    await page.reload()
    await expect(html).toHaveClass(/dark/)
    await expect(html).toHaveAttribute('data-theme', 'dark')

    // Navigate to Settings
    await page.goto('/settings')
    await expect(page.locator('h1, h2, [data-testid="page-header"]').first()).toBeVisible()

    // Click Light Mode button in Settings
    const lightModeCard = page.locator('button:has-text("Light Mode")')
    await expect(lightModeCard).toBeVisible()
    await lightModeCard.click()

    // Verify light mode is applied
    await expect(html).not.toHaveClass(/dark/)
    await expect(html).toHaveAttribute('data-theme', 'light')

    // Click Dark Mode button in Settings
    const darkModeCard = page.locator('button:has-text("Dark Mode")')
    await expect(darkModeCard).toBeVisible()
    await darkModeCard.click()

    // Verify dark mode is applied again
    await expect(html).toHaveClass(/dark/)
    await expect(html).toHaveAttribute('data-theme', 'dark')

    // The REVORA brand header links out to the separate marketing site
    const brandLink = page.locator('aside a[title="Back to Main Page"]')
    await expect(brandLink).toBeVisible()
    await expect(brandLink).toHaveAttribute('href', process.env.VITE_MARKETING_URL || 'http://localhost:4321')
  })
})
