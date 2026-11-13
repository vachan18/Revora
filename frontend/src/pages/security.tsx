import React from 'react'
import {
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
  Lock,
  ExternalLink,
  Search,
  Filter,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { MetricCard } from '@/components/shared/metric-card'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { fixtureSecurityFindings } from '@/fixtures'

export const SecurityPage: React.FC = () => {
  const [search, setSearch] = React.useState('')
  const [severityFilter, setSeverityFilter] = React.useState<string>('all')

  const filteredFindings = fixtureSecurityFindings.filter((item) => {
    const matchesSearch =
      item.title.toLowerCase().includes(search.toLowerCase()) ||
      item.file_path.toLowerCase().includes(search.toLowerCase()) ||
      (item.cwe_id && item.cwe_id.toLowerCase().includes(search.toLowerCase())) ||
      (item.cve_id && item.cve_id.toLowerCase().includes(search.toLowerCase()))

    const matchesSeverity = severityFilter === 'all' || item.severity === severityFilter

    return matchesSearch && matchesSeverity
  })

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Security & Vulnerability Center"
        description="Active threat telemetry, CWE/CVE mappings, and automated security blockers identified in pull requests."
      />

      {/* Security Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Critical Vulnerabilities"
          value={fixtureSecurityFindings.filter((f) => f.severity === 'critical').length}
          icon={<ShieldAlert className="w-4 h-4 text-error" />}
          description="Blocking production merges"
          className="border-error/30"
        />
        <MetricCard
          title="High Severity Flaws"
          value={fixtureSecurityFindings.filter((f) => f.severity === 'high').length}
          icon={<AlertTriangle className="w-4 h-4 text-warning" />}
          description="Requires engineer triage"
        />
        <MetricCard
          title="OWASP Compliance"
          value="94%"
          icon={<ShieldCheck className="w-4 h-4 text-success" />}
          description="Across all scanned codebases"
        />
        <MetricCard
          title="Avg Time to Remediation"
          value="42 min"
          icon={<Lock className="w-4 h-4 text-purple-highlight" />}
          description="Down 65% with AI suggestions"
        />
      </div>

      {/* Search and Filters */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="w-full sm:w-80">
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by CWE, file, or flaw..."
            leftIcon={<Search className="w-4 h-4 text-muted" />}
          />
        </div>
        <div className="flex items-center gap-2">
          {['all', 'critical', 'high', 'medium'].map((sev) => (
            <button
              key={sev}
              onClick={() => setSeverityFilter(sev)}
              className={`px-3 py-1 rounded-lg text-xs font-medium capitalize border transition-all ${
                severityFilter === sev
                  ? 'bg-electric-violet/15 text-white border-electric-violet'
                  : 'bg-surface text-muted border-border hover:text-white'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
      </div>

      {/* Vulnerability Findings List */}
      <div className="space-y-4">
        {filteredFindings.map((finding) => (
          <Card
            key={finding.id}
            className={`p-5 border ${
              finding.severity === 'critical'
                ? 'border-error/40 bg-surface/90'
                : 'border-border/80 bg-surface/90'
            }`}
          >
            <div className="space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <SeverityIndicator severity={finding.severity} />
                  <h3 className="text-base font-semibold text-white">{finding.title}</h3>
                  {finding.cwe_id && <Badge variant="outline">{finding.cwe_id}</Badge>}
                  {finding.owasp_category && (
                    <Badge variant="secondary">{finding.owasp_category}</Badge>
                  )}
                </div>
                <span className="text-xs font-mono text-muted">
                  {finding.file_path}:{finding.line_start}
                </span>
              </div>

              <p className="text-xs text-muted leading-relaxed">{finding.description}</p>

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
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}

