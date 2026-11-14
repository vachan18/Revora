import React from 'react'
import {
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
  Lock,
  Search,
  CheckCircle,
  XCircle,
  Cpu,
  FileCode,
  Check,
  Layers,
  HelpCircle,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { MetricCard } from '@/components/shared/metric-card'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { fixtureSecurityFindings } from '@/fixtures'
import { apiClient } from '@/services/api'
import type { SecurityFinding, FindingStatus } from '@/types'

export const SecurityPage: React.FC = () => {
  const [findings, setFindings] = React.useState<SecurityFinding[]>(fixtureSecurityFindings)
  const [search, setSearch] = React.useState('')
  const [severityFilter, setSeverityFilter] = React.useState<string>('all')
  const [statusFilter, setStatusFilter] = React.useState<string>('all')

  // Dismissal Dialog State
  const [dismissDialogOpen, setDismissDialogOpen] = React.useState(false)
  const [selectedFinding, setSelectedFinding] = React.useState<SecurityFinding | null>(null)
  const [dismissalReason, setDismissalReason] = React.useState('')

  React.useEffect(() => {
    const fetchFindings = async () => {
      try {
        const res = await apiClient.get<{ items: any[]; total: number }>('/findings?page=1&page_size=100')
        if (res && res.items && res.items.length > 0) {
          const mapped: SecurityFinding[] = res.items.map((item) => ({
            id: item.id,
            review_run_id: item.review_id || 'run_live',
            file_path: item.file_path,
            line_start: item.line_start,
            line_end: item.line_end,
            severity: item.severity,
            category: item.category,
            title: item.title,
            description: item.message,
            suggestion: item.remediation_snippet || 'Review and remediate according to security guidelines.',
            code_snippet: item.remediation_snippet || null,
            is_resolved: item.is_resolved || false,
            resolved_at: item.resolved_at || null,
            source: item.source || 'static',
            rule_id: item.rule_id,
            cwe_id: item.cwe_id || 'CWE-79',
            cve_id: null,
            owasp_category: item.owasp_category || 'A03:2021-Injection',
            remediation_effort: item.severity === 'critical' ? 'high' : 'medium',
            finding_status: item.finding_status || 'open',
            dismissal_reason: item.dismissal_reason,
            confidence: item.confidence_score || 0.9,
          }))
          setFindings(mapped)
        }
      } catch {
        // Fallback to fixtures if offline or unauthenticated
      }
    }
    fetchFindings()
  }, [])

  const handleConfirm = async (findingId: string) => {
    try {
      await apiClient.post(`/findings/${findingId}/confirm`)
    } catch {
      // Optimistic local state update
    }
    setFindings((prev) =>
      prev.map((f) => (f.id === findingId ? { ...f, finding_status: 'confirmed' as FindingStatus } : f))
    )
  }

  const handleOpenDismiss = (finding: SecurityFinding) => {
    setSelectedFinding(finding)
    setDismissalReason('')
    setDismissDialogOpen(true)
  }

  const handleDismissSubmit = async () => {
    if (!selectedFinding) return
    const reason = dismissalReason || 'Dismissed as false positive by security reviewer.'
    try {
      await apiClient.post(`/findings/${selectedFinding.id}/dismiss`, { dismissal_reason: reason })
    } catch {
      // Optimistic local state update
    }
    setFindings((prev) =>
      prev.map((f) =>
        f.id === selectedFinding.id
          ? {
              ...f,
              finding_status: 'dismissed_false_positive' as FindingStatus,
              dismissal_reason: reason,
            }
          : f
      )
    )
    setDismissDialogOpen(false)
    setSelectedFinding(null)
  }

  const filteredFindings = findings.filter((item) => {
    const matchesSearch =
      item.title.toLowerCase().includes(search.toLowerCase()) ||
      item.file_path.toLowerCase().includes(search.toLowerCase()) ||
      (item.cwe_id && item.cwe_id.toLowerCase().includes(search.toLowerCase())) ||
      (item.cve_id && item.cve_id.toLowerCase().includes(search.toLowerCase())) ||
      (item.source && item.source.toLowerCase().includes(search.toLowerCase()))

    const matchesSeverity = severityFilter === 'all' || item.severity === severityFilter
    const matchesStatus =
      statusFilter === 'all' ||
      (statusFilter === 'confirmed' && item.finding_status === 'confirmed') ||
      (statusFilter === 'open' && (item.finding_status === 'open' || !item.finding_status)) ||
      (statusFilter === 'dismissed' && item.finding_status === 'dismissed_false_positive')

    return matchesSearch && matchesSeverity && matchesStatus
  })

  const getSourceBadge = (source?: string, ruleId?: string | null) => {
    switch (source) {
      case 'bandit':
        return (
          <Badge variant="outline" className="border-purple-highlight/50 text-purple-highlight bg-purple-highlight/10 font-mono text-[10px]">
            Bandit {ruleId ? `(${ruleId})` : ''}
          </Badge>
        )
      case 'ruff':
        return (
          <Badge variant="outline" className="border-cyan-400/50 text-cyan-300 bg-cyan-400/10 font-mono text-[10px]">
            Ruff {ruleId ? `(${ruleId})` : ''}
          </Badge>
        )
      case 'eslint':
        return (
          <Badge variant="outline" className="border-yellow-400/50 text-yellow-300 bg-yellow-400/10 font-mono text-[10px]">
            ESLint {ruleId ? `(${ruleId})` : ''}
          </Badge>
        )
      case 'semgrep':
        return (
          <Badge variant="outline" className="border-emerald-400/50 text-emerald-300 bg-emerald-400/10 font-mono text-[10px]">
            Semgrep {ruleId ? `(${ruleId})` : ''}
          </Badge>
        )
      case 'secret_scanner':
        return (
          <Badge variant="outline" className="border-red-400/50 text-red-300 bg-red-400/10 font-mono text-[10px]">
            Secret Engine
          </Badge>
        )
      case 'dependency_scanner':
        return (
          <Badge variant="outline" className="border-orange-400/50 text-orange-300 bg-orange-400/10 font-mono text-[10px]">
            Dependency CVEs
          </Badge>
        )
      default:
        return (
          <Badge variant="secondary" className="font-mono text-[10px]">
            AI Review Engine
          </Badge>
        )
    }
  }

  const getStatusBadge = (status?: FindingStatus) => {
    switch (status) {
      case 'confirmed':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-success/20 text-success border border-success/30">
            <CheckCircle className="w-3 h-3" /> Confirmed
          </span>
        )
      case 'dismissed_false_positive':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-muted/20 text-muted border border-border">
            <XCircle className="w-3 h-3" /> Dismissed FP
          </span>
        )
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-warning/15 text-warning border border-warning/30">
            <HelpCircle className="w-3 h-3" /> Open Triage
          </span>
        )
    }
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Security & Static Intelligence Center"
        description="Deterministic AST scanning (Semgrep, Bandit, Ruff, ESLint) merged with AI threat telemetry, CWE/OWASP mappings, and false-positive dismissal."
      />

      {/* Static Scanner Engine Active Status Strip */}
      <div className="p-3.5 rounded-xl border border-border bg-deep-navy/80 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-2 text-white font-medium">
          <Cpu className="w-4 h-4 text-purple-highlight animate-pulse" />
          <span>Active Scanner Engines:</span>
        </div>
        <div className="flex items-center gap-2 flex-wrap text-[11px]">
          <span className="px-2 py-0.5 rounded bg-surface border border-purple-highlight/30 text-purple-highlight font-mono">
            Bandit (Python AST)
          </span>
          <span className="px-2 py-0.5 rounded bg-surface border border-cyan-400/30 text-cyan-300 font-mono">
            Ruff (Python Rules)
          </span>
          <span className="px-2 py-0.5 rounded bg-surface border border-yellow-400/30 text-yellow-300 font-mono">
            ESLint (JS/TS AST)
          </span>
          <span className="px-2 py-0.5 rounded bg-surface border border-emerald-400/30 text-emerald-300 font-mono">
            Semgrep (Polyglot)
          </span>
          <span className="px-2 py-0.5 rounded bg-surface border border-red-400/30 text-red-300 font-mono">
            Secret Scanner
          </span>
          <span className="px-2 py-0.5 rounded bg-surface border border-orange-400/30 text-orange-300 font-mono">
            Dependency CVEs
          </span>
        </div>
      </div>

      {/* Security Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Critical Vulnerabilities"
          value={findings.filter((f) => f.severity === 'critical' && f.finding_status !== 'dismissed_false_positive').length}
          icon={<ShieldAlert className="w-4 h-4 text-error" />}
          description="Blocking production merges"
          className="border-error/30"
        />
        <MetricCard
          title="High Severity Flaws"
          value={findings.filter((f) => f.severity === 'high' && f.finding_status !== 'dismissed_false_positive').length}
          icon={<AlertTriangle className="w-4 h-4 text-warning" />}
          description="Requires engineer triage"
        />
        <MetricCard
          title="False Positive Rate"
          value={`${findings.length > 0 ? Math.round((findings.filter((f) => f.finding_status === 'dismissed_false_positive').length / findings.length) * 100) : 0}%`}
          icon={<ShieldCheck className="w-4 h-4 text-success" />}
          description="Calibrated by Context Validator"
        />
        <MetricCard
          title="Avg Time to Remediation"
          value="42 min"
          icon={<Lock className="w-4 h-4 text-purple-highlight" />}
          description="Down 65% with hybrid fixes"
        />
      </div>

      {/* Search and Filters */}
      <div className="flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="w-full md:w-80">
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by scanner, CWE, flaw, or file..."
            leftIcon={<Search className="w-4 h-4 text-muted" />}
          />
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          {/* Status filters */}
          <div className="flex items-center gap-1 bg-surface p-1 rounded-lg border border-border">
            {['all', 'confirmed', 'open', 'dismissed'].map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`px-2.5 py-1 rounded text-xs font-medium capitalize transition-all ${
                  statusFilter === st
                    ? 'bg-electric-violet text-white shadow-xs'
                    : 'text-muted hover:text-white'
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          {/* Severity filters */}
          <div className="flex items-center gap-1 bg-surface p-1 rounded-lg border border-border">
            {['all', 'critical', 'high', 'medium'].map((sev) => (
              <button
                key={sev}
                onClick={() => setSeverityFilter(sev)}
                className={`px-2.5 py-1 rounded text-xs font-medium capitalize transition-all ${
                  severityFilter === sev
                    ? 'bg-white/10 text-white'
                    : 'text-muted hover:text-white'
                }`}
              >
                {sev}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Vulnerability Findings List */}
      <div className="space-y-4">
        {filteredFindings.length === 0 ? (
          <Card className="p-8 text-center text-muted border-dashed border-border">
            No security findings matching current filters.
          </Card>
        ) : (
          filteredFindings.map((finding) => (
            <Card
              key={finding.id}
              className={`p-5 border transition-all ${
                finding.finding_status === 'dismissed_false_positive'
                  ? 'border-border/50 bg-surface/50 opacity-70'
                  : finding.severity === 'critical'
                  ? 'border-error/40 bg-surface/90 shadow-sm'
                  : 'border-border/80 bg-surface/90'
              }`}
            >
              <div className="space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <SeverityIndicator severity={finding.severity} />
                    <h3 className={`text-base font-semibold ${
                      finding.finding_status === 'dismissed_false_positive' ? 'text-muted line-through' : 'text-white'
                    }`}>
                      {finding.title}
                    </h3>
                    {getSourceBadge(finding.source, finding.rule_id)}
                    {getStatusBadge(finding.finding_status)}
                    {finding.cwe_id && <Badge variant="outline">{finding.cwe_id}</Badge>}
                    {finding.owasp_category && (
                      <Badge variant="secondary">{finding.owasp_category}</Badge>
                    )}
                  </div>
                  <span className="text-xs font-mono text-muted flex items-center gap-1">
                    <FileCode className="w-3.5 h-3.5" />
                    {finding.file_path}:{finding.line_start}
                  </span>
                </div>

                <p className="text-xs text-muted leading-relaxed">{finding.description}</p>

                {finding.dismissal_reason && (
                  <div className="p-2.5 rounded bg-muted/10 border border-muted/20 text-xs text-muted flex items-center gap-2">
                    <span className="font-semibold text-white/80">Dismissal Justification:</span>
                    <span>{finding.dismissal_reason}</span>
                  </div>
                )}

                {finding.code_snippet && (
                  <div className="p-3 rounded-lg bg-deep-navy border border-border/80 font-mono text-xs text-white/90 overflow-x-auto">
                    <pre>{finding.code_snippet}</pre>
                  </div>
                )}

                {finding.suggestion && (
                  <div className="p-3 rounded-lg bg-deep-navy/80 border border-success/30 space-y-1">
                    <span className="text-[10px] font-semibold text-success uppercase tracking-wider block">
                      Remediation Recommendation:
                    </span>
                    <pre className="text-xs font-mono text-white/90 overflow-x-auto">
                      {finding.suggestion}
                    </pre>
                  </div>
                )}

                {/* Finding Action Controls */}
                <div className="pt-2 border-t border-border/50 flex items-center justify-between flex-wrap gap-2">
                  <div className="flex items-center gap-2 text-xs text-muted">
                    <span>Confidence: <strong className="text-white">{Math.round((finding.confidence || 0.85) * 100)}%</strong></span>
                    <span>•</span>
                    <span>Remediation Effort: <strong className="text-white capitalize">{finding.remediation_effort || 'medium'}</strong></span>
                  </div>

                  <div className="flex items-center gap-2">
                    {finding.finding_status !== 'confirmed' && (
                      <Button
                        variant="secondary"
                        size="sm"
                        leftIcon={<Check className="w-3.5 h-3.5 text-success" />}
                        onClick={() => handleConfirm(finding.id)}
                      >
                        Confirm Finding
                      </Button>
                    )}
                    {finding.finding_status !== 'dismissed_false_positive' && (
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-muted hover:text-error hover:bg-error/10 text-xs"
                        onClick={() => handleOpenDismiss(finding)}
                      >
                        Dismiss as False Positive
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            </Card>
          ))
        )}
      </div>

      {/* Dismissal Modal */}
      <Dialog
        open={dismissDialogOpen}
        onClose={() => setDismissDialogOpen(false)}
        title="Dismiss as False Positive"
        description="Provide a justification for dismissing this security finding. Dismissed findings do not block pull request merges."
      >
        <div className="space-y-4 pt-2">
          {selectedFinding && (
            <div className="p-3 rounded-lg bg-deep-navy border border-border text-xs space-y-1">
              <span className="font-semibold text-white block">{selectedFinding.title}</span>
              <span className="font-mono text-muted block">{selectedFinding.file_path}:{selectedFinding.line_start}</span>
            </div>
          )}

          <div className="space-y-2">
            <label className="text-xs font-medium text-white/90">Reason / Justification</label>
            <Input
              value={dismissalReason}
              onChange={(e) => setDismissalReason(e.target.value)}
              placeholder="e.g. Test fixture with mock data / sanitized by upstream middleware"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button variant="ghost" size="sm" onClick={() => setDismissDialogOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" size="sm" onClick={handleDismissSubmit}>
              Confirm Dismissal
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  )
}
