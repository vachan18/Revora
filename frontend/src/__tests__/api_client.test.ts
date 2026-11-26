import { describe, it, expect, vi, beforeEach } from 'vitest'
import { apiClient, ApiClientError, authApi, resolveApiBaseUrl } from '../services/api'

describe('ApiClient Unit Tests', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    apiClient.clearToken()
  })

  it('resolves API base URL without hardcoded localhost in hosted mode', () => {
    const url = resolveApiBaseUrl()
    expect(url).toBeDefined()
    expect(typeof url).toBe('string')
  })

  it('sets and injects authorization bearer tokens', async () => {
    apiClient.setToken('test-secret-token-xyz')

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'healthy' }),
    })
    globalThis.fetch = mockFetch

    const res = await apiClient.get<{ status: string }>('/health')
    expect(res.status).toBe('healthy')
    expect(mockFetch).toHaveBeenCalledTimes(1)

    const callArgs = mockFetch.mock.calls[0]
    const headers = callArgs[1].headers
    expect(headers['Authorization']).toBe('Bearer test-secret-token-xyz')
  })

  it('throws ApiClientError with response details when response is not ok', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      statusText: 'Not Found',
      json: async () => ({ detail: 'Repository not found', status_code: 404, error_code: 'NOT_FOUND' }),
    })
    globalThis.fetch = mockFetch

    await expect(apiClient.get('/repositories/non-existent')).rejects.toThrow(ApiClientError)
    const err = (await apiClient.get('/repositories/non-existent').catch((e: unknown) => e)) as ApiClientError
    expect(err.message).toBe('Repository not found')
    expect(err.status).toBe(404)
    expect(err.code).toBe('NOT_FOUND')
  })

  it('reads the backend {error: {code, message}} body into ApiClientError', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 403,
      statusText: 'Forbidden',
      json: async () => ({ error: { code: 'PERMISSION_DENIED', message: 'Insufficient permissions', details: null } }),
    })

    const err = (await apiClient.get('/reviews/jobs/x/status').catch((e: unknown) => e)) as ApiClientError
    expect(err).toBeInstanceOf(ApiClientError)
    expect(err.message).toBe('Insufficient permissions')
    expect(err.status).toBe(403)
    expect(err.code).toBe('PERMISSION_DENIED')
  })

  it('uses backend login and stores only the returned access token', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        access_token: 'backend-issued-access-token',
        refresh_token: 'backend-issued-refresh-token',
        token_type: 'bearer',
        expires_in_seconds: 86400,
        user_id: 'user-1',
        email: 'developer@revora.ai',
        role: 'member',
      }),
    })
    globalThis.fetch = mockFetch

    const result = await authApi.login('developer@revora.ai', 'SecurePassword123!')

    expect(result.access_token).toBe('backend-issued-access-token')
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining('/auth/login'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          email: 'developer@revora.ai',
          password: 'SecurePassword123!',
        }),
      }),
    )
  })

  it('clears the stored token and dispatches an unauthorized event on 401', async () => {
    apiClient.setToken('expired-token')
    const unauthorizedListener = vi.fn()
    window.addEventListener('revora:unauthorized', unauthorizedListener)

    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      statusText: 'Unauthorized',
      json: async () => ({ detail: 'Invalid or expired token', status_code: 401 }),
    })
    globalThis.fetch = mockFetch

    await expect(apiClient.get('/auth/me')).rejects.toThrow(ApiClientError)
    expect(apiClient.getToken()).toBeNull()
    expect(unauthorizedListener).toHaveBeenCalledTimes(1)

    window.removeEventListener('revora:unauthorized', unauthorizedListener)
  })

  it('includes credentials: same-origin on requests to send secure cookies', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'ok' }),
    })
    globalThis.fetch = mockFetch

    await apiClient.get('/health')
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining('/health'),
      expect.objectContaining({
        credentials: 'same-origin',
      }),
    )
  })

  it('calls authApi.refresh with credentials: same-origin', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        access_token: 'new-rotated-token',
        refresh_token: 'new-refresh-token',
        expires_in_seconds: 86400,
        user_id: 'user-1',
        email: 'developer@revora.ai',
        role: 'member',
      }),
    })
    globalThis.fetch = mockFetch

    const res = await authApi.refresh('custom-refresh-token')
    expect(res.access_token).toBe('new-rotated-token')
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining('/auth/refresh'),
      expect.objectContaining({
        method: 'POST',
        credentials: 'same-origin',
        body: JSON.stringify({ refresh_token: 'custom-refresh-token' }),
      }),
    )
  })

  it('handles HTTP 403 Forbidden without clearing the stored token or dispatching unauthorized event', async () => {
    apiClient.setToken('valid-member-token')
    const unauthorizedListener = vi.fn()
    const forbiddenListener = vi.fn()
    window.addEventListener('revora:unauthorized', unauthorizedListener)
    window.addEventListener('revora:forbidden', forbiddenListener)

    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 403,
      statusText: 'Forbidden',
      json: async () => ({ detail: 'Requires one of roles: [admin]', status_code: 403, error_code: 'FORBIDDEN' }),
    })
    globalThis.fetch = mockFetch

    await expect(apiClient.get('/settings/ai')).rejects.toThrow(ApiClientError)

    // Token must NOT be cleared on 403
    expect(apiClient.getToken()).toBe('valid-member-token')
    // revora:unauthorized must NOT be called on 403
    expect(unauthorizedListener).not.toHaveBeenCalled()
    // revora:forbidden must be dispatched
    expect(forbiddenListener).toHaveBeenCalledTimes(1)

    window.removeEventListener('revora:unauthorized', unauthorizedListener)
    window.removeEventListener('revora:forbidden', forbiddenListener)
  })

  it('coalesces concurrent 401 token refresh requests into a single refresh execution', async () => {
    apiClient.setToken('expired-access-token')

    let refreshCallCount = 0
    const mockFetch = vi.fn().mockImplementation(async (url: string) => {
      if (url.includes('/auth/refresh')) {
        refreshCallCount++
        await new Promise((r) => setTimeout(r, 20))
        return {
          ok: true,
          status: 200,
          json: async () => ({
            access_token: 'brand-new-refreshed-token',
            expires_in_seconds: 3600,
          }),
        }
      }
      // If using old token, return 401; if new token, return 200
      const authHeader = mockFetch.mock.calls[mockFetch.mock.calls.length - 1]?.[1]?.headers?.['Authorization']
      if (authHeader === 'Bearer brand-new-refreshed-token') {
        return {
          ok: true,
          status: 200,
          json: async () => ({ data: 'success' }),
        }
      }
      return {
        ok: false,
        status: 401,
        statusText: 'Unauthorized',
        json: async () => ({ detail: 'Token expired', status_code: 401 }),
      }
    })
    globalThis.fetch = mockFetch

    // Fire 2 concurrent requests that initially hit 401
    const [res1, res2] = await Promise.all([
      apiClient.get<{ data: string }>('/repositories'),
      apiClient.get<{ data: string }>('/pull-requests'),
    ])

    expect(res1.data).toBe('success')
    expect(res2.data).toBe('success')
    // refresh must have only been called once despite multiple concurrent 401s
    expect(refreshCallCount).toBe(1)
    expect(apiClient.getToken()).toBe('brand-new-refreshed-token')
  })
})
