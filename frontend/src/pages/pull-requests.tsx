import React from 'react'
import { Link } from 'react-router-dom'
import {
  GitPullRequest,
  Search,
  Filter,
  ArrowRight,
  ShieldAlert,
  CheckCircle2,
  Clock,
  Sparkles,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { StatusBadge } from '@/components/shared/status-badge'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { Tabs } from '@/components/ui/tabs'
import { formatRelativeTime } from '@/lib/utils'
import { fixturePullRequests } from '@/fixtures'

export const PullRequestsPage: React.FC = () => {
  const [activeTab, setActiveTab] = React.useState('all')
  const [search, setSearch] = React.useState('')
  const [repoFilter, setRepoFilter] = React.useState('all')

  const tabs = [
    { id: 'all', label: 'All Pull Requests', count: fixturePullRequests.length },
    { id: 'open', label: 'Open', count: fixturePullRequests.filter((p) => p.state === 'open').length },
    { id: 'merged', label: 'Merged', count: fixturePullRequests.filter((p) => p.state === 'merged').length },
    { id: 'closed', label: 'Closed', count: fixturePullRequests.filter((p) => p.state === 'closed').length },
  ]

  const repoOptions = [
    { value: 'all', label: 'All Repositories' },
    { value: 'revora', label: 'vachan18/revora' },
    { value: 'api-gateway', label: 'vachan18/api-gateway' },
    { value: 'auth-service', label: 'vachan18/auth-service' },
  ]

  const filteredPRs = fixturePullRequests.filter((pr) => {
    const matchesTab = activeTab === 'all' || pr.state === activeTab
    const matchesSearch =
      pr.title.toLowerCase().includes(search.toLowerCase()) ||
      pr.author.toLowerCase().includes(search.toLowerCase()) ||
      pr.number.toString().includes(search)
    const matchesRepo = repoFilter === 'all' || pr.repository.name.includes(repoFilter)

    return matchesTab && matchesSearch && matchesRepo
  })

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Pull Request Explorer"
        description="Filter and inspect all incoming GitHub pull requests and automated AI review reports."
      />

      <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {/* Filters row */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-3 w-full sm:w-auto flex-1">
          <div className="w-full sm:w-72">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by title, #number, author..."
              leftIcon={<Search className="w-4 h-4 text-muted" />}
            />
          </div>
          <div className="w-48 hidden sm:block">
            <Select
              options={repoOptions}
              value={repoFilter}
              onChange={(e) => setRepoFilter(e.target.value)}
            />
          </div>
        </div>

        <div className="text-xs text-muted self-end sm:self-center">
          Showing <span className="text-white font-semibold">{filteredPRs.length}</span> PRs
        </div>
      </div>

      {/* PR Cards list */}
      <div className="space-y-3">
        {filteredPRs.map((pr) => {
          const latestRun = pr.review_runs[0]
          return (
            <Card
              key={pr.id}
              className="p-5 border-border/80 bg-surface/90 hover:border-purple-highlight/40 transition-colors"
            >
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-2 min-w-0">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="font-mono text-xs font-semibold text-purple-highlight">
                      #{pr.number}
                    </span>
                    <Link
                      to={`/pull-requests/${pr.id}`}
                      className="text-base font-semibold text-white hover:text-purple-highlight transition-colors"
                    >
                      {pr.title}
                    </Link>
                    <StatusBadge status={latestRun ? latestRun.status : pr.state} />
                  </div>

                  <div className="flex items-center gap-3 text-xs text-muted flex-wrap">
                    <span className="font-mono text-white/90">{pr.repository.full_name}</span>
                    <span>•</span>
                    <span>
                      <span className="font-mono bg-deep-navy px-1.5 py-0.5 rounded border border-border">
                        {pr.source_branch}
                      </span>{' '}
                      →{' '}
                      <span className="font-mono bg-deep-navy px-1.5 py-0.5 rounded border border-border">
                        {pr.target_branch}
                      </span>
                    </span>
                    <span>•</span>
                    <span>by @{pr.author}</span>
                    <span>•</span>
                    <span>{formatRelativeTime(pr.updated_at)}</span>
                  </div>

                  {pr.labels.length > 0 && (
                    <div className="flex items-center gap-1.5 pt-1">
                      {pr.labels.map((lbl) => (
                        <span
                          key={lbl}
                          className="text-[10px] px-2 py-0.5 rounded-full bg-deep-navy border border-border text-muted"
                        >
                          {lbl}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-4 self-end md:self-center shrink-0">
                  <div className="text-right text-xs">
                    <span className="text-success font-mono font-medium">+{pr.additions}</span>{' '}
                    <span className="text-error font-mono font-medium">-{pr.deletions}</span>
                    <span className="text-muted block text-[10px] mt-0.5">{pr.changed_files} files changed</span>
                  </div>

                  {latestRun && latestRun.critical_count > 0 && (
                    <SeverityIndicator severity="critical" />
                  )}

                  <Link to={`/pull-requests/${pr.id}`}>
                    <Button variant="primary" size="sm" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                      Details
                    </Button>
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

