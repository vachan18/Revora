import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { ReviewPolicyModal } from '../components/repositories/review-policy-modal'
import { PolicyHistoryModal } from '../components/repositories/policy-history-modal'
import { repositoryApi } from '../services/api'
import type { Repository, EffectivePolicyResponse, PolicyAuditHistoryItem } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

const mockRepo: Repository = {
  id: 'test-repo-1',
  github_id: 12345,
  owner: 'revora-org',
  name: 'revora-app',
  full_name: 'revora-org/revora-app',
  description: 'Test repository',
  language: 'TypeScript',
  is_private: true,
  default_branch: 'main',
  installation_id: 'inst-1',
  installation_status: 'active',
  webhook_active: true,
  auto_review: true,
  review_config: {
    auto_review_enabled: true,
    review_on_open: true,
    review_on_update: false,
    min_file_changes: 1,
    excluded_paths: ['node_modules/'],
    severity_threshold: 'medium',
    ai_provider: 'gemini',
    ai_model: 'gemini-2.5-pro',
  },
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  last_activity_at: null,
}

const mockEffectivePolicy: EffectivePolicyResponse = {
  repository_id: 'test-repo-1',
  organization_id: 'test-org-1',
  version: 2,
  effective_policy: {
    provider: 'gemini',
    model_name: 'gemini-2.5-pro',
    severity_threshold: 'high',
    ignore_patterns: ['*.min.js', 'dist/**'],
    max_diff_size_kb: 800,
    max_files_limit: 120,
    auto_suggest_fixes: true,
    generate_unit_tests: true,
    rules_profile: 'strict',
    auto_review_enabled: true,
    custom_instructions: 'Focus on auth tokens',
  },
  sources: {
    provider: 'system_default',
    severity_threshold: 'repository',
    ignore_patterns: 'repository',
    max_diff_size_kb: 'organization',
    max_files_limit: 'organization',
    auto_suggest_fixes: 'system_default',
    generate_unit_tests: 'system_default',
    rules_profile: 'system_default',
    auto_review_enabled: 'system_default',
  },
  repository_overrides: {
    severity_threshold: 'high',
    ignore_patterns: ['*.min.js', 'dist/**'],
  },
  organization_baseline: {
    provider: 'gemini',
    severity_threshold: 'medium',
    ignore_patterns: ['node_modules/**'],
    max_diff_size_kb: 800,
    max_files_limit: 120,
    auto_suggest_fixes: true,
    generate_unit_tests: true,
    rules_profile: 'balanced',
    auto_review_enabled: true,
  },
  updated_at: new Date().toISOString(),
  updated_by: 'lead@revora.com',
}

const mockHistory: PolicyAuditHistoryItem[] = [
  {
    id: 'audit-1',
    action: 'review_policy.update',
    version: 2,
    actor_id: 'user-1',
    actor_email: 'lead@revora.com',
    changes: {
      severity_threshold: { old: 'medium', new: 'high' },
      max_diff_size_kb: { old: 500, new: 800 },
    },
    created_at: new Date(Date.now() - 3600000).toISOString(),
  },
  {
    id: 'audit-0',
    action: 'review_policy.reset',
    version: 1,
    actor_id: 'user-admin',
    actor_email: 'admin@revora.com',
    changes: {},
    created_at: new Date(Date.now() - 86400000).toISOString(),
  },
]

describe('Review Policy UI & Inheritance Components', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    vi.restoreAllMocks()
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  describe('ReviewPolicyModal', () => {
    it('loads and renders effective review policy with provenance badges', async () => {
      vi.spyOn(repositoryApi, 'getEffectivePolicy').mockResolvedValue(mockEffectivePolicy)

      await act(async () => {
        root.render(
          <ReviewPolicyModal
            repository={mockRepo}
            open={true}
            onClose={vi.fn()}
            canEdit={true}
          />
        )
      })

      // Check modal title & repo description
      expect(container.textContent).toContain('Repository Review Policy & Precedence')
      expect(container.textContent).toContain(mockRepo.full_name)
      expect(container.textContent).toContain('Revision v2')

      // Check provenance badges
      expect(container.textContent).toContain('Overridden (Repo)')
      expect(container.textContent).toContain('Inherited (Org)')
      expect(container.textContent).toContain('Default (System)')

      // Check ignore patterns chips
      expect(container.textContent).toContain('*.min.js')
      expect(container.textContent).toContain('dist/**')
    })

    it('displays read-only warning and disables modifications when canEdit is false', async () => {
      vi.spyOn(repositoryApi, 'getEffectivePolicy').mockResolvedValue(mockEffectivePolicy)

      await act(async () => {
        root.render(
          <ReviewPolicyModal
            repository={mockRepo}
            open={true}
            onClose={vi.fn()}
            canEdit={false}
          />
        )
      })

      // Read-only banner check
      expect(container.textContent).toContain('You have read-only access to this repository')
      // Save button should not be rendered
      expect(container.textContent).not.toContain('Save Policy Overrides')
    })

    it('submits updated policy overrides to backend', async () => {
      vi.spyOn(repositoryApi, 'getEffectivePolicy').mockResolvedValue(mockEffectivePolicy)
      const updateSpy = vi.spyOn(repositoryApi, 'updatePolicy').mockResolvedValue({
        ...mockEffectivePolicy,
        version: 3,
      })

      await act(async () => {
        root.render(
          <ReviewPolicyModal
            repository={mockRepo}
            open={true}
            onClose={vi.fn()}
            canEdit={true}
          />
        )
      })

      const form = container.querySelector('form')
      expect(form).not.toBeNull()

      await act(async () => {
        form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      })

      expect(updateSpy).toHaveBeenCalledWith(
        mockRepo.id,
        expect.objectContaining({
          provider: 'gemini',
          severity_threshold: 'high',
          max_diff_size_kb: 800,
        })
      )
    })
  })

  describe('PolicyHistoryModal', () => {
    it('fetches and renders audit log items with version and changes', async () => {
      vi.spyOn(repositoryApi, 'getPolicyHistory').mockResolvedValue(mockHistory)

      await act(async () => {
        root.render(
          <PolicyHistoryModal
            repositoryId={mockRepo.id}
            repositoryName={mockRepo.full_name}
            open={true}
            onClose={vi.fn()}
          />
        )
      })

      expect(container.textContent).toContain('Policy Revision & Audit Trail')
      expect(container.textContent).toContain('v2')
      expect(container.textContent).toContain('lead@revora.com')
      expect(container.textContent).toContain('v1')
      expect(container.textContent).toContain('admin@revora.com')
      expect(container.textContent).toContain('severity_threshold')
    })
  })
})
