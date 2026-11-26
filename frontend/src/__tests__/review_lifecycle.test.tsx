import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { FindingLifecycleBadge } from '../components/shared/finding-lifecycle-badge'
import { ReviewLifecycleSummary } from '../components/shared/review-lifecycle-summary'
import type { ResolvedFinding, ReviewRun } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

const baseReview: ReviewRun = {
  id: 'rev-2',
  pull_request_id: 'pr-1',
  status: 'completed',
  trigger: 'auto',
  ai_provider: 'groq',
  ai_model: 'm',
  started_at: '2026-11-21T10:00:00Z',
  completed_at: '2026-11-21T10:01:00Z',
  duration_ms: 1000,
  total_findings: 3,
  critical_count: 0,
  high_count: 1,
  medium_count: 0,
  low_count: 0,
  summary: null,
  findings: [],
  review_scope: 'incremental',
  base_commit_sha: 'abcdef1234567890',
  new_findings_count: 1,
  recurring_findings_count: 2,
  resolved_findings_count: 1,
  reopened_findings_count: 0,
}

const resolved: ResolvedFinding[] = [
  {
    id: 'ident-1',
    pull_request_id: 'pr-1',
    status: 'resolved',
    file_path: 'app/run.py',
    line_start: 3,
    line_end: 3,
    category: 'security',
    severity: 'high',
    title: 'Command injection',
    first_seen_commit_sha: 'abcdef1234567890',
    last_seen_commit_sha: 'abcdef1234567890',
    resolved_commit_sha: 'fedcba',
    resolved_at: '2026-11-21T10:01:00Z',
    reopened_count: 0,
  },
]

describe('Incremental re-review lifecycle UI (Issue #115)', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(() => {
    act(() => root.unmount())
    container.remove()
  })

  it('renders a text badge with an accessible description for each lifecycle state', () => {
    act(() => {
      root.render(
        <>
          <FindingLifecycleBadge state="new" />
          <FindingLifecycleBadge state="recurring" />
          <FindingLifecycleBadge state="reopened" />
          <FindingLifecycleBadge state="suppressed" />
          <FindingLifecycleBadge state="carried" />
        </>
      )
    })
    const badges = Array.from(container.querySelectorAll('[data-testid="finding-lifecycle-badge"]'))
    expect(badges.map((b) => b.textContent)).toEqual(['New', 'Recurring', 'Reopened', 'Suppressed', 'Unchanged'])
    expect(badges[1].getAttribute('aria-label')).toContain('not re-commented')
  })

  it('renders nothing for legacy findings without a lifecycle state', () => {
    act(() => {
      root.render(<FindingLifecycleBadge state={null} />)
    })
    expect(container.innerHTML).toBe('')
  })

  it('shows scope, counts and the resolved findings list', () => {
    act(() => {
      root.render(<ReviewLifecycleSummary review={baseReview} resolved={resolved} resolvedState="loaded" />)
    })
    const text = container.textContent || ''
    expect(text).toContain('Changes since last review')
    expect(text).toContain('Incremental review of files changed since abcdef12')
    const stats = Array.from(container.querySelectorAll('dl > div')).map((d) => d.textContent)
    expect(stats).toEqual(['New1', 'Reopened0', 'Recurring2', 'Resolved1'])
    expect(container.querySelector('[data-testid="resolved-findings"] summary')?.textContent).toBe(
      'Resolved since last review (1)'
    )
    expect(text).toContain('Command injection')
    expect(text).toContain('app/run.py:3')
  })

  it('shows loading and retryable error states for the resolved list', () => {
    const retry = vi.fn()
    act(() => {
      root.render(<ReviewLifecycleSummary review={baseReview} resolved={[]} resolvedState="loading" />)
    })
    expect(container.querySelector('[role="status"]')?.textContent).toContain('Loading resolved findings')

    act(() => {
      root.render(
        <ReviewLifecycleSummary review={baseReview} resolved={[]} resolvedState="error" onRetryResolved={retry} />
      )
    })
    const alert = container.querySelector('[role="alert"]')
    expect(alert?.textContent).toContain('Could not load resolved findings')
    act(() => {
      alert?.querySelector('button')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })
    expect(retry).toHaveBeenCalledTimes(1)
  })

  it('describes a full review and hides the resolved list when nothing was resolved', () => {
    act(() => {
      root.render(
        <ReviewLifecycleSummary
          review={{ ...baseReview, review_scope: 'full', base_commit_sha: null, resolved_findings_count: 0 }}
          resolved={[]}
          resolvedState="idle"
        />
      )
    })
    expect(container.textContent).toContain('Full review of the pull request')
    expect(container.querySelector('[data-testid="resolved-findings"]')).toBeNull()
  })

  it('renders nothing for reviews created before lifecycle tracking', () => {
    act(() => {
      root.render(
        <ReviewLifecycleSummary review={{ ...baseReview, review_scope: null }} resolved={[]} resolvedState="idle" />
      )
    })
    expect(container.innerHTML).toBe('')
  })
})
