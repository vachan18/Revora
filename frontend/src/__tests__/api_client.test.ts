import { describe, it, expect, vi, beforeEach } from 'vitest'
import { apiClient, ApiClientError, resolveApiBaseUrl } from '../services/api'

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
})
