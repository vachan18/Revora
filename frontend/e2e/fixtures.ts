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

export { expect }
export type { Page } from '@playwright/test'
