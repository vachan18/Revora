import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  History,
  Search,
  ArrowRight,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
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
        conclusion: r.conclusion,
        trigger: 'auto',
        ai_provider: r.ai_provider || 'groq',
        ai_model: r.ai_model || 'llama-3.3-70b-versatile',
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
          leftIcon={<Search className="w-4 h-4 text-ink-secondary" />}
        />
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="p-5 rounded-[9px] border border-border bg-surface space-y-2.5 shadow-card">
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
                className="p-5 border-border bg-surface hover:border-violet/40 hover:shadow-md transition-all"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      {matchingPR && (
                        <span className="font-mono text-xs font-bold text-violet-deep dark:text-violet">
                          #{matchingPR.number}
                        </span>
                      )}
                      <Link
                        to={matchingPR ? `/pull-requests/${matchingPR.id}` : '#'}
                        className="text-sm font-bold text-ink hover:text-violet-deep dark:hover:text-violet transition-colors truncate"
                      >
                        {matchingPR ? matchingPR.title : `Review Job #${run.id.slice(0, 8)}`}
                      </Link>
                      <StatusBadge status={run.status} />
                      <Badge
                        variant={run.critical_count > 0 ? 'error' : 'success'}
                        size="sm"
                        className="font-mono text-[10px]"
                      >
                        Gate: {run.critical_count > 0 ? 'BLOCKED' : (run.conclusion || 'PASSED').toUpperCase()}
                      </Badge>
                    </div>

                    <div className="flex items-center gap-3 text-xs text-ink-secondary flex-wrap">
                      <span>Model: <span className="text-ink font-mono font-semibold">{run.ai_model}</span></span>
                      <span>•</span>
                      <span>Duration: {((run.duration_ms || 1200) / 1000).toFixed(1)}s</span>
                      <span>•</span>
                      <span>{formatRelativeTime(run.started_at)}</span>
                    </div>

                    <div className="flex items-center gap-2 pt-1 text-xs">
                      {run.critical_count > 0 && (
                        <Badge variant="error" size="sm">
                          {run.critical_count} critical
                        </Badge>
                      )}
                      {run.high_count > 0 && (
                        <Badge variant="warning" size="sm">
                          {run.high_count} high
                        </Badge>
                      )}
                      <span className="text-ink-secondary font-medium">
                        {run.total_findings} total findings
                      </span>
                    </div>
                  </div>

                  {matchingPR && (
                    <div className="self-end sm:self-center shrink-0">
                      <Link to={`/pull-requests/${matchingPR.id}`}>
                        <Button variant="secondary" size="sm" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                          Inspect Report
                        </Button>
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
