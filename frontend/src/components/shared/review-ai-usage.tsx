import React, { useCallback, useEffect, useState } from 'react'
import { Cpu, Loader2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { aiUsageApi } from '@/services/api'
import { formatMs, formatTokens, formatUsd, outcomeLabel, UNPRICED_LABEL } from '@/lib/ai-usage-format'
import type { AICallEvent, ReviewAIUsage as ReviewAIUsageData } from '@/types'

const Stat: React.FC<{ label: string; value: string; title?: string }> = ({ label, value, title }) => (
  <div className="flex flex-col items-start min-w-[72px]" title={title}>
    <dt className="text-[10px] uppercase tracking-wider text-ink-secondary font-semibold">{label}</dt>
    <dd className="text-base font-bold font-mono text-ink">{value}</dd>
  </div>
)

function outcomeVariant(call: AICallEvent): 'success' | 'error' | 'secondary' | 'info' {
  if (call.outcome === 'success') return 'success'
  if (call.outcome === 'error') return 'error'
  if (call.outcome === 'cache_hit') return 'info'
  return 'secondary'
}

/**
 * AI cost and latency of one review (Issue #117): every provider attempt, including
 * failed, skipped (failover) and reused ones. Visible to anyone who can see the PR.
 * Renders nothing for reviews with no recorded AI calls (e.g. static-only or older reviews).
 */
export const ReviewAIUsage: React.FC<{ reviewId: string }> = ({ reviewId }) => {
  const [usage, setUsage] = useState<ReviewAIUsageData | null>(null)
  const [state, setState] = useState<'loading' | 'error' | 'loaded'>('loading')

  const load = useCallback(async () => {
    setState('loading')
    try {
      const result = await aiUsageApi.getReviewUsage(reviewId)
      // An unexpected payload must not crash the PR page; treat it as "no AI usage".
      setUsage(result && Array.isArray(result.calls) && result.totals ? result : null)
      setState('loaded')
    } catch {
      setState('error')
    }
  }, [reviewId])

  useEffect(() => {
    void load()
  }, [load])

  if (state === 'loaded' && (!usage || usage.calls.length === 0)) return null

  const totals = usage?.totals
  // Exact when every attempt is listed; otherwise unknown rather than an under-count.
  const aiTimeMs = usage && !usage.truncated ? usage.calls.reduce((sum, c) => sum + c.latency_ms, 0) : null

  return (
    <section
      aria-labelledby="review-ai-usage-heading"
      className="p-4 rounded-[9px] bg-surface-elevated border border-border space-y-3 text-xs"
      data-testid="review-ai-usage"
    >
      <div className="flex items-center gap-2">
        <Cpu className="w-3.5 h-3.5 text-violet-deep dark:text-violet" aria-hidden="true" />
        <h2 id="review-ai-usage-heading" className="font-bold text-ink text-sm">
          AI cost & latency
        </h2>
      </div>

      {state === 'loading' && (
        <p className="flex items-center gap-1.5 text-ink-secondary">
          <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" /> Loading AI usage…
        </p>
      )}

      {state === 'error' && (
        <div className="flex items-center justify-between gap-2 text-rose-700 dark:text-rose-300">
          <span>AI usage for this review could not be loaded.</span>
          <Button type="button" variant="secondary" size="sm" onClick={() => void load()}>
            Retry
          </Button>
        </div>
      )}

      {state === 'loaded' && totals && usage && (
        <>
          <dl className="flex flex-wrap gap-x-6 gap-y-2">
            <Stat
              label="Est. cost"
              value={formatUsd(totals.cost_usd)}
              title={totals.cost_usd === null ? 'No price is known for the model(s) used.' : 'List-price estimate'}
            />
            <Stat label="Calls" value={String(totals.calls)} />
            <Stat label="Tokens" value={`${formatTokens(totals.input_tokens)} / ${formatTokens(totals.output_tokens)}`} />
            <Stat label="AI time" value={formatMs(aiTimeMs)} title="Sum of provider call latencies" />
            <Stat label="Failed" value={String(totals.failed_calls)} />
            <Stat label="Fallback" value={String(totals.fallback_calls)} />
          </dl>
          {totals.unpriced_calls > 0 && (
            <p className="text-amber-700 dark:text-amber-300">
              {totals.unpriced_calls} call(s) used a model without a known price and are not included in the cost.
            </p>
          )}
          <details>
            <summary className="cursor-pointer text-ink-secondary hover:text-ink font-semibold">
              {usage.calls.length} provider attempt(s)
            </summary>
            <ul className="mt-2 space-y-1.5">
              {usage.calls.map((call) => (
                <li key={call.id} className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <Badge variant={outcomeVariant(call)}>{outcomeLabel(call.outcome)}</Badge>
                  <span className="font-mono text-ink">
                    {call.provider}/{call.model}
                  </span>
                  {call.is_fallback && <Badge variant="warning">Fallback</Badge>}
                  {call.error_category && (
                    <span className="text-ink-secondary">
                      {call.error_category.replace('_', ' ')}
                      {call.http_status ? ` (HTTP ${call.http_status})` : ''}
                    </span>
                  )}
                  <span className="text-ink-secondary font-mono">
                    {formatMs(call.latency_ms)} · {call.cost_usd === null ? UNPRICED_LABEL : formatUsd(call.cost_usd)}
                    {call.job_attempt && call.job_attempt > 1 ? ` · attempt ${call.job_attempt}` : ''}
                  </span>
                </li>
              ))}
            </ul>
            {usage.truncated && <p className="mt-2 text-ink-secondary">Showing the first {usage.calls.length} attempts.</p>}
          </details>
        </>
      )}
    </section>
  )
}
