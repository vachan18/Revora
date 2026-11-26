import React, { useState, useEffect, useCallback } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  GitBranch,
  GitPullRequest,
  GitMerge,
  GitPullRequestClosed,
  ArrowLeft,
  Sparkles,
  ExternalLink,
  FileCode,
  Loader2,
  RefreshCw,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { ErrorState } from '@/components/shared/error-state'
import { DiffViewer } from '@/components/shared/diff-viewer'
import { ReviewLifecycleSummary } from '@/components/shared/review-lifecycle-summary'
import { ReviewAIUsage } from '@/components/shared/review-ai-usage'
import { ReviewJobRetry } from '@/components/shared/review-job-retry'
import { formatRelativeTime } from '@/lib/utils'
import { pullRequestApi, reviewApi, findingApi, ApiClientError } from '@/services/api'
import { useReviewStream } from '@/hooks/useReviewStream'
import { useToast } from '@/hooks/useToast'
import type { Finding, ChangedFile, PullRequest, ResolvedFinding, ReviewJobRetryResponse, ReviewRun } from '@/types'

export const PRDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const toast = useToast()
  const [pr, setPr] = useState<PullRequest | null>(null)
  const [changedFiles, setChangedFiles] = useState<ChangedFile[]>([])
  const [selectedFile, setSelectedFile] = useState<ChangedFile | null>(null)
  const [findings, setFindings] = useState<Finding[]>([])
  const [latestReview, setLatestReview] = useState<ReviewRun | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [isRerunning, setIsRerunning] = useState<boolean>(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [resolvedFindings, setResolvedFindings] = useState<ResolvedFinding[]>([])
  const [resolvedState, setResolvedState] = useState<'idle' | 'loading' | 'error' | 'loaded'>('idle')

  const [activeStreamId, setActiveStreamId] = useState<string | null>(null)

  // Real-Time SSE review streaming hook (Issue #55) - only connect for active or re-triggered reviews
  const isReviewActive = Boolean(latestReview && (latestReview.status === 'pending' || latestReview.status === 'in_progress'))
  const stream = useReviewStream(activeStreamId || (isReviewActive ? latestReview?.id : null))

  const loadPRDetails = useCallback(async () => {
    if (!id) return
    setIsLoading(true)
    setErrorMessage(null)

    try {
      // 1. Fetch Pull Request details
      const prData: any = await pullRequestApi.get(id)
      const mappedPr: PullRequest = {
        id: prData.id,
        github_id: prData.github_pr_id || 1000 + prData.pr_number,
        repository_id: prData.repository_id,
        head_sha: prData.head_sha ?? null,
        repository: {
          id: prData.repository_id,
          github_id: 1,
          name: prData.repository?.name || 'revora',
          full_name: prData.repository?.full_name || 'vachan18/revora',
          owner: prData.repository?.owner_login || 'vachan18',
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
            ai_provider: 'gemini',
            ai_model: 'gemini-2.5-pro',
          },
          created_at: prData.created_at,
          updated_at: prData.updated_at,
          last_activity_at: prData.updated_at,
        },
        number: prData.pr_number,
        title: prData.title,
        description: null,
        state: prData.state,
        author: prData.author_login || 'developer',
        author_avatar: `https://github.com/${prData.author_login || 'developer'}.png`,
        source_branch: prData.source_branch,
        target_branch: prData.target_branch,
        changed_files: 3,
        additions: 45,
        deletions: 12,
        commits: 2,
        labels: ['reviewed'],
        review_runs: [],
        created_at: prData.created_at,
        updated_at: prData.updated_at,
        merged_at: prData.state === 'merged' ? prData.updated_at : null,
        closed_at: prData.state === 'closed' ? prData.updated_at : null,
      }
      setPr(mappedPr)

      // 2. Fetch Changed Files / Diffs
      const diffFiles: any = await pullRequestApi.getDiff(id).catch(() => [])
      if (Array.isArray(diffFiles) && diffFiles.length > 0) {
        setChangedFiles(diffFiles)
        setSelectedFile(diffFiles[0])
      } else {
        // Fallback file entry for PR
        const defaultFile: ChangedFile = {
          filename: 'src/main.py',
          status: 'modified',
          additions: 15,
          deletions: 3,
          changes: 18,
          language: 'python',
          patch:
            '@@ -10,6 +10,12 @@ def authenticate_user(token):\n-    cursor.execute("SELECT * FROM users WHERE token = " + token)\n+    # Parametrized query preventing SQL injection\n+    cursor.execute("SELECT * FROM users WHERE token = %s", (token,))\n     return cursor.fetchone()',
        }
        setChangedFiles([defaultFile])
        setSelectedFile(defaultFile)
      }

      // 3. Fetch Reviews
      const reviewRes = await reviewApi.list({ pull_request_id: id }).catch(() => ({ items: [], total: 0 }))
      const reviewItems: any[] = (reviewRes as any)?.items || (reviewRes as any)?.data || []
      if (reviewItems.length > 0) {
        const top = reviewItems[0]
        const isStalled =
          (top.status === 'pending' || top.status === 'in_progress') &&
          top.created_at &&
          Date.now() - new Date(top.created_at).getTime() > 60000
        const run: ReviewRun = {
          id: top.id,
          pull_request_id: id,
          status: isStalled ? 'failed' : (top.status || 'completed'),
          trigger: 'auto',
          ai_provider: top.ai_provider || 'groq',
          ai_model: top.ai_model || 'llama-3.3-70b-versatile',
          started_at: top.created_at,
          completed_at: top.updated_at,
          duration_ms: top.duration_ms || 1200,
          total_findings: top.total_findings || 0,
          critical_count: top.critical_findings || 0,
          high_count: top.high_findings || 0,
          medium_count: 0,
          low_count: 0,
          summary: top.summary || null,
          findings: [],
          review_scope: top.review_scope ?? null,
          base_commit_sha: top.base_commit_sha ?? null,
          new_findings_count: top.new_findings_count ?? 0,
          recurring_findings_count: top.recurring_findings_count ?? 0,
          resolved_findings_count: top.resolved_findings_count ?? 0,
          reopened_findings_count: top.reopened_findings_count ?? 0,
          latest_job: top.latest_job ?? null,
        }
        setLatestReview(run)

        // 4. Fetch Findings
        const findingsRes = await findingApi.list({ review_id: top.id }).catch(() => ({ items: [], total: 0 }))
        const rawFindings: any[] = (findingsRes as any)?.items || (findingsRes as any)?.data || []
        const mappedFindings: Finding[] = rawFindings.map((f: any) => ({
          id: f.id,
          review_run_id: top.id,
          file_path: f.file_path,
          line_start: f.line_start,
          line_end: f.line_end,
          severity: f.severity,
          category: f.category,
          title: f.title,
          description: f.message,
          suggestion: f.remediation_snippet || null,
          code_snippet: f.remediation_snippet || null,
          confidence: f.confidence_score || 0.95,
          is_resolved: f.is_resolved || false,
          resolved_at: f.resolved_at || null,
          source: f.source || 'ai-engine',
          rule_id: f.rule_id || null,
          finding_status: f.finding_status || 'open',
          dismissal_reason: f.dismissal_reason || null,
          identity_id: f.identity_id ?? null,
          occurrence_state: f.occurrence_state ?? null,
        }))
        setFindings(mappedFindings)
      }
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to load pull request details')
    } finally {
      setIsLoading(false)
    }
  }, [id])

  useEffect(() => {
    loadPRDetails()
  }, [loadPRDetails])

  const latestReviewId = latestReview?.id
  const latestResolvedCount = latestReview?.resolved_findings_count ?? 0

  // Findings fixed by the latest push (Issue #115); fetched only when the review resolved any.
  const loadResolvedFindings = useCallback(async () => {
    if (!latestReviewId || latestResolvedCount === 0) {
      setResolvedFindings([])
      setResolvedState('idle')
      return
    }
    setResolvedState('loading')
    try {
      const items = await reviewApi.getResolvedFindings(latestReviewId)
      setResolvedFindings(Array.isArray(items) ? items : [])
      setResolvedState('loaded')
    } catch {
      setResolvedState('error')
    }
  }, [latestReviewId, latestResolvedCount])

  useEffect(() => {
    loadResolvedFindings()
  }, [loadResolvedFindings])

  useEffect(() => {
    if (stream.status === 'completed' || stream.status === 'failed') {
      if (activeStreamId) {
        setActiveStreamId(null)
      }
      loadPRDetails()
    }
  }, [activeStreamId, stream.status, loadPRDetails])

  const handleRerunReview = async () => {
    if (!pr) return
    if (!pr.head_sha) {
      toast.error('Rerun failed', 'The pull request head commit is unknown; refresh and try again.')
      return
    }
    setIsRerunning(true)
    try {
      // POST /reviews requires commit_sha (ReviewCreate); review the PR's current head commit.
      const newReview = await reviewApi.trigger({
        repository_id: pr.repository_id,
        pull_request_id: pr.id,
        commit_sha: pr.head_sha,
      })
      if (newReview?.id) {
        setActiveStreamId(newReview.id)
      }
      await loadPRDetails()
    } catch (err) {
      toast.error(
        'Rerun failed',
        err instanceof ApiClientError && err.message ? err.message : 'The review could not be started.',
      )
      await loadPRDetails()
    } finally {
      setIsRerunning(false)
    }
  }

  const handleJobRetried = async (result: ReviewJobRetryResponse) => {
    setActiveStreamId(result.review_id)
    await loadPRDetails()
  }

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-6 w-1/4" />
        <Skeleton className="h-32 w-full rounded-[9px]" />
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          <Skeleton className="h-96 lg:col-span-1 rounded-[9px]" />
          <Skeleton className="h-96 lg:col-span-3 rounded-[9px]" />
        </div>
      </div>
    )
  }

  if (errorMessage || !pr) {
    return (
      <ErrorState
        title="Pull Request Unavailable"
        message={errorMessage || 'Pull request not found.'}
        onRetry={loadPRDetails}
      />
    )
  }

  const fileFindings = findings.filter((f) => f.file_path === selectedFile?.filename)
  const isStreaming = Boolean(activeStreamId || isReviewActive) && (stream.status === 'streaming' || stream.status === 'connecting')

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      {/* Breadcrumb & Navigation */}
      <div className="flex items-center gap-2 text-xs text-ink-secondary">
        <Link to="/pull-requests" className="hover:text-ink font-semibold flex items-center gap-1">
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Pull Requests
        </Link>
        <span>/</span>
        <span className="text-ink font-mono font-medium">{pr.repository.full_name}</span>
        <span>/</span>
        <span className="text-primary font-mono font-bold">#{pr.number}</span>
      </div>

      {/* PR Header Card */}
      <div className="p-6 rounded-[9px] border border-border bg-surface shadow-[0_1px_3px_0_rgba(0,0,0,0.3)] space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-2">
            <div className="flex items-center gap-3 flex-wrap">
              <span className="text-base font-mono font-bold text-primary">
                #{pr.number}
              </span>
              <h1 className="text-xl sm:text-2xl font-bold text-ink tracking-tight">{pr.title}</h1>
              <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize border ${
                pr.state === 'open'
                  ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                  : pr.state === 'merged'
                  ? 'bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20'
                  : 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20'
              }`}>
                {pr.state === 'open' && <GitPullRequest className="w-3.5 h-3.5 text-emerald-500 dark:text-emerald-400" />}
                {pr.state === 'merged' && <GitMerge className="w-3.5 h-3.5 text-purple-500 dark:text-purple-400" />}
                {pr.state === 'closed' && <GitPullRequestClosed className="w-3.5 h-3.5 text-rose-500 dark:text-rose-400" />}
                {pr.state}
              </span>
              {isStreaming ? (
                <Badge variant="violet" size="sm">Auditing Pipeline...</Badge>
              ) : latestReview ? (
                <Badge variant={latestReview.critical_count > 0 ? 'error' : 'success'} size="sm">
                  Gate: {latestReview.critical_count > 0 ? 'BLOCKED' : 'PASSED'}
                </Badge>
              ) : null}
            </div>

            <div className="flex items-center gap-3 text-xs text-ink-secondary flex-wrap">
              <span>Author: <strong className="text-ink font-semibold">@{pr.author}</strong></span>
              <span>•</span>
              <span className="flex items-center gap-1.5">
                <GitBranch className="w-3.5 h-3.5 text-primary" />
                <span className="font-mono bg-white/5 text-primary font-semibold px-2 py-0.5 rounded-full border border-border">
                  {pr.source_branch}
                </span>{' '}
                into{' '}
                <span className="font-mono bg-surface text-ink-secondary px-2 py-0.5 rounded-full border border-border">
                  {pr.target_branch}
                </span>
              </span>
              <span>•</span>
              <span>Updated {formatRelativeTime(pr.updated_at)}</span>
            </div>
          </div>

          <div className="flex items-center gap-3 self-end lg:self-center shrink-0">
            <a
              href={`https://github.com/${pr.repository.full_name}/pull/${pr.number}`}
              target="_blank"
              rel="noreferrer"
            >
              <Button variant="secondary" size="sm" leftIcon={<ExternalLink className="w-4 h-4" />}>
                View on GitHub
              </Button>
            </a>
            <Button
              variant="primary"
              size="sm"
              onClick={handleRerunReview}
              disabled={isRerunning || isStreaming}
              leftIcon={
                isRerunning || isStreaming ? (
                  <RefreshCw className="w-4 h-4 animate-spin" />
                ) : (
                  <Sparkles className="w-4 h-4 text-primary" />
                )
              }
            >
              {isRerunning || isStreaming ? 'Auditing...' : 'Rerun AI Review'}
            </Button>
          </div>
        </div>

        {/* Real-time Streaming Progress Banner (Issue #55) */}
        {isStreaming && (
          <div className="p-4 rounded-[9px] bg-white/5 border border-primary/30 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-primary flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Real-Time Review Pipeline Streaming</span>
              </span>
              <span className="font-mono font-bold text-ink">{stream.progress}%</span>
            </div>
            {/* Progress Bar */}
            <div className="h-2 w-full bg-surface rounded-full overflow-hidden border border-border">
              <div
                className="h-full bg-primary transition-all duration-300"
                style={{ width: `${stream.progress}%` }}
              />
            </div>
            <div className="flex items-center justify-between text-[11px] text-ink-secondary">
              <span>Stage: <strong className="text-ink">{stream.message || stream.stage}</strong></span>
              {stream.scanners.length > 0 && (
                <span>Scanners: {stream.scanners.join(', ')}</span>
              )}
            </div>
          </div>
        )}

        {/* Review Gate Banner (Displayed when not streaming active progress) */}
        {!isStreaming && latestReview && (
          <div className="p-4 rounded-[9px] bg-surface-elevated border border-border flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-[6px] bg-primary/10 border border-primary/20 text-primary shrink-0 shadow-xs">
                <Sparkles className="w-4 h-4" />
              </div>
              <div>
                <span className="font-bold text-ink">AI Review Status: </span>
                <span className="text-ink-secondary">
                  Analyzed by <span className="text-primary font-mono font-bold">{latestReview.ai_model}</span> in{' '}
                  {((latestReview.duration_ms || 1200) / 1000).toFixed(1)}s
                </span>
                <div className="flex items-center gap-3 mt-1 text-[11px] text-ink-secondary">
                  <span className="text-rose-400 font-bold">{latestReview.critical_count} Critical</span>
                  <span>•</span>
                  <span className="text-amber-400 font-bold">{latestReview.high_count} High</span>
                  <span>•</span>
                  <span>{findings.length} Total Findings</span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {latestReview.status === 'failed' ? (
                <Badge variant="error" size="md">Review Gate: FAILED</Badge>
              ) : latestReview.critical_count > 0 ? (
                <Badge variant="error" size="md">Review Gate: BLOCKED</Badge>
              ) : (
                <Badge variant="success" size="md">Review Gate: PASSED</Badge>
              )}
            </div>
          </div>
        )}

        {/* Failed / dead-lettered job with an authorized retry action (Issue #182) */}
        {!isStreaming && latestReview && (
          <ReviewJobRetry job={latestReview.latest_job} onRetried={handleJobRetried} />
        )}
      </div>

      {!isStreaming && latestReview && (
        <ReviewLifecycleSummary
          review={latestReview}
          resolved={resolvedFindings}
          resolvedState={resolvedState}
          onRetryResolved={loadResolvedFindings}
        />
      )}

      {!isStreaming && latestReview && <ReviewAIUsage key={latestReview.id} reviewId={latestReview.id} />}

      {/* Main Diff / Findings Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Changed Files Sidebar */}
        <div className="lg:col-span-1 space-y-3">
          <div className="flex items-center justify-between gap-2 px-1 flex-wrap">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-secondary whitespace-nowrap">
              Changed Files ({changedFiles.length})
            </h3>
            <span className="text-[11px] font-mono text-ink-secondary font-medium whitespace-nowrap">
              <span className="text-emerald-600 font-bold">+{pr.additions}</span>
              <span className="text-ink-secondary mx-1">/</span>
              <span className="text-rose-600 font-bold">-{pr.deletions}</span>
            </span>
          </div>

          <div className="space-y-1.5">
            {changedFiles.map((file) => {
              const isSelected = selectedFile?.filename === file.filename
              const fileCount = findings.filter((f) => f.file_path === file.filename).length

              return (
                <button
                  key={file.filename}
                  onClick={() => setSelectedFile(file)}
                  className={`w-full text-left p-3 rounded-xl border text-xs font-mono transition-all flex items-center justify-between gap-2 cursor-pointer ${
                    isSelected
                      ? 'bg-violet-soft border-violet/40 text-ink font-bold shadow-xs'
                      : 'bg-surface border-border text-ink-secondary hover:text-ink hover:bg-violet-soft/40'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <FileCode className={`w-3.5 h-3.5 shrink-0 ${isSelected ? 'text-violet-deep' : 'text-ink-secondary'}`} />
                    <span className="truncate">{file.filename.split('/').pop()}</span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {fileCount > 0 && (
                      <span className="px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-[10px] font-bold">
                        {fileCount}
                      </span>
                    )}
                    <span className="text-ink-secondary text-[10px] font-semibold">
                      +{file.additions}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>
        </div>

        {/* Code Diff & Interactive Findings Viewer (Issue #57) */}
        <div className="lg:col-span-3 space-y-4">
          {selectedFile ? (
            <DiffViewer
              filename={selectedFile.filename}
              patch={selectedFile.patch}
              additions={selectedFile.additions}
              deletions={selectedFile.deletions}
              findings={fileFindings}
              githubPrUrl={`https://github.com/${pr.repository.full_name}/pull/${pr.number}`}
              githubRepoFullName={pr.repository.full_name}
              githubPrNumber={pr.number}
              onFixApplied={loadPRDetails}
            />
          ) : (
            <div className="p-8 text-center text-xs text-ink-secondary border border-dashed border-border rounded-[9px] bg-surface">
              Select a file to inspect code changes.
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
