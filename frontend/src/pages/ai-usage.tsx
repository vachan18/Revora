import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, CircleDollarSign, Gauge, Repeat, Timer, Wallet } from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { MetricCard } from '@/components/shared/metric-card'
import { EmptyState } from '@/components/shared/empty-state'
import { ErrorState } from '@/components/shared/error-state'
import { LoadingState } from '@/components/shared/loading-state'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { aiUsageApi, ApiClientError } from '@/services/api'
import {
  formatMs,
  formatRate,
  formatTokens,
  formatUsd,
  operationLabel,
  UNPRICED_LABEL,
} from '@/lib/ai-usage-format'
import type { AIBudgetLevel, AIBudgetStatus, AIModelQuality, AIReviewCost, AIUsageSummary } from '@/types'

const WINDOWS = [7, 30, 90] as const

interface UsageData {
  summary: AIUsageSummary
  reviews: AIReviewCost[]
  models: AIModelQuality[]
  budget: AIBudgetStatus
}

const BUDGET_BADGE: Record<AIBudgetLevel, { label: string; variant: 'success' | 'warning' | 'error' | 'secondary' }> = {
  ok: { label: 'Within budget', variant: 'success' },
  warning: { label: 'Approaching budget', variant: 'warning' },
  critical: { label: 'Over budget', variant: 'error' },
  disabled: { label: 'Budget alerts off', variant: 'secondary' },
  unconfigured: { label: 'No budget set', variant: 'secondary' },
}

const Unpriced: React.FC<{ value: number | null }> = ({ value }) =>
  value === null ? (
    <span title="No price is known for this model, so its cost is not estimated." className="text-ink-secondary">
      {UNPRICED_LABEL}
    </span>
  ) : (
    <>{formatUsd(value)}</>
  )

/**
 * Organization AI usage (Issue #117): estimated spend against the monthly budget, call
 * volume, latency, error and fallback rates, cost per model and per review, and
 * production finding quality next to the latest benchmark run. Admin only.
 */
