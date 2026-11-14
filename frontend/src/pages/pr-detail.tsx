import React from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  GitPullRequest,
  GitBranch,
  ArrowLeft,
  CheckCircle2,
  AlertTriangle,
  Shield,
  FileCode,
  Sparkles,
  ExternalLink,
  ChevronRight,
  Send,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { StatusBadge } from '@/components/shared/status-badge'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { formatRelativeTime } from '@/lib/utils'
import {
  fixturePullRequests,
  fixtureChangedFiles,
  fixtureFindings,
} from '@/fixtures'
import { apiClient } from '@/services/api'
import type { Finding, ChangedFile, PullRequest } from '@/types'

export const PRDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const initialPR = fixturePullRequests.find((p) => p.id === id) || fixturePullRequests[0]
  const [pr, setPr] = React.useState<PullRequest>(initialPR)
  const changedFiles: ChangedFile[] = fixtureChangedFiles
  const [selectedFile, setSelectedFile] = React.useState<ChangedFile>(changedFiles[0])
  const [activeTab, setActiveTab] = React.useState<'diff' | 'findings' | 'summary'>('diff')

  React.useEffect(() => {
    if (!id || id.startsWith('pr_')) return
    const fetchPR = async () => {
      try {
        const data = await apiClient.get<any>(`/pull-requests/${id}`)
        if (data) {
          setPr({
            id: data.id,
            github_id: data.github_pr_id || 1000 + data.pr_number,
            repository_id: data.repository_id,
            repository: {
              id: data.repository_id,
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
                ai_provider: 'gemini',
                ai_model: 'gemini-1.5-pro',
              },
              created_at: data.created_at,
              updated_at: data.updated_at,
              last_activity_at: data.updated_at,
            },
            number: data.pr_number,
            title: data.title,
            description: null,
            state: data.state,
            author: data.author_login,
            author_avatar: `https://github.com/${data.author_login}.png`,
            source_branch: data.source_branch,
            target_branch: data.target_branch,
            changed_files: 3,
            additions: 45,
            deletions: 12,
            commits: 2,
            labels: ['reviewed'],
            review_runs: [],
            created_at: data.created_at,
            updated_at: data.updated_at,
            merged_at: data.state === 'merged' ? data.updated_at : null,
            closed_at: data.state === 'closed' ? data.updated_at : null,
          })
        }
      } catch {
        // Retain fallback if offline or fixture
      }
    }
    fetchPR()
  }, [id])

  const latestRun = pr.review_runs[0]
  const fileFindings = fixtureFindings.filter((f) => f.file_path === selectedFile?.filename)

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      {/* Breadcrumb & Navigation */}
      <div className="flex items-center gap-2 text-xs text-muted">
        <Link to="/pull-requests" className="hover:text-white flex items-center gap-1">
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Pull Requests
        </Link>
        <span>/</span>
        <span className="text-white font-mono">{pr.repository.full_name}</span>
        <span>/</span>
        <span className="text-purple-highlight font-mono">#{pr.number}</span>
      </div>

      {/* PR Header Card */}
      <div className="p-6 rounded-xl border border-border bg-surface/90 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-2">
            <div className="flex items-center gap-3 flex-wrap">
              <span className="text-base font-mono font-bold text-purple-highlight">
                #{pr.number}
              </span>
              <h1 className="text-xl font-bold text-white tracking-tight">{pr.title}</h1>
              <StatusBadge status={latestRun ? latestRun.status : pr.state} />
            </div>

            <div className="flex items-center gap-3 text-xs text-muted flex-wrap">
              <span>Author: <strong className="text-white">@{pr.author}</strong></span>
              <span>•</span>
              <span className="flex items-center gap-1">
                <GitBranch className="w-3.5 h-3.5 text-purple-highlight" />
                <span className="font-mono bg-deep-navy px-1.5 py-0.5 rounded border border-border">
                  {pr.source_branch}
                </span>{' '}
                into{' '}
                <span className="font-mono bg-deep-navy px-1.5 py-0.5 rounded border border-border">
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
            <Button variant="primary" size="sm" leftIcon={<Sparkles className="w-4 h-4" />}>
              Rerun AI Review
            </Button>
          </div>
        </div>

        {/* Review Gate Banner */}
        {latestRun && (
          <div className="p-4 rounded-lg bg-deep-navy border border-border/80 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-electric-violet/15 text-purple-highlight shrink-0">
                <Sparkles className="w-4 h-4" />
              </div>
              <div>
                <span className="font-semibold text-white">AI Review Status: </span>
                <span className="text-muted">
                  Analyzed by <span className="text-purple-highlight font-mono">{latestRun.ai_model}</span> in {(latestRun.duration_ms || 1200) / 1000}s
                </span>
                <div className="flex items-center gap-3 mt-1 text-[11px] text-muted">
                  <span className="text-error font-medium">{latestRun.critical_count} Critical</span>
                  <span>•</span>
                  <span className="text-warning font-medium">{latestRun.high_count} High</span>
                  <span>•</span>
                  <span className="text-info font-medium">{latestRun.medium_count} Medium</span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {latestRun.critical_count > 0 ? (
                <Badge variant="error" size="md">Review Gate: BLOCKED</Badge>
              ) : (
                <Badge variant="success" size="md">Review Gate: PASSED</Badge>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Main Diff / Findings Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Changed Files Sidebar */}
        <div className="lg:col-span-1 space-y-3">
          <div className="flex items-center justify-between px-1">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted">
              Changed Files ({changedFiles.length})
            </h3>
            <span className="text-[11px] font-mono text-muted">
              <span className="text-success">+{pr.additions}</span> / <span className="text-error">-{pr.deletions}</span>
            </span>
          </div>

          <div className="space-y-1.5">
            {changedFiles.map((file) => {
              const isSelected = selectedFile.filename === file.filename
              const findingsCount = fixtureFindings.filter((f) => f.file_path === file.filename).length

              return (
                <button
                  key={file.filename}
                  onClick={() => setSelectedFile(file)}
                  className={`w-full text-left p-3 rounded-lg border text-xs font-mono transition-all flex items-center justify-between gap-2 ${
                    isSelected
                      ? 'bg-electric-violet/15 border-electric-violet/40 text-white shadow-xs'
                      : 'bg-surface/80 border-border/80 text-muted hover:text-white hover:border-border'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <FileCode className="w-3.5 h-3.5 text-purple-highlight shrink-0" />
                    <span className="truncate">{file.filename.split('/').pop()}</span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {findingsCount > 0 && (
                      <span className="px-1.5 py-0.2 rounded-full bg-error/20 text-error text-[10px] font-bold">
                        {findingsCount}
                      </span>
                    )}
                    <span className="text-muted text-[10px]">
                      +{file.additions}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>
        </div>

        {/* Code Diff & Inline Findings Viewer (3 cols) */}
        <div className="lg:col-span-3 space-y-4">
          <Card className="border-border/80 bg-surface/95 overflow-hidden">
            <div className="p-3.5 bg-deep-navy border-b border-border flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2">
                <FileCode className="w-4 h-4 text-purple-highlight" />
                <span className="text-xs font-mono font-medium text-white">
                  {selectedFile.filename}
                </span>
                <span className="text-[11px] font-mono text-muted">
                  (<span className="text-success">+{selectedFile.additions}</span>, <span className="text-error">-{selectedFile.deletions}</span>)
                </span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <Badge variant="outline">Unified Diff</Badge>
              </div>
            </div>

            {/* Code Diff Display */}
            <div className="overflow-x-auto font-mono text-xs p-4 bg-midnight/90 divide-y divide-border/20 leading-relaxed">
              {selectedFile.patch ? (
                selectedFile.patch.split('\n').map((line, idx) => {
                  const isAdded = line.startsWith('+') && !line.startsWith('+++')
                  const isRemoved = line.startsWith('-') && !line.startsWith('---')
                  const isHeader = line.startsWith('@@')

                  return (
                    <div
                      key={idx}
                      className={`flex py-0.5 px-2 rounded-xs ${
                        isAdded
                          ? 'bg-success/15 text-green-300'
                          : isRemoved
                          ? 'bg-error/15 text-red-300'
                          : isHeader
                          ? 'bg-electric-violet/10 text-purple-highlight'
                          : 'text-muted/90'
                      }`}
                    >
                      <span className="w-8 shrink-0 text-muted/50 select-none text-right pr-3">
                        {idx + 1}
                      </span>
                      <span className="w-4 shrink-0 select-none font-bold">
                        {isAdded ? '+' : isRemoved ? '-' : ' '}
                      </span>
                      <span className="whitespace-pre">{line.replace(/^[+-]/, '')}</span>
                    </div>
                  )
                })
              ) : (
                <div className="p-8 text-center text-muted">Binary or empty file difference.</div>
              )}
            </div>
          </Card>

          {/* AI Inline Review Recommendations for this file */}
          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-purple-highlight" />
              <span>AI Inline Findings for this file ({fileFindings.length})</span>
            </h3>

            {fileFindings.length === 0 ? (
              <div className="p-6 rounded-xl border border-dashed border-border/80 text-center text-xs text-muted">
                No active issues identified in this file. Looking clean!
              </div>
            ) : (
              fileFindings.map((finding) => (
                <Card
                  key={finding.id}
                  className={`p-4 border ${
                    finding.severity === 'critical'
                      ? 'border-error/40 bg-error/5'
                      : finding.severity === 'high'
                      ? 'border-warning/40 bg-warning/5'
                      : 'border-border/80 bg-surface/90'
                  }`}
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between flex-wrap gap-2">
                      <div className="flex items-center gap-2 flex-wrap">
                        <SeverityIndicator severity={finding.severity} />
                        <span className="text-xs font-semibold text-white">{finding.title}</span>
                        {finding.source && (
                          <Badge variant="outline" className="font-mono text-[10px]">
                            {finding.source} {finding.rule_id ? `(${finding.rule_id})` : ''}
                          </Badge>
                        )}
                        {finding.finding_status && (
                          <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                            finding.finding_status === 'confirmed'
                              ? 'bg-success/20 text-success'
                              : finding.finding_status === 'dismissed_false_positive'
                              ? 'bg-muted/20 text-muted line-through'
                              : 'bg-warning/15 text-warning'
                          }`}>
                            {finding.finding_status}
                          </span>
                        )}
                      </div>
                      <span className="text-xs font-mono text-muted">
                        Line {finding.line_start}-{finding.line_end}
                      </span>
                    </div>

                    <p className="text-xs text-muted leading-relaxed">{finding.description}</p>

                    {finding.suggestion && (
                      <div className="p-3 rounded-lg bg-deep-navy border border-border space-y-1.5">
                        <span className="text-[10px] font-semibold text-purple-highlight uppercase tracking-wider block">
                          Suggested Remediation:
                        </span>
                        <pre className="text-xs font-mono text-white/90 overflow-x-auto">
                          {finding.suggestion}
                        </pre>
                      </div>
                    )}
                  </div>
                </Card>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

