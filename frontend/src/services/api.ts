/**
 * REVORA API Client
 * Centralized HTTP client for backend communication.
 * Connects to the FastAPI backend with token persistence, response normalizing, and typed endpoints.
 */

import type {
  ApiError,
  PaginatedResponse,
  Repository,
  PullRequest,
  ReviewJobRetryResponse,
  ReviewRun,
  ResolvedFinding,
  Finding,
  DashboardMetrics,
  AIProvider,
  ConfiguredAIProvider,
  FixProposal,
  User,
  ChangedFile,
  AuthTokenResponse,
  StreamTicketResponse,
  EffectivePolicyResponse,
  ReviewPolicyUpdatePayload,
  PolicyAuditHistoryItem,
  NotificationPreference,
  NotificationPreferenceUpdatePayload,
  NotificationItem,
  AIUsageSummary,
  AIReviewCost,
  AIModelQualityReport,
  AIBudget,
  AIBudgetStatus,
  ReviewAIUsage,
  DemoReviewResult,
  GitHubInstallationSummary,
  GitHubIntegrationStatus,
  OnboardingStatus,
  OrganizationMember,
  OrganizationSummary,
  ReviewPreset,
  TechStack,
  WorkspaceSetupResult,
} from '@/types'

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
  if (typeof window !== 'undefined' && window.location.hostname) {
    return `http://${window.location.hostname}:8000/api/v1`
  }
  return 'http://localhost:8000/api/v1'
}

export const API_BASE_URL = resolveApiBaseUrl()

/** Key under which older builds persisted the access token; purged on load (Issue #218). */
const LEGACY_TOKEN_STORAGE_KEY = 'revora_token'
/** Cross-tab lock name: refresh tokens are single-use, so tabs must not rotate concurrently. */
const REFRESH_LOCK_NAME = 'revora-auth-refresh'

function purgeLegacyStoredToken(): void {
  try {
    localStorage.removeItem(LEGACY_TOKEN_STORAGE_KEY)
  } catch {
    // Storage may be unavailable (private mode, blocked site data): nothing to purge.
  }
}

/** Run `fn` while holding a cross-tab lock when the Web Locks API exists; otherwise run it directly. */
function withRefreshLock<T>(fn: () => Promise<T>): Promise<T> {
  const locks = typeof navigator !== 'undefined' ? navigator.locks : undefined
  if (!locks?.request) {
    return fn()
  }
  return locks.request(REFRESH_LOCK_NAME, fn)
}

