/**
 * REVORA API Client
 * Centralized HTTP client for backend communication.
 * During development, this connects to the FastAPI backend.
 */

import type { ApiError } from '@/types'

export function resolveApiBaseUrl(): string {
  if (import.meta.env.VITE_API_BASE_URL) {
    return import.meta.env.VITE_API_BASE_URL
  }
  // In production / hosted environments, never fall back to localhost
  if (
    typeof window !== 'undefined' &&
    (import.meta.env.PROD ||
      (window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1'))
  ) {
    return '/api/v1'
  }
  return 'http://localhost:8000/api/v1'
}

const API_BASE_URL = resolveApiBaseUrl()

class ApiClient {
  private baseUrl: string
  private token: string | null = null

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl
  }

  setToken(token: string) {
    this.token = token
  }

  clearToken() {
    this.token = null
  }

  private getHeaders(): HeadersInit {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    }
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`
    }
    return headers
  }

  private buildUrl(path: string, params?: Record<string, string | number>): URL {
    const isAbsolute = this.baseUrl.startsWith('http://') || this.baseUrl.startsWith('https://')
    const base = isAbsolute
      ? this.baseUrl
      : (typeof window !== 'undefined' ? `${window.location.origin}${this.baseUrl}` : `http://localhost:8000${this.baseUrl}`)
    const cleanBase = base.endsWith('/') ? base.slice(0, -1) : base
    const cleanPath = path.startsWith('/') ? path : `/${path}`
    const url = new URL(`${cleanBase}${cleanPath}`)
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          url.searchParams.set(key, String(value))
        }
      })
    }
    return url
  }

  private async handleResponse<T>(response: Response): Promise<T> {
    if (!response.ok) {
      const error: ApiError = await response.json().catch(() => ({
        detail: response.statusText,
        status_code: response.status,
      }))
      throw new ApiClientError(error.detail, error.status_code, error.error_code)
    }
    return response.json()
  }

  async get<T>(path: string, params?: Record<string, string | number>): Promise<T> {
    const url = this.buildUrl(path, params)
    const response = await fetch(url.toString(), {
      method: 'GET',
      headers: this.getHeaders(),
    })
    return this.handleResponse<T>(response)
  }

  async post<T>(path: string, body?: unknown): Promise<T> {
    const url = this.buildUrl(path)
    const response = await fetch(url.toString(), {
      method: 'POST',
      headers: this.getHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    })
    return this.handleResponse<T>(response)
  }

  async put<T>(path: string, body?: unknown): Promise<T> {
    const url = this.buildUrl(path)
    const response = await fetch(url.toString(), {
      method: 'PUT',
      headers: this.getHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    })
    return this.handleResponse<T>(response)
  }

  async patch<T>(path: string, body?: unknown): Promise<T> {
    const url = this.buildUrl(path)
    const response = await fetch(url.toString(), {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: body ? JSON.stringify(body) : undefined,
    })
    return this.handleResponse<T>(response)
  }

  async delete<T>(path: string): Promise<T> {
    const url = this.buildUrl(path)
    const response = await fetch(url.toString(), {
      method: 'DELETE',
      headers: this.getHeaders(),
    })
    return this.handleResponse<T>(response)
  }
}

export class ApiClientError extends Error {
  status: number
  code?: string

  constructor(message: string, status: number, code?: string) {
    super(message)
    this.name = 'ApiClientError'
    this.status = status
    this.code = code
  }
}

export const apiClient = new ApiClient(API_BASE_URL)

// ─── Security & Static Analysis API Methods ─────────────────────────────────

export interface DismissFindingPayload {
  dismissal_reason: string
}

export const securityApi = {
  getMetrics: () => apiClient.get<Record<string, unknown>>('/findings/security/metrics'),
  getScannerStatus: () => apiClient.get<Record<string, unknown>>('/findings/scanners/status'),
  dismissFinding: (id: string, reason: string) =>
    apiClient.post(`/findings/${id}/dismiss`, { dismissal_reason: reason }),
  confirmFinding: (id: string) =>
    apiClient.post(`/findings/${id}/confirm`),
  runStaticScan: (payload: { diff_content?: string; files?: Record<string, string> }) =>
    apiClient.post('/reviews/scan-static', payload),
}

