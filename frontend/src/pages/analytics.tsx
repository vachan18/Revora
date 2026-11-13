import React from 'react'
import {
  BarChart3,
  TrendingUp,
  Activity,
  CheckCircle,
  FileCheck,
  Code,
  Zap,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { MetricCard } from '@/components/shared/metric-card'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { fixtureDashboardMetrics } from '@/fixtures'

export const AnalyticsPage: React.FC = () => {
  const metrics = fixtureDashboardMetrics

  const categories = [
    { label: 'Security Vulnerabilities', count: 8, color: 'bg-error', percent: 24 },
    { label: 'Bugs & Logic Flaws', count: 12, color: 'bg-warning', percent: 36 },
    { label: 'Performance Regressions', count: 5, color: 'bg-info', percent: 15 },
    { label: 'Architecture & Style', count: 6, color: 'bg-purple-highlight', percent: 18 },
    { label: 'Missing Documentation', count: 2, color: 'bg-muted', percent: 7 },
  ]

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <PageHeader
        title="Code Quality & Performance Analytics"
        description="Longitudinal metrics tracking review velocity, defect recurrence, and code health trends."
      />

      {/* Top Level Numbers */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Findings Resolved"
          value="184"
          icon={<CheckCircle className="w-4 h-4 text-success" />}
          trend="up"
          trendValue="+22 this sprint"
        />
        <MetricCard
          title="Median Turnaround"
          value="2.8m"
          icon={<Zap className="w-4 h-4 text-purple-highlight" />}
          description="From PR open to full review"
        />
        <MetricCard
          title="Codebase Test Coverage"
          value="87.4%"
          icon={<FileCheck className="w-4 h-4 text-info" />}
          trend="up"
          trendValue="+1.2%"
        />
        <MetricCard
          title="Hallucination Rate"
          value="< 0.8%"
          icon={<Activity className="w-4 h-4 text-success" />}
          description="Verified by author feedback"
        />
      </div>

      {/* Distribution Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5 border-border/80 bg-surface/90">
          <CardHeader className="p-0 pb-4">
            <CardTitle className="text-base">Findings by Category</CardTitle>
          </CardHeader>
          <CardContent className="p-0 space-y-4">
            {categories.map((cat) => (
              <div key={cat.label} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-white font-medium">{cat.label}</span>
                  <span className="text-muted font-mono">{cat.count} issues ({cat.percent}%)</span>
                </div>
                <div className="h-2 w-full rounded-full bg-deep-navy overflow-hidden">
                  <div
                    className={`h-full ${cat.color}`}
                    style={{ width: `${cat.percent}%` }}
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="p-5 border-border/80 bg-surface/90">
          <CardHeader className="p-0 pb-4">
            <CardTitle className="text-base">Review Velocity Over Time</CardTitle>
          </CardHeader>
          <CardContent className="p-0 flex flex-col justify-between h-56">
            <div className="grid grid-cols-7 gap-2 h-40 items-end pt-4">
              {[45, 60, 30, 85, 95, 70, 90].map((h, i) => (
                <div key={i} className="flex flex-col items-center gap-1.5 h-full justify-end">
                  <div
                    className="w-full bg-electric-violet/30 hover:bg-electric-violet transition-colors rounded-t-sm"
                    style={{ height: `${h}%` }}
                  />
                  <span className="text-[10px] text-muted font-mono">Day {i + 1}</span>
                </div>
              ))}
            </div>
            <p className="text-xs text-muted text-center pt-3 border-t border-border/60">
              PR reviews completed within target SLA: <span className="text-success font-semibold">98.2%</span>
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

