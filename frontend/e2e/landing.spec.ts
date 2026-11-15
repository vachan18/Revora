import { test, expect } from '@playwright/test'

test.describe('Flow 6: Homepage Experience & Interactive Review Preview', () => {
  test('User can interact with live PR review demo, intelligence pillars, and CTAs', async ({ page }) => {
    await page.goto('/')

    // 1. Verify Hero headline & positioning badge
    await expect(page.locator('h1')).toContainText('Code reviews that think.')
    await expect(page.locator('h1')).toContainText('Intelligence that protects.')
    await expect(page.locator('text=Next-Gen AI Code Review Platform')).toBeVisible()

    // 2. Verify trust line below CTAs
    await expect(page.locator('text=Zero training on private code')).toBeVisible()
    await expect(page.locator('text=Non-blocking CI/CD webhooks')).toBeVisible()

    // 3. Interactive PR Review Preview Tab Switching
    const jwtTab = page.locator('button:has-text("jwt_handler.py")')
    const billingTab = page.locator('button:has-text("billing.py")')
    const cacheTab = page.locator('button:has-text("cache_service.py")')

    await expect(jwtTab).toBeVisible()
    await expect(billingTab).toBeVisible()
    await expect(cacheTab).toBeVisible()

    // Switch to billing tab and verify CWE-89
    await billingTab.click()
    await expect(page.getByText('CWE-89', { exact: true })).toBeVisible()
    await expect(page.locator('text=SQL Injection')).toBeVisible()

    // Switch to cache tab and verify CWE-662
    await cacheTab.click()
    await expect(page.getByText('CWE-662', { exact: true })).toBeVisible()

    // Switch back to JWT tab
    await jwtTab.click()
    await expect(page.getByText('CWE-347', { exact: true })).toBeVisible()

    // 4. Test "Apply Fix Proposal" button interaction
    const applyButton = page.locator('button:has-text("Apply Fix Proposal")')
    await expect(applyButton).toBeVisible()
    await applyButton.click()
    await expect(page.locator('button:has-text("Patch Verified & Staged")')).toBeVisible()

    // 5. Product Intelligence Pillar selection
    const callerTracingButton = page.locator('button:has-text("Evidence & Blast Radius Tracing")')
    await expect(callerTracingButton).toBeVisible()
    await callerTracingButton.click()
    await expect(page.locator('text=Repository Call Graph Traversal')).toBeVisible()

    // 6. Navigation and Footer presence
    await expect(page.locator('footer')).toContainText('REVORA')
    await expect(page.locator('text=All Review Systems Operational')).toBeVisible()
  })
})