export const AIUsagePage: React.FC = () => {
  const [days, setDays] = useState<number>(30)
  const [data, setData] = useState<UsageData | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const requestId = useRef(0)

  const load = useCallback(async (windowDays: number) => {
    const id = ++requestId.current
    setIsLoading(true)
    setErrorMessage(null)
    try {
      const [summary, reviews, models, budget] = await Promise.all([
        aiUsageApi.getSummary(windowDays),
        aiUsageApi.getTopReviews(windowDays, 10),
        aiUsageApi.getModels(windowDays),
        aiUsageApi.getBudget(),
      ])
      if (id !== requestId.current) return // a newer window was selected meanwhile
      if (!summary?.totals || !Array.isArray(reviews) || !Array.isArray(models?.models) || !budget?.level) {
        throw new Error('Unexpected AI usage response')
      }
      setData({ summary, reviews, models: models.models, budget })
    } catch (err) {
      if (id !== requestId.current) return
      setErrorMessage(err instanceof ApiClientError ? err.message : 'AI usage could not be loaded.')
    } finally {
      if (id === requestId.current) setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    void load(days)
  }, [days, load])

  const totals = data?.summary.totals
  const hasActivity = !!totals && totals.calls + totals.skipped_calls + totals.cache_hits > 0

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <PageHeader
          title="AI Usage & Cost"
          description="Estimated AI provider spend, latency, reliability and quality for your organization."
        />
        <div role="group" aria-label="Time window" className="inline-flex rounded-full border border-border bg-surface p-0.5">
          {WINDOWS.map((w) => (
            <button
              key={w}
              type="button"
              aria-pressed={days === w}
              onClick={() => setDays(w)}
              className={`px-3 py-1.5 text-xs font-semibold rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet ${
                days === w ? 'bg-violet-soft text-violet-deep dark:text-violet' : 'text-ink-secondary hover:text-ink'
              }`}
            >
              {w} days
            </button>
          ))}
        </div>
      </div>

      {isLoading && !data ? (
        <LoadingState variant="page" />
      ) : errorMessage ? (
        <ErrorState title="AI usage unavailable" message={errorMessage} onRetry={() => void load(days)} />
      ) : data && totals ? (
        <div className={isLoading ? 'opacity-60 transition-opacity' : undefined} aria-busy={isLoading}>
          <div className="space-y-6">
            <BudgetBanner budget={data.budget} />

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <MetricCard
                title="Estimated spend"
                value={formatUsd(totals.cost_usd)}
                icon={<CircleDollarSign className="w-4 h-4" />}
                description={
                  totals.unpriced_calls > 0
                    ? `Last ${data.summary.window_days} days · ${totals.unpriced_calls} unpriced call(s) not included`
                    : `Last ${data.summary.window_days} days · list-price estimate`
                }
              />
              <MetricCard
                title="AI calls"
                value={totals.calls.toLocaleString()}
                icon={<Gauge className="w-4 h-4" />}
                description={`${formatTokens(totals.input_tokens)} in · ${formatTokens(totals.output_tokens)} out tokens`}
              />
              <MetricCard
                title="p95 latency"
                value={formatMs(totals.p95_latency_ms)}
                icon={<Timer className="w-4 h-4" />}
                description={`p50 ${formatMs(totals.p50_latency_ms)} · avg ${formatMs(totals.avg_latency_ms)}`}
              />
              <MetricCard
                title="Error rate"
                value={formatRate(totals.error_rate)}
                icon={<Repeat className="w-4 h-4" />}
                description={`Fallback ${formatRate(totals.fallback_rate)} · ${totals.skipped_calls} skipped · ${totals.cache_hits} reused`}
              />
            </div>

            {!hasActivity ? (
              <EmptyState
                icon={<Gauge className="w-6 h-6" />}
                title="No AI calls in this window"
                description="Usage appears here once reviews, fix suggestions or test generation call an AI provider."
              />
            ) : (
              <>
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                  <DailyCostChart summary={data.summary} />
                  <Card className="p-6 border-border bg-surface shadow-card">
                    <CardHeader className="p-0 pb-4">
                      <CardTitle className="text-base font-bold text-ink">Spend by feature</CardTitle>
                    </CardHeader>
                    <CardContent className="p-0">
                      <ul className="space-y-2 text-xs">
                        {data.summary.by_operation.map((op) => (
                          <li key={op.operation} className="flex items-center justify-between gap-2">
                            <span className="text-ink font-semibold">{operationLabel(op.operation)}</span>
                            <span className="font-mono text-ink-secondary">
                              <Unpriced value={op.cost_usd} /> · {op.calls} calls
                            </span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  </Card>
                </div>

                <ModelTable summary={data.summary} quality={data.models} />
                <TopReviews reviews={data.reviews} />
              </>
            )}
          </div>
        </div>
      ) : null}
    </div>
  )
}

const BudgetBanner: React.FC<{ budget: AIBudgetStatus }> = ({ budget }) => {
  const badge = BUDGET_BADGE[budget.level]
  const pct = budget.utilization_pct ?? 0
  const barColor =
    budget.level === 'critical' ? 'bg-rose-500' : budget.level === 'warning' ? 'bg-amber-500' : 'bg-emerald-500'
  return (
    <Card className="p-5 border-border bg-surface shadow-card" data-testid="ai-budget-banner">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Wallet className="w-4 h-4 text-violet-deep dark:text-violet" aria-hidden="true" />
          <span className="text-sm font-bold text-ink">This month</span>
          <Badge variant={badge.variant}>{badge.label}</Badge>
        </div>
        <span className="text-sm font-mono text-ink">
          {formatUsd(budget.spend_usd)}
          {budget.budget && <span className="text-ink-secondary"> of {formatUsd(budget.budget.monthly_budget_usd)}</span>}
        </span>
      </div>
      {budget.budget && budget.level !== 'disabled' && (
        <div
          className="mt-3 h-2.5 w-full rounded-full bg-canvas border border-border/80 overflow-hidden"
          role="progressbar"
          aria-label="Monthly AI budget used"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.min(Math.round(pct), 100)}
          aria-valuetext={`${pct.toFixed(0)}% of monthly budget`}
        >
          <div className={`h-full ${barColor} rounded-full`} style={{ width: `${Math.min(pct, 100)}%` }} />
        </div>
      )}
      <p className="mt-2 text-xs text-ink-secondary">
        {budget.budget
          ? `Alerts at ${budget.budget.warning_threshold_pct}% and ${budget.budget.critical_threshold_pct}%. Budgets never block reviews.`
          : 'Set a monthly budget in AI Settings to get alerts before spend gets out of hand.'}
        {budget.unpriced_calls > 0 && (
          <span className="inline-flex items-center gap-1 ml-1 text-amber-700 dark:text-amber-300">
            <AlertTriangle className="w-3 h-3" aria-hidden="true" />
            {budget.unpriced_calls} call(s) this month used unpriced models and are not counted.
          </span>
        )}
      </p>
    </Card>
  )
}

const DailyCostChart: React.FC<{ summary: AIUsageSummary }> = ({ summary }) => {
  const anyPriced = summary.daily.some((d) => d.cost_usd !== null)
  const value = (d: AIUsageSummary['daily'][number]) => (anyPriced ? d.cost_usd ?? 0 : d.calls)
  const max = Math.max(...summary.daily.map(value), 0)
  return (
    <Card className="p-6 border-border bg-surface shadow-card lg:col-span-2">
      <CardHeader className="p-0 pb-4">
        <CardTitle className="text-base font-bold text-ink">{anyPriced ? 'Daily estimated spend' : 'Daily AI calls'}</CardTitle>
      </CardHeader>
      <CardContent className="p-0">
        <ul className="flex items-end gap-1 h-40" aria-label={anyPriced ? 'Daily estimated spend' : 'Daily AI calls'}>
          {summary.daily.map((d) => {
            const label = `${d.date}: ${formatUsd(d.cost_usd)}, ${d.calls} calls`
            return (
              <li key={d.date} className="flex-1 h-full flex items-end" aria-label={label} title={label}>
                <div
                  className="w-full bg-violet-soft hover:bg-violet-deep dark:hover:bg-violet transition-colors rounded-t-sm"
                  style={{ height: `${max > 0 ? Math.max((value(d) / max) * 100, value(d) > 0 ? 3 : 0) : 0}%` }}
                />
              </li>
            )
          })}
        </ul>
        <div className="mt-2 flex justify-between text-[10px] text-ink-secondary font-mono">
          <span>{summary.daily[0]?.date}</span>
          <span>{summary.daily[summary.daily.length - 1]?.date}</span>
        </div>
      </CardContent>
    </Card>
  )
}

const ModelTable: React.FC<{ summary: AIUsageSummary; quality: AIModelQuality[] }> = ({ summary, quality }) => {
  const qualityByKey = new Map(quality.map((q) => [`${q.provider}/${q.model}`, q]))
  const keys = Array.from(
    new Set([...summary.by_model.map((m) => `${m.provider}/${m.model}`), ...quality.map((q) => `${q.provider}/${q.model}`)])
  )
  const usageByKey = new Map(summary.by_model.map((m) => [`${m.provider}/${m.model}`, m]))
  return (
    <Card className="p-6 border-border bg-surface shadow-card">
      <CardHeader className="p-0 pb-4">
        <CardTitle className="text-base font-bold text-ink">Providers & models</CardTitle>
        <p className="text-xs text-ink-secondary">
          Production false-positive rate comes from findings your reviewers dismissed. Benchmark scores come from the
          latest run on the built-in evaluation set.
        </p>
      </CardHeader>
      <CardContent className="p-0 overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Model</TableHead>
              <TableHead className="text-right">Calls</TableHead>
              <TableHead className="text-right">Spend</TableHead>
              <TableHead className="text-right">Per review</TableHead>
              <TableHead className="text-right">p95</TableHead>
              <TableHead className="text-right">Errors</TableHead>
              <TableHead className="text-right">Prod. FP rate</TableHead>
              <TableHead className="text-right">Benchmark F1</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {keys.map((key) => {
              const usage = usageByKey.get(key)
              const q = qualityByKey.get(key)
              const [provider, ...rest] = key.split('/')
              return (
                <TableRow key={key}>
                  <TableCell>
                    <span className="font-semibold text-ink">{rest.join('/')}</span>
                    <span className="block text-[11px] text-ink-secondary">{provider}</span>
                  </TableCell>
                  <TableCell className="text-right font-mono">{usage?.calls ?? 0}</TableCell>
                  <TableCell className="text-right font-mono">
                    <Unpriced value={usage ? usage.cost_usd : null} />
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    <Unpriced value={q?.avg_cost_per_review_usd ?? null} />
                  </TableCell>
                  <TableCell className="text-right font-mono">{formatMs(usage?.p95_latency_ms)}</TableCell>
                  <TableCell className="text-right font-mono">{formatRate(usage?.error_rate)}</TableCell>
                  <TableCell className="text-right font-mono">
                    {formatRate(q?.false_positive_rate)}
                    {q && q.findings > 0 && (
                      <span className="block text-[11px] text-ink-secondary">{q.findings} findings</span>
                    )}
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {q?.benchmark ? (
                      <>
                        {q.benchmark.f1_score.toFixed(2)}
                        <span className="block text-[11px] text-ink-secondary">
                          {q.benchmark.passed_gates ? 'gates passed' : 'gates failed'} · {q.benchmark.dataset_version}
                        </span>
                      </>
                    ) : (
                      <span className="text-ink-secondary" title="No persisted benchmark run for this model.">
                        {UNPRICED_LABEL}
                      </span>
                    )}
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}

const TopReviews: React.FC<{ reviews: AIReviewCost[] }> = ({ reviews }) => (
  <Card className="p-6 border-border bg-surface shadow-card">
    <CardHeader className="p-0 pb-4">
      <CardTitle className="text-base font-bold text-ink">Most expensive reviews</CardTitle>
    </CardHeader>
    <CardContent className="p-0 overflow-x-auto">
      {reviews.length === 0 ? (
        <p className="text-xs text-ink-secondary">No review AI calls in this window.</p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Pull request</TableHead>
              <TableHead className="text-right">Calls</TableHead>
              <TableHead className="text-right">Spend</TableHead>
              <TableHead className="text-right">AI time</TableHead>
              <TableHead className="text-right">Failed / fallback</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {reviews.map((r) => (
              <TableRow key={r.review_id}>
                <TableCell>
                  {r.pull_request_id ? (
                    <Link
                      to={`/pull-requests/${r.pull_request_id}`}
                      className="font-semibold text-violet-deep dark:text-violet hover:underline"
                    >
                      #{r.pr_number} {r.pr_title}
                    </Link>
                  ) : (
                    <span className="text-ink-secondary">Review {r.review_id.slice(0, 8)}</span>
                  )}
                  {r.repository_name && <span className="block text-[11px] text-ink-secondary">{r.repository_name}</span>}
                </TableCell>
                <TableCell className="text-right font-mono">{r.calls}</TableCell>
                <TableCell className="text-right font-mono">
                  <Unpriced value={r.cost_usd} />
                </TableCell>
                <TableCell className="text-right font-mono">{formatMs(r.total_latency_ms)}</TableCell>
                <TableCell className="text-right font-mono">
                  {r.failed_calls} / {r.fallback_calls}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </CardContent>
  </Card>
)
