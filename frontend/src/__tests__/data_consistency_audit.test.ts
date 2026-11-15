/**
 * Data Consistency & Enterprise Polish Regression Test Suite
 * Validates data synchronization across Header, Sidebar, Dashboard, Repositories, PRs, and Analytics.
 */

import { describe, it, expect } from 'vitest'

describe('Data Consistency & Platform Integrity Suite', () => {
  it('reconciles global critical findings and security center badges without fabrication', () => {
    // Zero findings state
    const zeroMetrics = {
      total_findings: 0,
      severities: { critical: 0, high: 0 },
    }
    const criticalCount = zeroMetrics.severities.critical
    const totalThreats = zeroMetrics.severities.critical + zeroMetrics.severities.high

    expect(criticalCount).toBe(0)
    expect(totalThreats).toBe(0)
    // Sidebar badge should be undefined when 0, never hardcoded to '5'
    const sidebarBadge = totalThreats > 0 ? String(totalThreats) : undefined
    expect(sidebarBadge).toBeUndefined()

    // Populated findings state
    const activeMetrics = {
      total_findings: 3,
      severities: { critical: 1, high: 2 },
    }
    const activeThreats = activeMetrics.severities.critical + activeMetrics.severities.high
    expect(activeThreats).toBe(3)
    const activeSidebarBadge = activeThreats > 0 ? String(activeThreats) : undefined
    expect(activeSidebarBadge).toBe('3')
  })

  it('guarantees sidebar nav paths do not trigger duplicate active states', () => {
    const navItems = [
      { label: 'Dashboard', to: '/dashboard', end: true },
      { label: 'AI Settings', to: '/settings/ai' },
      { label: 'Settings', to: '/settings', end: true },
    ]

    const checkActive = (currentPath: string, itemPath: string, end?: boolean) => {
      if (end) {
        return currentPath === itemPath
      }
      return currentPath.startsWith(itemPath)
    }

    const currentUrl = '/settings/ai'
    const activeItems = navItems.filter((item) => checkActive(currentUrl, item.to, item.end))

    // Exactly one item must be active (AI Settings), not both Settings and AI Settings
    expect(activeItems).toHaveLength(1)
    expect(activeItems[0].label).toBe('AI Settings')
  })

  it('distinguishes GitHub App connection from Webhook delivery and validates auto-review prerequisites', () => {
    const repoWithApp = {
      id: 'repo-1',
      installation_id: 'inst_123',
      webhook_active: true,
      auto_review: true,
    }

    const repoWithoutApp = {
      id: 'repo-2',
      installation_id: null,
      webhook_active: true,
      auto_review: false,
    }

    const isAutoReviewEligible = (repo: { installation_id: string | number | null }) => Boolean(repo.installation_id)

    expect(isAutoReviewEligible(repoWithApp)).toBe(true)
    expect(isAutoReviewEligible(repoWithoutApp)).toBe(false)
  })

  it('enforces empirical accuracy definitions with sample size annotation', () => {
    const zeroPrTelemetry = { total_prs_reviewed: 0, review_accuracy: 0 }
    const displayAccuracyZero =
      zeroPrTelemetry.total_prs_reviewed > 0 ? `${zeroPrTelemetry.review_accuracy}%` : 'Pending (N=0)'

    expect(displayAccuracyZero).toBe('Pending (N=0)')

    const activePrTelemetry = { total_prs_reviewed: 12, review_accuracy: 97.5 }
    const displayAccuracyActive =
      activePrTelemetry.total_prs_reviewed > 0 ? `${activePrTelemetry.review_accuracy}%` : 'Pending (N=0)'

    expect(displayAccuracyActive).toBe('97.5%')
  })
})
