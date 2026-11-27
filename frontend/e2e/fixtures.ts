import { test as base, expect } from '@playwright/test'

/**
 * Hermetic API boundary for every E2E spec.
 *
 * Specs stub only the endpoints they care about. Without this, any un-stubbed call went to whatever
 * listened on the API port: nothing in CI (connection refused, specs pass) but a real local backend
 * during development, whose 401s cleared the session and failed unrelated specs. This registers a
 * catch-all that refuses the connection, matching CI, before any spec route. Playwright gives the
 * most recently registered route precedence, so each spec's own stubs still win.
 */
export const test = base.extend({
  // The fixture callback is conventionally named `use`; it is renamed so the React hooks lint rule
  // does not mistake it for a hook.
  page: async ({ page }, provide) => {
    await page.route('**/api/v1/**', (route) => route.abort('connectionrefused'))
    await provide(page)
  },
})

/**
 * Count `POST /auth/refresh` calls (Issue #218). Sessions are carried by HttpOnly cookies, so a
 * stubbed `/auth/me` stands in for a signed-in browser and page loads should not need a refresh.
 */
export function trackRefreshCalls(page: import('@playwright/test').Page): () => number {
  let calls = 0
  page.on('request', (request) => {
    if (request.url().includes('/api/v1/auth/refresh')) calls += 1
  })
  return () => calls
}

/** Read every Web Storage value so specs can assert no auth token was persisted. */
export async function readWebStorage(page: import('@playwright/test').Page): Promise<string> {
  return page.evaluate(() => JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage }))
}

export { expect }
export type { Page } from '@playwright/test'
