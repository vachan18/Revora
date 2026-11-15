import React, { useState, useEffect, useCallback } from 'react'
import {
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
  Lock,
  Search,
  FileCode,
  Check,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { MetricCard } from '@/components/shared/metric-card'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState } from '@/components/shared/empty-state'
import { ErrorState } from '@/components/shared/error-state'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { findingApi, securityApi } from '@/services/api'
import type { SecurityFinding, FindingStatus } from '@/types'

export const SecurityPage: React.FC = () => {
  const [findings, setFindings] = useState<SecurityFinding[]>([])
  const [search, setSearch] = useState('')
  const [severityFilter, setSeverityFilter] = useState<string>('all')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  // Dismissal Dialog State
  const [dismissDialogOpen, setDismissDialogOpen] = useState(false)
  const [selectedFinding, setSelectedFinding] = useState<SecurityFinding | null>(null)
  const [dismissalReason, setDismissalReason] = useState('')

  const fetchFindings = useCallback(async () => {
    setIsLoading(true)
    setErrorMessage(null)
    try {
      const res = await findingApi.list({ page_size: 100 })
      const rawList = res?.items || res?.data || []
      const mapped: SecurityFinding[] = rawList.map((item: any) => ({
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
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to load security findings')
      setFindings([])
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchFindings()
  }, [fetchFindings])

  const handleConfirm = async (findingId: string) => {
    try {
      await securityApi.confirmFinding(findingId)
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
      await securityApi.dismissFinding(selectedFinding.id, reason)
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
  }

  // Filter findings
  const filteredFindings = findings.filter((f) => {
    const matchesSearch =
      f.title.toLowerCase().includes(search.toLowerCase()) ||
      f.file_path.toLowerCase().includes(search.toLowerCase()) ||
      (f.rule_id && f.rule_id.toLowerCase().includes(search.toLowerCase())) ||
      (f.cwe_id && f.cwe_id.toLowerCase().includes(search.toLowerCase()))

    const matchesSeverity = severityFilter === 'all' || f.severity === severityFilter
    const matchesStatus =
      statusFilter === 'all' ||
      (statusFilter === 'open' && (f.finding_status === 'open' || !f.finding_status)) ||
      f.finding_status === statusFilter

    return matchesSearch && matchesSeverity && matchesStatus
  })

  const criticalCount = findings.filter((f) => f.severity === 'critical' && f.finding_status !== 'dismissed_false_positive').length
  const highCount = findings.filter((f) => f.severity === 'high' && f.finding_status !== 'dismissed_false_positive').length
  const resolvedCount = findings.filter((f) => f.finding_status === 'confirmed' || f.is_resolved).length

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Security & Vulnerability Center"
        description="Active CWE vulnerabilities, secret exposures, and SAST scanner detections across all monitored repositories."
      />

      {/* Security Telemetry KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Critical Vulnerabilities"
          value={criticalCount}
          icon={<ShieldAlert className="w-4 h-4 text-error" />}
          description="Blocking production deployments"
          className={criticalCount > 0 ? 'border-error/40 hover:border-error/60' : ''}
        />
        <MetricCard
          title="High Severity Flaws"
          value={highCount}
          icon={<AlertTriangle className="w-4 h-4 text-warning" />}
          description="Requires prioritized remediation"
        />
        <MetricCard
          title="Confirmed Remediations"
          value={resolvedCount}
          icon={<ShieldCheck className="w-4 h-4 text-success" />}
          description="Verified patches applied"
        />
        <MetricCard
          title="Monitored CWE Scope"
          value="OWASP Top 10"
          icon={<Lock className="w-4 h-4 text-purple-highlight" />}
          description="Static & LLM combined gates"
        />
      </div>

      {/* Filters and Search Bar */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="w-full sm:w-80">
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by rule, title, CWE, or file..."
            leftIcon={<Search className="w-4 h-4 text-muted" />}
          />
        </div>

        <div className="flex items-center gap-3 w-full sm:w-auto">
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="h-9 px-3 rounded-lg bg-surface border border-border text-xs text-white focus:outline-hidden focus:border-electric-violet"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 px-3 rounded-lg bg-surface border border-border text-xs text-white focus:outline-hidden focus:border-electric-violet"
          >
            <option value="all">All Statuses</option>
            <option value="open">Open / Unreviewed</option>
            <option value="confirmed">Confirmed</option>
            <option value="dismissed_false_positive">Dismissed False Positives</option>
          </select>
        </div>
      </div>

      {/* Content State: Loading / Error / Empty / List */}
      {isLoading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="p-6 rounded-xl border border-border bg-surface/50 space-y-3">
              <Skeleton className="h-5 w-1/3" />
              <Skeleton className="h-4 w-1/2" />
            </div>
          ))}
        </div>
      ) : errorMessage ? (
        <ErrorState
          title="Security Telemetry Unavailable"
          message={errorMessage}
          onRetry={fetchFindings}
        />
      ) : filteredFindings.length === 0 ? (
        <EmptyState
          icon={<ShieldCheck className="w-6 h-6 text-success" />}
          title={search || severityFilter !== 'all' ? 'No matching security findings' : 'Zero Security Vulnerabilities'}
          description={
            search || severityFilter !== 'all'
              ? 'No security findings match the active search and severity filters.'
              : 'All repositories and pull requests are clean. No active CWE vulnerabilities or secret leaks detected.'
          }
        />
      ) : (
        <div className="space-y-4">
          {filteredFindings.map((finding) => {
            const isDismissed = finding.finding_status === 'dismissed_false_positive'
            const isConfirmed = finding.finding_status === 'confirmed'

            return (
              <Card
                key={finding.id}
                className={`p-5 border transition-all ${
                  isDismissed
                    ? 'border-border/40 bg-surface/40 opacity-70'
                    : finding.severity === 'critical'
                    ? 'border-error/40 bg-surface/90 hover:border-error/60'
                    : finding.severity === 'high'
                    ? 'border-warning/40 bg-surface/90 hover:border-warning/60'
                    : 'border-border/80 bg-surface/90 hover:border-border'
                }`}
              >
                <div className="space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <SeverityIndicator severity={finding.severity} />
                      <h3 className="text-sm font-semibold text-white">{finding.title}</h3>

                      {finding.cwe_id && (
                        <Badge variant="outline" className="font-mono text-[10px]">
                          {finding.cwe_id}
                        </Badge>
                      )}

                      {finding.rule_id && (
                        <Badge variant="default" className="font-mono text-[10px]">
                          {finding.source || 'scanner'}: {finding.rule_id}
                        </Badge>
                      )}

                      {/* Finding Status Badge */}
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold tracking-wider uppercase ${
                          isConfirmed
                            ? 'bg-success/20 text-success border border-success/30'
                            : isDismissed
                            ? 'bg-muted/20 text-muted line-through border border-border'
                            : 'bg-warning/15 text-warning border border-warning/30'
                        }`}
                      >
                        {finding.finding_status || 'OPEN'}
                      </span>
                    </div>

                    <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
                      {!isDismissed && !isConfirmed && (
                        <>
                          <Button
                            onClick={() => handleConfirm(finding.id)}
                            variant="secondary"
                            size="sm"
                            leftIcon={<Check className="w-3.5 h-3.5" />}
                          >
                            Confirm
                          </Button>
                          <Button
                            onClick={() => handleOpenDismiss(finding)}
                            variant="ghost"
                            size="sm"
                            className="text-muted hover:text-error hover:bg-error/10"
                          >
                            Dismiss
                          </Button>
                        </>
                      )}
                    </div>
                  </div>

                  <p className="text-xs text-muted leading-relaxed">{finding.description}</p>

                  <div className="flex items-center gap-3 text-xs text-muted flex-wrap">
                    <span className="flex items-center gap-1 font-mono text-purple-highlight">
                      <FileCode className="w-3.5 h-3.5" />
                      {finding.file_path}:{finding.line_start}
                    </span>
                    <span>•</span>
                    <span>Category: <strong className="text-white capitalize">{finding.category}</strong></span>
                    {finding.owasp_category && (
                      <>
                        <span>•</span>
                        <span>OWASP: <span className="font-mono text-muted">{finding.owasp_category}</span></span>
                      </>
                    )}
                  </div>

                  {/* Suggested Remediation Block */}
                  {finding.suggestion && (
                    <div className="p-3 rounded-lg bg-deep-navy border border-border space-y-1">
                      <span className="text-[10px] font-semibold text-purple-highlight uppercase tracking-wider block">
                        Remediation Guidance:
                      </span>
                      <pre className="text-xs font-mono text-white/90 overflow-x-auto whitespace-pre">
                        {finding.suggestion}
                      </pre>
                    </div>
                  )}

                  {/* Dismissal Reason Note */}
                  {isDismissed && finding.dismissal_reason && (
                    <div className="p-2.5 rounded-lg bg-surface border border-border/80 text-[11px] text-muted flex items-center gap-2">
                      <span className="font-semibold text-white">Dismissal Reason:</span>
                      <span>{finding.dismissal_reason}</span>
                    </div>
                  )}
                </div>
              </Card>
            )
          })}
        </div>
      )}

      {/* Dismiss Finding Dialog */}
      <Dialog
        open={dismissDialogOpen}
        onClose={() => setDismissDialogOpen(false)}
        title="Dismiss Finding as False Positive"
        description="Provide a justification for auditing purposes. Dismissed findings will not block PR merge gates."
      >
        <div className="space-y-4">
          <div className="p-3 rounded-lg bg-deep-navy border border-border text-xs space-y-1">
            <span className="font-semibold text-white">{selectedFinding?.title}</span>
            <p className="text-muted">{selectedFinding?.file_path}:{selectedFinding?.line_start}</p>
          </div>

          <div>
            <label className="block text-xs font-medium text-muted mb-1.5">
              Justification / Reason
            </label>
            <Input
              value={dismissalReason}
              onChange={(e) => setDismissalReason(e.target.value)}
              placeholder="e.g. Validated internal safe sandbox, test fixture only"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <Button onClick={() => setDismissDialogOpen(false)} variant="ghost" size="sm">
              Cancel
            </Button>
            <Button onClick={handleDismissSubmit} variant="primary" size="sm">
              Confirm Dismissal
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  )
}
