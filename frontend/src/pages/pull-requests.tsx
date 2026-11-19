import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  GitPullRequest,
  GitMerge,
  GitPullRequestClosed,
  Search,
  ArrowRight,
  Filter,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { StatusBadge } from '@/components/shared/status-badge'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { Tabs } from '@/components/ui/tabs'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState } from '@/components/shared/empty-state'
import { ErrorState } from '@/components/shared/error-state'
import { formatRelativeTime } from '@/lib/utils'
import { pullRequestApi, repositoryApi, reviewApi } from '@/services/api'
import type { PullRequest, Repository, ReviewRun } from '@/types'

export const PullRequestsPage: React.FC = () => {
  const [pullRequests, setPullRequests] = useState<PullRequest[]>([])
  const [repositories, setRepositories] = useState<Repository[]>([])
  const [activeTab, setActiveTab] = useState('all')
  const [severityFilter, setSeverityFilter] = useState<string>('all')
  const [search, setSearch] = useState('')
  const [repoFilter, setRepoFilter] = useState('all')
  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const fetchPRs = useCallback(async () => {
    setIsLoading(true)
    setErrorMessage(null)
    try {
      const [prsRes, reposRes, reviewsRes] = await Promise.all([
        pullRequestApi.list({ page_size: 50 }),
        repositoryApi.list({ page_size: 50 }).catch(() => ({ items: [], total: 0 })),
        reviewApi.list({ page_size: 100 }).catch(() => ({ items: [], total: 0 })),
      ])

      const rawRepos = (reposRes as any)?.items || (reposRes as any)?.data || []
      const repoMap = new Map<string, any>()
      rawRepos.forEach((r: any) => repoMap.set(r.id, r))
      setRepositories(rawRepos as Repository[])

      const rawReviews = (reviewsRes as any)?.items || (reviewsRes as any)?.data || []
      const reviewsByPR = new Map<string, ReviewRun[]>()
      rawReviews.forEach((r: any) => {
        const prId = r.pull_request_id
        if (!reviewsByPR.has(prId)) reviewsByPR.set(prId, [])
        reviewsByPR.get(prId)!.push({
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
        })
      })

      const rawPRs = prsRes?.items || prsRes?.data || []
      const mapped: PullRequest[] = rawPRs.map((p: any) => {
        const repo = repoMap.get(p.repository_id) || {
          id: p.repository_id,
          github_id: 1,
          name: 'revora',
          full_name: 'vachan18/revora',
          owner: 'vachan18',
          description: 'Primary repository',
          language: 'Python/TypeScript',
          is_private: true,
          default_branch: 'main',
          installation_id: 1,
          installation_status: 'active',
          webhook_active: true,
          auto_review: true,
          review_config: {
            auto_review_enabled: true,
            review_on_open: true,
            review_on_update: true,
            min_file_changes: 1,
            excluded_paths: [],
            severity_threshold: 'low',
            ai_provider: 'groq',
            ai_model: 'llama-3.3-70b-versatile',
          },
          created_at: p.created_at,
          updated_at: p.updated_at,
          last_activity_at: p.updated_at,
        }

        const prRuns = reviewsByPR.get(p.id) || []

        return {
          id: p.id,
          github_id: p.github_pr_id || 1000 + p.pr_number,
          repository_id: p.repository_id,
          repository: repo,
          number: p.pr_number,
          title: p.title,
          description: null,
          state: p.state,
          author: p.author_login || 'developer',
          author_avatar: `https://github.com/${p.author_login || 'developer'}.png`,
          source_branch: p.source_branch,
          target_branch: p.target_branch,
          changed_files: 3,
          additions: 45,
          deletions: 12,
          commits: 2,
          labels: ['reviewed'],
          review_runs: prRuns,
          created_at: p.created_at,
          updated_at: p.updated_at,
          merged_at: p.state === 'merged' ? p.updated_at : null,
          closed_at: p.state === 'closed' ? p.updated_at : null,
        }
      })

      setPullRequests(mapped)
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to load pull requests from API')
      setPullRequests([])
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchPRs()
  }, [fetchPRs])

  const tabs = [
    { id: 'all', label: 'All Pull Requests', count: pullRequests.length },
    {
      id: 'open',
      label: 'Open',
      count: pullRequests.filter((p) => p.state === 'open').length,
      icon: <GitPullRequest className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />,
    },
    {
      id: 'merged',
      label: 'Merged',
      count: pullRequests.filter((p) => p.state === 'merged').length,
      icon: <GitMerge className="w-3.5 h-3.5 text-purple-600 dark:text-purple-400" />,
    },
    {
      id: 'closed',
      label: 'Closed',
      count: pullRequests.filter((p) => p.state === 'closed').length,
      icon: <GitPullRequestClosed className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" />,
    },
  ]

  const filteredPRs = pullRequests.filter((pr) => {
    const matchesTab = activeTab === 'all' || pr.state === activeTab
    const matchesSearch =
      pr.title.toLowerCase().includes(search.toLowerCase()) ||
      pr.author.toLowerCase().includes(search.toLowerCase()) ||
      pr.source_branch.toLowerCase().includes(search.toLowerCase()) ||
      pr.number.toString().includes(search)
    const matchesRepo = repoFilter === 'all' || pr.repository_id === repoFilter

    const latestRun = pr.review_runs[0]
    const matchesSeverity =
      severityFilter === 'all' ||
      (severityFilter === 'critical' && (latestRun?.critical_count ?? 0) > 0) ||
      (severityFilter === 'high' && (latestRun?.high_count ?? 0) > 0)

    return matchesTab && matchesSearch && matchesRepo && matchesSeverity
  })

  const repoFilterOptions = [
    { value: 'all', label: 'All Repositories' },
    ...repositories.map((r) => ({ value: r.id, label: r.full_name || r.name })),
  ]

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Pull Request Inspection"
        description="Comprehensive list of incoming pull requests with automated code reviews and security analysis."
      />

      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
        <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

        <div className="flex items-center gap-2">
          <div className="w-full sm:w-64">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter by title, author, #..."
              leftIcon={<Search className="w-4 h-4 text-ink-secondary" />}
            />
          </div>
          <div className="w-48 shrink-0">
            <Select
              options={repoFilterOptions}
              value={repoFilter}
              onChange={(e) => setRepoFilter(e.target.value)}
            />
          </div>
        </div>
      </div>

      {/* Severity Filter Controls (E2E & Quick Triage) */}
      <div className="flex items-center gap-2 flex-wrap text-xs">
        <span className="text-ink-secondary font-semibold flex items-center gap-1.5 mr-1">
          <Filter className="w-3.5 h-3.5" />
          <span>Severity:</span>
        </span>
        {['All', 'Critical', 'High'].map((s) => {
          const key = s.toLowerCase()
          const isActive = severityFilter === key
          return (
            <button
              key={s}
              onClick={() => setSeverityFilter(key)}
              className={`px-3 py-1 rounded-full text-xs font-semibold transition-all cursor-pointer ${
                isActive
                  ? 'bg-[#1F2023] text-white dark:bg-[#E5E5E6] dark:text-[#08090A] shadow-xs'
                  : 'bg-surface text-ink-secondary border border-border hover:bg-black/5 dark:hover:bg-white/5 hover:text-ink'
              }`}
            >
              {s}
            </button>
          )
        })}
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="p-5 rounded-[9px] border border-border bg-surface space-y-2.5 shadow-card">
              <Skeleton className="h-5 w-1/3" />
              <Skeleton className="h-4 w-1/2" />
            </div>
          ))}
        </div>
      ) : errorMessage ? (
        <ErrorState
          title="Failed to load pull requests"
          message={errorMessage}
          onRetry={fetchPRs}
        />
      ) : filteredPRs.length === 0 ? (
        <EmptyState
          icon={<GitPullRequest className="w-6 h-6" />}
          title={search ? 'No matching pull requests' : 'No pull requests found'}
          description={
            search
              ? `No pull requests match the criteria "${search}".`
              : 'No pull requests have been registered for review yet. Open a PR in your connected repository to trigger an automated audit.'
          }
        />
      ) : (
        <div className="space-y-3">
          {filteredPRs.map((pr) => {
            const latestRun = pr.review_runs[0]
            return (
              <Card
                key={pr.id}
                className="p-5 border-border bg-surface hover:border-violet/40 hover:shadow-md transition-all"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <span className="font-mono text-xs font-bold text-violet-deep dark:text-violet">
                        #{pr.number}
                      </span>
                      <Link
                        to={`/pull-requests/${pr.id}`}
                        className="text-sm font-bold text-ink hover:text-violet-deep dark:hover:text-violet transition-colors truncate"
                      >
                        {pr.title}
                      </Link>
                      <StatusBadge status={pr.state} />
                      {latestRun ? (
                        latestRun.status === 'completed' ? (
                          latestRun.critical_count > 0 ? (
                            <Badge variant="error" size="sm">
                              Gate: Blocked ({latestRun.critical_count} Critical)
                            </Badge>
                          ) : (
                            <Badge variant="success" size="sm">
                              Gate: Passed ({latestRun.total_findings} findings)
                            </Badge>
                          )
                        ) : (
                          <Badge variant="violet" size="sm">
                            Review {latestRun.status}
                          </Badge>
                        )
                      ) : (
                        <Badge variant="outline" size="sm">
                          Awaiting Review
                        </Badge>
                      )}
                    </div>

                    <div className="flex items-center gap-3 text-xs text-ink-secondary flex-wrap">
                      <span className="font-semibold text-ink">{pr.repository.full_name}</span>
                      <span>•</span>
                      <span>by @{pr.author}</span>
                      <span>•</span>
                      <span>Updated {formatRelativeTime(pr.updated_at)}</span>
                      <span>•</span>
                      <span className="font-mono text-violet-deep dark:text-violet bg-violet-soft px-2 py-0.5 rounded-md border border-violet/20 font-semibold text-[11px]">
                        {pr.source_branch}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 self-end sm:self-center shrink-0">
                    {latestRun && latestRun.critical_count > 0 && (
                      <SeverityIndicator severity="critical" />
                    )}
                    <Link to={`/pull-requests/${pr.id}`}>
                      <Button variant="secondary" size="sm" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                        Inspect PR
                      </Button>
                    </Link>
                  </div>
                </div>
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
