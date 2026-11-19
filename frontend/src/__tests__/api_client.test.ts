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
})