class ApiClient {
  private baseUrl: string
  /**
   * Access token held in memory only (Issue #218). It is never written to Web Storage, where any
   * XSS could read it. After a reload this is empty and requests authenticate with the HttpOnly
   * `revora_access_token` cookie (sent via `credentials: 'include'`); the refresh cookie is used
   * only when a request comes back 401, so page loads do not rotate tokens or spend the auth
   * rate-limit budget.
   */
  private token: string | null = null

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl
    if (typeof window !== 'undefined') {
      purgeLegacyStoredToken()
    }
  }

  setToken(token: string) {
    this.token = token
  }

  clearToken() {
    this.token = null
    purgeLegacyStoredToken()
  }

  getToken(): string | null {
    return this.token
  }

  private getHeaders(): HeadersInit {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    }
    const token = this.getToken()
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }
    return headers
  }

  private buildUrl(path: string, params?: Record<string, string | number | boolean | undefined>): URL {
    const isAbsolute = this.baseUrl.startsWith('http://') || this.baseUrl.startsWith('https://')
    const base = isAbsolute
      ? this.baseUrl
      : typeof window !== 'undefined'
        ? `${window.location.origin}${this.baseUrl}`
        : `http://localhost:8000${this.baseUrl}`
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

  private refreshPromise: Promise<boolean> | null = null

  private async refreshSession(): Promise<boolean> {
    if (this.refreshPromise) {
      return this.refreshPromise
    }
    this.refreshPromise = withRefreshLock(async () => {
      try {
        const url = this.buildUrl('/auth/refresh')
        const response = await fetch(url.toString(), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'include',
          body: JSON.stringify({}),
        })
        if (!response.ok) {
          return false
        }
        const data: AuthTokenResponse = await response.json()
        if (data.access_token) {
          this.setToken(data.access_token)
          return true
        }
        return false
      } catch {
        return false
      }
    })
      .catch(() => false)
      .finally(() => {
        this.refreshPromise = null
      })
    return this.refreshPromise
  }

  private async handleResponse<T>(
    response: Response,
    retryFn?: () => Promise<Response>,
  ): Promise<T> {
    if (!response.ok) {
      if (response.status === 401 && retryFn) {
        const refreshed = await this.refreshSession()
        if (refreshed) {
          const retriedResponse = await retryFn()
          if (retriedResponse.ok) {
            if (retriedResponse.status === 204) return {} as T
            return retriedResponse.json()
          }
        }
      }

      if (response.status === 401) {
        this.clearToken()
        if (typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('revora:unauthorized'))
        }
      } else if (response.status === 403) {
        // Acceptance criterion: 403 responses do not incorrectly clear a valid session.
        if (typeof window !== 'undefined') {
          window.dispatchEvent(
            new CustomEvent('revora:forbidden', {
              detail: { status_code: 403, statusText: response.statusText },
            }),
          )
        }
      }

      const error: ApiError = await response.json().catch(() => ({
        detail: response.statusText,
        status_code: response.status,
      }))
      // Backend handlers send {"error": {code, message}}; keep the legacy {detail, status_code} shape working.
      const message =
        error.error?.message ?? (typeof error.detail === 'string' ? error.detail : undefined) ?? response.statusText
      throw new ApiClientError(message, error.status_code ?? response.status, error.error?.code ?? error.error_code)
    }
    if (response.status === 204) {
      return {} as T
    }
    return response.json()
  }

  private isAuthPath(path: string): boolean {
    return (
      path.includes('/auth/login') ||
      path.includes('/auth/refresh') ||
      path.includes('/auth/register') ||
      path.includes('/auth/logout') ||
      path.includes('/auth/github')
    )
  }

  async get<T>(path: string, params?: Record<string, string | number | boolean | undefined>): Promise<T> {
    const url = this.buildUrl(path, params)
    const makeRequest = () =>
      fetch(url.toString(), {
        method: 'GET',
        headers: this.getHeaders(),
        credentials: 'include',
      })
    const response = await makeRequest()
    return this.handleResponse<T>(response, this.isAuthPath(path) ? undefined : makeRequest)
  }

  async post<T>(path: string, body?: unknown): Promise<T> {
    const url = this.buildUrl(path)
    const makeRequest = () =>
      fetch(url.toString(), {
        method: 'POST',
        headers: this.getHeaders(),
        credentials: 'include',
        body: body ? JSON.stringify(body) : undefined,
      })
    const response = await makeRequest()
    return this.handleResponse<T>(response, this.isAuthPath(path) ? undefined : makeRequest)
  }

  async put<T>(path: string, body?: unknown): Promise<T> {
    const url = this.buildUrl(path)
    const makeRequest = () =>
      fetch(url.toString(), {
        method: 'PUT',
        headers: this.getHeaders(),
        credentials: 'include',
        body: body ? JSON.stringify(body) : undefined,
      })
    const response = await makeRequest()
    return this.handleResponse<T>(response, this.isAuthPath(path) ? undefined : makeRequest)
  }

  async patch<T>(path: string, body?: unknown): Promise<T> {
    const url = this.buildUrl(path)
    const makeRequest = () =>
      fetch(url.toString(), {
        method: 'PATCH',
        headers: this.getHeaders(),
        credentials: 'include',
        body: body ? JSON.stringify(body) : undefined,
      })
    const response = await makeRequest()
    return this.handleResponse<T>(response, this.isAuthPath(path) ? undefined : makeRequest)
  }

  async delete<T>(path: string): Promise<T> {
    const url = this.buildUrl(path)
    const makeRequest = () =>
      fetch(url.toString(), {
        method: 'DELETE',
        headers: this.getHeaders(),
        credentials: 'include',
      })
    const response = await makeRequest()
    return this.handleResponse<T>(response, this.isAuthPath(path) ? undefined : makeRequest)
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

// ─── Typed API Endpoints ────────────────────────────────────────────────────

export const authApi = {
  login: (email: string, password: string) =>
    apiClient.post<AuthTokenResponse>('/auth/login', { email, password }),
  register: (email: string, password: string, fullName?: string, organizationName?: string) =>
    apiClient.post<AuthTokenResponse>('/auth/register', {
      email,
      password,
      full_name: fullName?.trim() || undefined,
      organization_name: organizationName?.trim() || undefined,
    }),
  refresh: (refreshToken?: string) =>
    apiClient.post<AuthTokenResponse>('/auth/refresh', refreshToken ? { refresh_token: refreshToken } : {}),
  logout: () => apiClient.post<{ message: string }>('/auth/logout'),
  getSession: () =>
    apiClient.get<{ user_id: string; email: string; role: string; organization_id?: string | null }>('/auth/me'),
}

export const userApi = {
  getMe: () => apiClient.get<User>('/users/me'),
}

// Onboarding (Issue #145). The API key entered in the wizard goes through settingsApi.createAiProvider only.
export const onboardingApi = {
  getStatus: () => apiClient.get<OnboardingStatus>('/users/me/onboarding'),
  saveStep: (step: number) => apiClient.post<OnboardingStatus>('/users/me/onboarding/step', { step }),
  complete: (skipped = false) => apiClient.post<OnboardingStatus>('/users/me/onboarding/complete', { skipped }),
  setupWorkspace: (payload: { organization_name: string; tech_stack: TechStack[]; review_preset: ReviewPreset }) =>
    apiClient.post<WorkspaceSetupResult>('/users/me/onboarding/workspace', payload),
  demoReview: () => apiClient.post<DemoReviewResult>('/users/me/onboarding/demo-review'),
  linkGithub: (githubLogin: string) => apiClient.patch<User>('/users/me/github-link', { github_login: githubLogin }),
}

export const organizationApi = {
  getMine: () => apiClient.get<OrganizationSummary>('/organizations/me'),
  listMembers: () => apiClient.get<OrganizationMember[]>('/organizations/me/members'),
}

export const integrationsApi = {
  getGithubStatus: () => apiClient.get<GitHubIntegrationStatus>('/integrations/github/status'),
  listInstallations: () => apiClient.get<GitHubInstallationSummary[]>('/integrations/github/installations'),
  syncInstallation: (installationId: number) =>
    apiClient.post<{ installation_id: number; synced_count: number }>('/integrations/github/sync', {
      installation_id: installationId,
    }),
}

export const dashboardApi = {
  getMetrics: () => apiClient.get<DashboardMetrics>('/analytics/dashboard'),
  getDeveloperIntelligence: (repoId: string) =>
    apiClient.get<Record<string, unknown>>(`/analytics/repositories/${repoId}/developer-intelligence`),
  exportCsvUrl: (repoId?: string) => {
    const base = `${API_BASE_URL}/analytics/export?format=csv`
    return repoId ? `${base}&repository_id=${encodeURIComponent(repoId)}` : base
  },
  exportJsonUrl: (repoId?: string) => {
    const base = `${API_BASE_URL}/analytics/export?format=json`
    return repoId ? `${base}&repository_id=${encodeURIComponent(repoId)}` : base
  },
  auditReportUrl: (repoId?: string) => {
    const base = `${API_BASE_URL}/analytics/export/audit-report`
    return repoId ? `${base}?repository_id=${encodeURIComponent(repoId)}` : base
  },
}

export const repositoryApi = {
  list: (params?: { page?: number; page_size?: number }) =>
    apiClient.get<PaginatedResponse<Repository>>('/repositories', params),
  get: (id: string) => apiClient.get<Repository>(`/repositories/${id}`),
  getEffectivePolicy: (id: string) =>
    apiClient.get<EffectivePolicyResponse>(`/repositories/${id}/effective-policy`),
  updatePolicy: (id: string, payload: ReviewPolicyUpdatePayload) =>
    apiClient.put<EffectivePolicyResponse>(`/repositories/${id}/policy`, payload),
  resetPolicy: (id: string) =>
    apiClient.post<EffectivePolicyResponse>(`/repositories/${id}/policy/reset`),
  getPolicyHistory: (id: string, limit?: number) =>
    apiClient.get<PolicyAuditHistoryItem[]>(`/repositories/${id}/policy/history`, limit ? { limit } : undefined),
}

export const pullRequestApi = {
  list: (params?: { page?: number; page_size?: number; repository_id?: string; state?: string }) =>
    apiClient.get<PaginatedResponse<PullRequest>>('/pull-requests', params),
  get: (id: string) => apiClient.get<PullRequest>(`/pull-requests/${id}`),
  getDiff: (id: string) => apiClient.get<ChangedFile[]>(`/pull-requests/${id}/diff`),
}

export const reviewApi = {
  list: (params?: { page?: number; page_size?: number; pull_request_id?: string }) =>
    apiClient.get<PaginatedResponse<ReviewRun>>('/reviews', params),
  get: (id: string) => apiClient.get<ReviewRun>(`/reviews/${id}`),
  getEngineResult: (id: string) => apiClient.get<Record<string, unknown>>(`/reviews/${id}/engine-result`),
  getResolvedFindings: (id: string) => apiClient.get<ResolvedFinding[]>(`/reviews/${id}/resolved-findings`),
  trigger: (payload: { repository_id: string; pull_request_id: string; commit_sha?: string }) =>
    apiClient.post<ReviewRun>('/reviews', payload),
  retryJob: (jobId: string) =>
    apiClient.post<ReviewJobRetryResponse>(`/reviews/jobs/${encodeURIComponent(jobId)}/retry`),
  createStreamTicket: (reviewId: string) =>
    apiClient.post<StreamTicketResponse>(`/reviews/${reviewId}/stream-ticket`),
  getStreamUrl: (reviewId: string, ticket?: string) => {
    const base = API_BASE_URL.endsWith('/') ? API_BASE_URL.slice(0, -1) : API_BASE_URL
    const query = ticket ? `?ticket=${encodeURIComponent(ticket)}` : ''
    return `${base}/reviews/${reviewId}/stream${query}`
  },
}

export const findingApi = {
  list: (params?: {
    page?: number
    page_size?: number
    repository_id?: string
    review_id?: string
    severity?: string
    category?: string
  }) => apiClient.get<PaginatedResponse<Finding>>('/findings', params),
  get: (id: string) => apiClient.get<Finding>(`/findings/${id}`),
  dismiss: (id: string, reason: string) =>
    apiClient.post(`/findings/${id}/dismiss`, { dismissal_reason: reason }),
  confirm: (id: string) => apiClient.post(`/findings/${id}/confirm`),
}

export const securityApi = {
  getMetrics: (repository_id?: string) =>
    apiClient.get<Record<string, unknown>>('/findings/security/metrics', { repository_id }),
  getScannerStatus: () => apiClient.get<Record<string, unknown>>('/findings/scanners/status'),
  dismissFinding: (id: string, reason: string) =>
    apiClient.post(`/findings/${id}/dismiss`, { dismissal_reason: reason }),
  confirmFinding: (id: string) => apiClient.post(`/findings/${id}/confirm`),
}

export const settingsApi = {
  listAiProviders: () => apiClient.get<AIProvider[]>('/settings/ai-providers'),
  createAiProvider: (payload: {
    provider_name: string
    model_name: string
    api_key: string
    api_base_url?: string
    is_default?: boolean
  }) => apiClient.post<ConfiguredAIProvider>('/settings/ai-providers', payload),
  deleteAiProvider: (id: string) => apiClient.delete(`/settings/ai-providers/${id}`),
  toggleAiProvider: (id: string) => apiClient.patch<AIProvider>(`/settings/ai-providers/${id}/toggle`),
  testAiProvider: (id: string) =>
    apiClient.post<{ id: string; provider_name: string; model_name: string; healthy: boolean; message: string }>(
      `/settings/ai-providers/${id}/test`
    ),
  getRepoConfig: (repoId: string) => apiClient.get<Record<string, unknown>>(`/settings/repositories/${repoId}/config`),
  updateRepoConfig: (repoId: string, payload: Record<string, unknown>) =>
    apiClient.patch<Record<string, unknown>>(`/settings/repositories/${repoId}/config`, payload),
}

export const aiUsageApi = {
  getSummary: (days = 30) => apiClient.get<AIUsageSummary>('/ai-usage/summary', { days }),
  getTopReviews: (days = 30, limit = 10) => apiClient.get<AIReviewCost[]>('/ai-usage/reviews', { days, limit }),
  getModels: (days = 30) => apiClient.get<AIModelQualityReport>('/ai-usage/models', { days }),
  getBudget: () => apiClient.get<AIBudgetStatus>('/ai-usage/budget'),
  updateBudget: (payload: AIBudget) => apiClient.put<AIBudgetStatus>('/ai-usage/budget', payload),
  getReviewUsage: (reviewId: string) => apiClient.get<ReviewAIUsage>(`/reviews/${reviewId}/ai-usage`),
}

export const fixProposalApi = {
  getForFinding: (findingId: string) => apiClient.get<FixProposal[]>(`/findings/${findingId}/fix-proposals`),
  generate: (findingId: string, customInstructions?: string) =>
    apiClient.post<FixProposal>(`/findings/${findingId}/fix-proposal`, {
      custom_instructions: customInstructions,
    }),
  get: (proposalId: string) => apiClient.get<FixProposal>(`/fix-proposals/${proposalId}`),
  review: (proposalId: string, action: 'approved' | 'rejected', reviewNotes?: string) =>
    apiClient.post<FixProposal>(`/fix-proposals/${proposalId}/review`, {
      action,
      review_notes: reviewNotes,
    }),
  apply: (proposalId: string) => apiClient.post<{ proposal_id: string; status: string; message: string }>(
    `/fix-proposals/${proposalId}/apply`
  ),
}

export const notificationApi = {
  getPreferences: () => apiClient.get<NotificationPreference>('/settings/notifications'),
  updatePreferences: (payload: NotificationPreferenceUpdatePayload) =>
    apiClient.put<NotificationPreference>('/settings/notifications', payload),
  getUnreadCount: () => apiClient.get<{ unread_count: number }>('/notifications/unread-count'),
  list: (params?: {
    limit?: number
    offset?: number
    unread_only?: boolean
    category?: string
    severity?: string
    include_archived?: boolean
  }) => apiClient.get<NotificationItem[]>('/notifications', params),
  markAsRead: (id: string) => apiClient.patch<NotificationItem>(`/notifications/${id}/read`),
  archive: (id: string) => apiClient.patch<NotificationItem>(`/notifications/${id}/archive`),
  markAllRead: (params?: { category?: string }) => {
    const query = params?.category ? `?category=${encodeURIComponent(params.category)}` : ''
    return apiClient.post<{ status: string; marked_read: number }>(`/notifications/mark-all-read${query}`)
  },
  getStreamUrl: () => {
    const base = API_BASE_URL.endsWith('/') ? API_BASE_URL.slice(0, -1) : API_BASE_URL
    return `${base}/notifications/stream`
  },
}

