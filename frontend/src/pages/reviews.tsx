import React from 'react'
import { Link } from 'react-router-dom'
import {
  History,
  GitPullRequest,
  Clock,
  CheckCircle2,
  XCircle,
  ExternalLink,
  Search,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { StatusBadge } from '@/components/shared/status-badge'
import { formatRelativeTime } from '@/lib/utils'
import { fixtureReviewRuns, fixturePullRequests } from '@/fixtures'

export const ReviewsPage: React.FC = () => {
  const [search, setSearch] = React.useState('')
  const reviews = fixtureReviewRuns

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

      <div className="space-y-3">
        {reviews.map((run) => {
          const matchingPR = fixturePullRequests.find((p) => p.id === run.pull_request_id) || fixturePullRequests[0]

          return (
            <Card
              key={run.id}
              className="p-5 border-border/80 bg-surface/90 hover:border-purple-highlight/30 transition-all"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="font-mono text-xs font-semibold text-purple-highlight">
                      #{matchingPR.number}
                    </span>
                    <Link
                      to={`/pull-requests/${matchingPR.id}`}
                      className="text-sm font-semibold text-white hover:text-purple-highlight transition-colors"
                    >
                      {matchingPR.title}
                    </Link>
                    <StatusBadge status={run.status} />
                  </div>

                  <div className="flex items-center gap-3 text-xs text-muted flex-wrap">
                    <span>Model: <span className="text-white font-mono">{run.ai_model}</span></span>
                    <span>•</span>
                    <span>Duration: {(run.duration_ms || 1200) / 1000}s</span>
                    <span>•</span>
                    <span>{formatRelativeTime(run.started_at)}</span>
                  </div>

                  <div className="flex items-center gap-3 pt-1 text-xs">
                    <span className="text-error font-medium">{run.critical_count} critical</span>
                    <span>•</span>
                    <span className="text-warning font-medium">{run.high_count} high</span>
                    <span>•</span>
                    <span className="text-info font-medium">{run.medium_count} medium</span>
                    <span>•</span>
                    <span className="text-muted">{run.low_count} low</span>
                  </div>
                </div>

                <div className="self-end sm:self-center shrink-0">
                  <Link to={`/pull-requests/${matchingPR.id}`}>
                    <button className="text-xs text-purple-highlight hover:underline font-medium">
                      Inspect Report →
                    </button>
                  </Link>
                </div>
              </div>
            </Card>
          )
        })}
      </div>
    </div>
  )
}

