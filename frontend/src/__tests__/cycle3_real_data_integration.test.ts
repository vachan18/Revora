import { describe, it, expect, vi, beforeEach } from 'vitest'
import {
  apiClient,
  userApi,
  dashboardApi,
  repositoryApi,
  pullRequestApi,
  settingsApi,
  fixProposalApi,
} from '../services/api'

describe('Cycle 3 API Services & Live Wiring Tests', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    apiClient.clearToken()
  })

  it('userApi.getMe retrieves authenticated user profile', async () => {
    const mockUser = {
      id: 'usr_123',
      email: 'engineer@revora.ai',
      full_name: 'Lead Engineer',
      role: 'admin',
    }
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce(mockUser)

    const user = await userApi.getMe()
    expect(user.id).toBe('usr_123')
    expect(user.email).toBe('engineer@revora.ai')
  })

  it('dashboardApi.getMetrics retrieves live telemetry', async () => {
    const mockTelemetry = {
      total_reviews: 42,
      total_findings: 18,
      active_repositories: 5,
      average_review_duration_ms: 1250,
      severities: { critical: 1, high: 3, medium: 8, low: 6, info: 0 },
      categories: { security: 4, performance: 5, architecture: 3, code_quality: 6 },
    }
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce(mockTelemetry)

    const data: any = await dashboardApi.getMetrics()
    expect(data.total_reviews).toBe(42)
    expect(data.active_repositories).toBe(5)
  })

  it('repositoryApi and pullRequestApi communicate with correct endpoints', async () => {
    const mockRepos = { items: [{ id: 'repo_1', full_name: 'revora/core' }], total: 1 }
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValueOnce(mockRepos)

    const repos = await repositoryApi.list({ page_size: 10 })
    expect(repos.items.length).toBe(1)
    expect(getSpy).toHaveBeenCalledWith('/repositories', { page_size: 10 })

    const mockPR = { id: 'pr_1', title: 'Feature PR', pr_number: 45 }
    getSpy.mockResolvedValueOnce(mockPR)

    const pr = await pullRequestApi.get('pr_1')
    expect(pr.title).toBe('Feature PR')
  })

  it('settingsApi manages AI providers lifecycle', async () => {
    const listSpy = vi.spyOn(apiClient, 'get').mockResolvedValueOnce([
      { id: 'prov_1', provider_name: 'gemini', model_name: 'gemini-2.5-pro', is_active: true },
    ])
    const providers = await settingsApi.listAiProviders()
    expect(providers.length).toBe(1)
    expect(listSpy).toHaveBeenCalledWith('/settings/ai-providers')

    const createSpy = vi.spyOn(apiClient, 'post').mockResolvedValueOnce({
      id: 'prov_2',
      provider_name: 'anthropic',
      model_name: 'claude-3-7-sonnet',
    })
    const created = await settingsApi.createAiProvider({
      provider_name: 'anthropic',
      model_name: 'claude-3-7-sonnet',
      api_key: 'test',
    })
    expect(created.id).toBe('prov_2')
    expect(createSpy).toHaveBeenCalled()

    const delSpy = vi.spyOn(apiClient, 'delete').mockResolvedValueOnce({})
    await settingsApi.deleteAiProvider('prov_2')
    expect(delSpy).toHaveBeenCalledWith('/settings/ai-providers/prov_2')
  })

  it('fixProposalApi supports generation, approval and application', async () => {
    const mockProposal = {
      id: 'prop_1',
      finding_id: 'find_1',
      status: 'pending_review',
      suggested_snippet: 'x = safe_query()',
    }
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValueOnce(mockProposal)

    const generated = await fixProposalApi.generate('find_1')
    expect(generated.id).toBe('prop_1')
    expect(postSpy).toHaveBeenCalledWith('/findings/find_1/fix-proposal', {
      custom_instructions: undefined,
    })

    postSpy.mockResolvedValueOnce({ ...mockProposal, status: 'approved' })
    const reviewed = await fixProposalApi.review('prop_1', 'approved', 'LGTM')
    expect(reviewed.status).toBe('approved')

    postSpy.mockResolvedValueOnce({
      proposal_id: 'prop_1',
      status: 'applied',
      message: 'Code patch applied',
    })
    const applied = await fixProposalApi.apply('prop_1')
    expect(applied.status).toBe('applied')
  })
})
