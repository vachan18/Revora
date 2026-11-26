import React from 'react'
import { CheckCircle2, GitCommitHorizontal, Loader2 } from 'lucide-react'
import type { ResolvedFinding, ReviewRun } from '@/types'

export interface ReviewLifecycleSummaryProps {
  review: ReviewRun
  resolved: ResolvedFinding[]
  resolvedState: 'idle' | 'loading' | 'error' | 'loaded'
  onRetryResolved?: () => void
}

const Stat: React.FC<{ label: string; value: number; className: string }> = ({ label, value, className }) => (
  <div className="flex flex-col items-start min-w-[72px]">
    <dt className="text-[10px] uppercase tracking-wider text-ink-secondary font-semibold">{label}</dt>
    <dd className={`text-base font-bold font-mono ${className}`}>{value}</dd>
  </div>
)

/**
 * "Changes since last review" for incremental re-review (Issue #115): review scope,
 * new / reopened / recurring / resolved counts, and the list of findings fixed by this push.
 * Renders nothing for reviews created before lifecycle tracking existed.
 */
export const ReviewLifecycleSummary: React.FC<ReviewLifecycleSummaryProps> = ({
  review,
  resolved,
  resolvedState,
  onRetryResolved,
}) => {
  if (!review.review_scope) return null

  const resolvedCount = review.resolved_findings_count ?? 0
  const baseShort = review.base_commit_sha ? review.base_commit_sha.slice(0, 8) : null

  return (
    <section
      aria-labelledby="review-lifecycle-heading"
      className="p-4 rounded-[9px] bg-surface-elevated border border-border space-y-3 text-xs"
      data-testid="review-lifecycle-summary"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="review-lifecycle-heading" className="font-bold text-ink text-sm">
          Changes since last review
        </h2>
        <span className="flex items-center gap-1.5 text-ink-secondary">
          <GitCommitHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
          {review.review_scope === 'incremental' && baseShort ? (
            <span>
              Incremental review of files changed since <code className="font-mono text-ink">{baseShort}</code>
            </span>
          ) : (
            <span>Full review of the pull request</span>
          )}
        </span>
      </div>

      <dl className="flex flex-wrap gap-x-6 gap-y-2">
        <Stat label="New" value={review.new_findings_count ?? 0} className="text-blue-600 dark:text-blue-300" />
        <Stat label="Reopened" value={review.reopened_findings_count ?? 0} className="text-amber-600 dark:text-amber-300" />
        <Stat label="Recurring" value={review.recurring_findings_count ?? 0} className="text-violet-deep dark:text-violet" />
        <Stat label="Resolved" value={resolvedCount} className="text-emerald-600 dark:text-emerald-300" />
      </dl>

      {resolvedCount > 0 && (
        <details className="group rounded-[6px] border border-border bg-surface" data-testid="resolved-findings">
          <summary className="cursor-pointer select-none px-3 py-2 font-semibold text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary rounded-[6px]">
            Resolved since last review ({resolvedCount})
          </summary>
          <div className="px-3 pb-3">
            {resolvedState === 'loading' && (
              <p className="flex items-center gap-2 text-ink-secondary" role="status">
                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" /> Loading resolved findings…
              </p>
            )}
            {resolvedState === 'error' && (
              <p className="text-rose-600 dark:text-rose-400" role="alert">
                Could not load resolved findings.{' '}
                {onRetryResolved && (
                  <button type="button" onClick={onRetryResolved} className="underline font-semibold">
                    Retry
                  </button>
                )}
              </p>
            )}
            {resolvedState === 'loaded' && resolved.length === 0 && (
              <p className="text-ink-secondary">No resolved findings to show.</p>
            )}
            {resolvedState === 'loaded' && resolved.length > 0 && (
              <ul className="space-y-1.5">
                {resolved.map((r) => (
                  <li key={r.id} className="flex items-start gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 mt-0.5 shrink-0 text-emerald-600" aria-hidden="true" />
                    <span>
                      <span className="font-semibold text-ink">{r.title}</span>{' '}
                      <code className="font-mono text-ink-secondary">
                        {r.file_path}:{r.line_start}
                      </code>
                      <span className="sr-only">, severity {r.severity}</span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </details>
      )}
    </section>
  )
}
