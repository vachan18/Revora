import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, Check, Wallet } from 'lucide-react'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { aiUsageApi, ApiClientError } from '@/services/api'
import { formatUsd } from '@/lib/ai-usage-format'
import { DEFAULT_BUDGET_FORM, validateBudgetForm, type BudgetFormState } from '@/lib/ai-budget'
import type { AIBudgetStatus } from '@/types'

function formFromStatus(status: AIBudgetStatus): BudgetFormState {
  if (!status.budget) return DEFAULT_BUDGET_FORM
  return {
    amount: String(status.budget.monthly_budget_usd),
    warning: String(status.budget.warning_threshold_pct),
    critical: String(status.budget.critical_threshold_pct),
    enabled: status.budget.enabled,
  }
}

/**
 * Monthly AI spend budget (Issue #117). Alert-only: org admins are notified at the
 * warning and critical thresholds; reviews are never blocked.
 */
export const AIBudgetCard: React.FC = () => {
  const [status, setStatus] = useState<AIBudgetStatus | null>(null)
  const [form, setForm] = useState<BudgetFormState>(DEFAULT_BUDGET_FORM)
  const [loadState, setLoadState] = useState<'loading' | 'error' | 'loaded'>('loading')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<{ kind: 'success' | 'error'; text: string } | null>(null)

  const load = useCallback(async () => {
    setLoadState('loading')
    try {
      const result = await aiUsageApi.getBudget()
      setStatus(result)
      setForm(formFromStatus(result))
      setLoadState('loaded')
    } catch {
      setLoadState('error')
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    const problem = validateBudgetForm(form)
    if (problem) {
      setMessage({ kind: 'error', text: problem })
      return
    }
    setSaving(true)
    setMessage(null)
    try {
      const result = await aiUsageApi.updateBudget({
        monthly_budget_usd: Number(form.amount),
        warning_threshold_pct: Number(form.warning),
        critical_threshold_pct: Number(form.critical),
        enabled: form.enabled,
      })
      setStatus(result)
      setForm(formFromStatus(result))
      setMessage({ kind: 'success', text: 'AI budget saved.' })
    } catch (err) {
      setMessage({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'The AI budget could not be saved.',
      })
    } finally {
      setSaving(false)
    }
  }

  const update = (patch: Partial<BudgetFormState>) => setForm((prev) => ({ ...prev, ...patch }))

  return (
    <Card className="p-5 border-border bg-surface space-y-4" data-testid="ai-budget-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Wallet className="w-4 h-4 text-violet-deep dark:text-violet" aria-hidden="true" />
          <h2 className="text-sm font-bold text-ink">Monthly AI budget</h2>
        </div>
        <Link to="/ai-usage" className="text-xs font-semibold text-violet-deep dark:text-violet hover:underline">
          View AI usage
        </Link>
      </div>
      <p className="text-xs text-ink-secondary">
        Admins get an in-app alert once per month at each threshold. Budgets never block reviews. Spend is an estimate
        from list prices; calls to models without a known price are not counted.
      </p>

      {loadState === 'loading' ? (
        <div className="space-y-2">
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="h-9 w-full" />
        </div>
      ) : loadState === 'error' ? (
        <div className="flex items-center justify-between gap-2 text-xs text-rose-700 dark:text-rose-300">
          <span>The AI budget could not be loaded.</span>
          <Button type="button" variant="secondary" size="sm" onClick={() => void load()}>
            Retry
          </Button>
        </div>
      ) : (
        <>
          {status && (
            <p className="text-xs text-ink" data-testid="ai-budget-status">
              This month: <span className="font-mono font-semibold">{formatUsd(status.spend_usd)}</span>
              {status.budget && status.utilization_pct !== null && (
                <> ({status.utilization_pct.toFixed(0)}% of {formatUsd(status.budget.monthly_budget_usd)})</>
              )}{' '}
              {status.level === 'warning' && <Badge variant="warning">Approaching budget</Badge>}
              {status.level === 'critical' && <Badge variant="error">Over budget</Badge>}
              {status.level === 'disabled' && <Badge variant="secondary">Alerts off</Badge>}
            </p>
          )}
          <form onSubmit={handleSubmit} noValidate className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label htmlFor="ai-budget-amount" className="block text-xs font-semibold text-ink-secondary mb-1.5">
                Monthly budget (USD)
              </label>
              <Input
                id="ai-budget-amount"
                inputMode="decimal"
                value={form.amount}
                onChange={(e) => update({ amount: e.target.value })}
                placeholder="250.00"
              />
            </div>
            <div>
              <label htmlFor="ai-budget-warning" className="block text-xs font-semibold text-ink-secondary mb-1.5">
                Warning at (%)
              </label>
              <Input
                id="ai-budget-warning"
                type="number"
                min={1}
                max={100}
                value={form.warning}
                onChange={(e) => update({ warning: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="ai-budget-critical" className="block text-xs font-semibold text-ink-secondary mb-1.5">
                Critical at (%)
              </label>
              <Input
                id="ai-budget-critical"
                type="number"
                min={1}
                max={200}
                value={form.critical}
                onChange={(e) => update({ critical: e.target.value })}
              />
            </div>
            <label className="sm:col-span-2 flex items-center gap-2 text-xs text-ink">
              <input
                type="checkbox"
                checked={form.enabled}
                onChange={(e) => update({ enabled: e.target.checked })}
                className="h-4 w-4 accent-violet-deep"
              />
              Send budget alerts
            </label>
            <div className="sm:col-span-1 flex justify-end">
              <Button type="submit" variant="primary" size="sm" disabled={saving}>
                {saving ? 'Saving...' : 'Save budget'}
              </Button>
            </div>
          </form>
        </>
      )}

      <div aria-live="polite">
        {message && (
          <p
            role={message.kind === 'error' ? 'alert' : undefined}
            className={`flex items-center gap-2 text-xs font-semibold ${
              message.kind === 'error' ? 'text-rose-700 dark:text-rose-300' : 'text-emerald-700 dark:text-emerald-300'
            }`}
          >
            {message.kind === 'error' ? (
              <AlertCircle className="w-4 h-4" aria-hidden="true" />
            ) : (
              <Check className="w-4 h-4" aria-hidden="true" />
            )}
            {message.text}
          </p>
        )}
      </div>
    </Card>
  )
}
