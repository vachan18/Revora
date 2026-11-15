import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  History,
  Search,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { StatusBadge } from '@/components/shared/status-badge'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState } from '@/components/shared/empty-state'
import { ErrorState } from '@/components/shared/error-state'
import { formatRelativeTime } from '@/lib/utils'
import { reviewApi, pullRequestApi } from '@/services/api'
import type { ReviewRun, PullRequest } from '@/types'

export const ReviewsPage: React.FC = () => {
  const [reviews, setReviews] = useState<ReviewRun[]>([])
  const [pullRequests, setPullRequests] = useState<PullRequest[]>([])
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const loadReviews = useCallback(async () => {
    setIsLoading(true)
    setErrorMessage(null)
    try {
      const [reviewRes, prRes] = await Promise.all([
        reviewApi.list({ page_size: 50 }),
        pullRequestApi.list({ page_size: 50 }).catch(() => ({ items: [], total: 0 })),
      ])

      const rawPRs = (prRes as any)?.items || (prRes as any)?.data || []
      setPullRequests(rawPRs as PullRequest[])

      const rawReviews = (reviewRes as any)?.items || (reviewRes as any)?.data || []
      const mapped: ReviewRun[] = rawReviews.map((r: any) => ({
        id: r.id,
        pull_request_id: r.pull_request_id,
        status: r.status || 'completed',
        trigger: 'auto',
        ai_provider: 'gemini',
        ai_model: 'gemini-2.5-pro',
        started_at: r.created_at || new Date().toISOString(),
        completed_at: r.updated_at || null,
        duration_ms: r.duration_ms || 1200,
        total_findings: r.total_findings || 0,
        critical_count: r.critical_findings || 0,
        high_count: r.high_findings || 0,
        medium_count: 0,
        low_count: 0,
        summary: r.summary || null,
        findings: [],
      }))
      setReviews(mapped)
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to load review audit log')
      setReviews([])
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    loadReviews()
  }, [loadReviews])

  const filteredReviews = reviews.filter((r) => {
    const matchingPR = pullRequests.find((p) => p.id === r.pull_request_id)
    const prTitle = matchingPR?.title?.toLowerCase() || ''
    const prNum = matchingPR?.number?.toString() || ''
    const q = search.toLowerCase()
    return r.id.toLowerCase().includes(q) || prTitle.includes(q) || prNum.includes(q)
  })

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Review Audit Log"
        description="Chronological log of all automated pull request reviews executed by REVORA."
      />

      <div className="w-full sm:w-80">
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter review history..."
          leftIcon={<Search className="w-4 h-4 text-muted" />}
        />
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="p-5 rounded-xl border border-border bg-surface/50 space-y-2">
              <Skeleton className="h-5 w-1/3" />
              <Skeleton className="h-4 w-1/2" />
            </div>
          ))}
        </div>
      ) : errorMessage ? (
        <ErrorState
          title="Review History Unavailable"
          message={errorMessage}
          onRetry={loadReviews}
        />
      ) : filteredReviews.length === 0 ? (
        <EmptyState
          icon={<History className="w-6 h-6" />}
          title={search ? 'No matching reviews' : 'No review history'}
          description={
            search
              ? `No review runs matched "${search}".`
              : 'No automated reviews have executed yet. Open or update a pull request to trigger a review job.'
          }
        />
      ) : (
        <div className="space-y-3">
          {filteredReviews.map((run) => {
            const matchingPR = pullRequests.find((p) => p.id === run.pull_request_id)

            return (
              <Card
                key={run.id}
                className="p-5 border-border/80 bg-surface/90 hover:border-purple-highlight/30 transition-all"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      {matchingPR && (
                        <span className="font-mono text-xs font-semibold text-purple-highlight">
                          #{matchingPR.number}
                        </span>
                      )}
                      <Link
                        to={matchingPR ? `/pull-requests/${matchingPR.id}` : '#'}
                        className="text-sm font-semibold text-white hover:text-purple-highlight transition-colors truncate"
                      >
                        {matchingPR ? matchingPR.title : `Review Job #${run.id.slice(0, 8)}`}
                      </Link>
                      <StatusBadge status={run.status} />
                    </div>

                    <div className="flex items-center gap-3 text-xs text-muted flex-wrap">
                      <span>Model: <span className="text-white font-mono">{run.ai_model}</span></span>
                      <span>•</span>
                      <span>Duration: {((run.duration_ms || 1200) / 1000).toFixed(1)}s</span>
                      <span>•</span>
                      <span>{formatRelativeTime(run.started_at)}</span>
                    </div>

                    <div className="flex items-center gap-3 pt-1 text-xs">
                      <span className="text-error font-medium">{run.critical_count} critical</span>
                      <span>•</span>
                      <span className="text-warning font-medium">{run.high_count} high</span>
                      <span>•</span>
                      <span>{run.total_findings} total findings</span>
                    </div>
                  </div>

                  {matchingPR && (
                    <div className="self-end sm:self-center shrink-0">
                      <Link to={`/pull-requests/${matchingPR.id}`}>
                        <button className="text-xs text-purple-highlight hover:underline font-medium">
                          Inspect Report →
                        </button>
                      </Link>
                    </div>
                  )}
                </div>
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
