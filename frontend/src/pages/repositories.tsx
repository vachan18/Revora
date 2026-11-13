import React from 'react'
import {
  GitBranch,
  Plus,
  Search,
  ExternalLink,
  Shield,
  CheckCircle2,
  XCircle,
  Sliders,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Dialog } from '@/components/ui/dialog'
import { formatRelativeTime } from '@/lib/utils'
import { fixtureRepositories } from '@/fixtures'
import type { Repository } from '@/types'

export const RepositoriesPage: React.FC = () => {
  const [repositories, setRepositories] = React.useState<Repository[]>(fixtureRepositories)
  const [search, setSearch] = React.useState('')
  const [isConnectOpen, setIsConnectOpen] = React.useState(false)
  const [newRepoUrl, setNewRepoUrl] = React.useState('')

  const filteredRepos = repositories.filter(
    (repo) =>
      repo.full_name.toLowerCase().includes(search.toLowerCase()) ||
      (repo.description && repo.description.toLowerCase().includes(search.toLowerCase())) ||
      (repo.language && repo.language.toLowerCase().includes(search.toLowerCase()))
  )

  const handleToggleAutoReview = (id: string) => {
    setRepositories((prev) =>
      prev.map((r) => (r.id === id ? { ...r, auto_review: !r.auto_review } : r))
    )
  }

  const handleConnectRepo = (e: React.FormEvent) => {
    e.preventDefault()
    if (!newRepoUrl) return

    const name = newRepoUrl.split('/').pop() || 'new-repo'
    const newRepo: Repository = {
      id: `repo_${Date.now()}`,
      github_id: Math.floor(Math.random() * 1000000),
      owner: 'vachan18',
      name: name,
      full_name: `vachan18/${name}`,
      description: 'Connected via GitHub Integration',
      language: 'TypeScript',
      is_private: true,
      default_branch: 'main',
      installation_id: 998877,
      webhook_active: true,
      auto_review: true,
      review_config: {
        auto_review_enabled: true,
        review_on_open: true,
        review_on_update: false,
        min_file_changes: 1,
        excluded_paths: ['node_modules/'],
        severity_threshold: 'medium',
        ai_provider: 'gemini',
        ai_model: 'gemini-2.5-pro',
      },
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      last_activity_at: new Date().toISOString(),
    }

    setRepositories([newRepo, ...repositories])
    setNewRepoUrl('')
    setIsConnectOpen(false)
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Repository Management"
        description="Monitor monitored repositories, configure webhook triggers, and manage automated review rules."
      >
        <Button
          onClick={() => setIsConnectOpen(true)}
          variant="primary"
          size="sm"
          leftIcon={<Plus className="w-4 h-4" />}
        >
          Connect Repository
        </Button>
      </PageHeader>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="w-full sm:w-80">
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter repositories..."
            leftIcon={<Search className="w-4 h-4 text-muted" />}
          />
        </div>
        <div className="text-xs text-muted">
          Showing <span className="text-white font-semibold">{filteredRepos.length}</span> of{' '}
          {repositories.length} repositories
        </div>
      </div>

      {/* Repositories List */}
      <div className="grid grid-cols-1 gap-4">
        {filteredRepos.map((repo) => (
          <Card
            key={repo.id}
            className="p-5 border-border/80 bg-surface/90 hover:border-purple-highlight/30 transition-all"
          >
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-2 min-w-0">
                <div className="flex items-center gap-3 flex-wrap">
                  <h3 className="text-base font-semibold text-white flex items-center gap-2">
                    <GitBranch className="w-4 h-4 text-purple-highlight shrink-0" />
                    <span>{repo.full_name}</span>
                  </h3>
                  {repo.is_private && <Badge variant="outline">Private</Badge>}
                  {repo.language && <Badge variant="default">{repo.language}</Badge>}
                  {repo.webhook_active ? (
                    <Badge variant="success" className="gap-1">
                      <CheckCircle2 className="w-3 h-3" /> Webhook Active
                    </Badge>
                  ) : (
                    <Badge variant="error" className="gap-1">
                      <XCircle className="w-3 h-3" /> Webhook Offline
                    </Badge>
                  )}
                </div>

                {repo.description && (
                  <p className="text-xs text-muted line-clamp-1">{repo.description}</p>
                )}

                <div className="flex items-center gap-4 text-xs text-muted flex-wrap">
                  <span>Branch: <span className="font-mono text-white">{repo.default_branch}</span></span>
                  <span>•</span>
                  <span>AI: <span className="text-purple-highlight">{repo.review_config.ai_model}</span></span>
                  <span>•</span>
                  <span>
                    Last active: {repo.last_activity_at ? formatRelativeTime(repo.last_activity_at) : 'Never'}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-3 self-end md:self-center shrink-0">
                <Button
                  onClick={() => handleToggleAutoReview(repo.id)}
                  variant={repo.auto_review ? 'subtle' : 'secondary'}
                  size="sm"
                >
                  {repo.auto_review ? 'Auto-Review ON' : 'Auto-Review OFF'}
                </Button>
                <a
                  href={`https://github.com/${repo.full_name}`}
                  target="_blank"
                  rel="noreferrer"
                  className="p-2 rounded-lg text-muted hover:text-white bg-deep-navy border border-border transition-colors"
                  title="View on GitHub"
                >
                  <ExternalLink className="w-4 h-4" />
                </a>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Connect Modal */}
      <Dialog
        open={isConnectOpen}
        onClose={() => setIsConnectOpen(false)}
        title="Connect GitHub Repository"
        description="Select or enter the repository path you want REVORA to protect."
      >
        <form onSubmit={handleConnectRepo} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-muted mb-1.5">
              Repository Name or GitHub URL
            </label>
            <Input
              value={newRepoUrl}
              onChange={(e) => setNewRepoUrl(e.target.value)}
              placeholder="e.g. vachan18/my-awesome-service"
              required
            />
          </div>
          <div className="p-3 rounded-lg bg-deep-navy border border-border text-xs text-muted space-y-1">
            <p className="text-white font-medium">Automatic Webhook Configuration</p>
            <p>
              REVORA will install the PR webhook listener with HMAC-SHA256 signature verification upon connecting.
            </p>
          </div>
          <div className="flex items-center justify-end gap-3 pt-2">
            <Button type="button" onClick={() => setIsConnectOpen(false)} variant="ghost" size="sm">
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Confirm & Connect
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  )
}

