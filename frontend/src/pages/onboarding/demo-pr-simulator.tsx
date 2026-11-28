import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertCircle, CheckCircle2, FileCode, RefreshCw, Sparkles } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { parseUnifiedDiff } from '@/lib/diff'
import { cn } from '@/lib/utils'
import { onboardingApi } from '@/services/api'
import type { DemoReviewResult, EngineFinding } from '@/types'

type LoadState = { kind: 'loading' } | { kind: 'error'; message: string } | { kind: 'ready'; data: DemoReviewResult }

/**
 * Sample pull request reviewed by REVORA's real static engine (Issue #145).
 * The diff is fixed sample content; the findings come from the backend; only the fix is curated,
 * and the UI labels the whole panel as a sample.
 */
export const DemoPrSimulator: React.FC<{ onReviewed?: () => void }> = ({ onReviewed }) => {
  const [state, setState] = useState<LoadState>({ kind: 'loading' })
  const [fixApplied, setFixApplied] = useState(false)
  const [attempt, setAttempt] = useState(0)

  const retry = useCallback(() => {
    setState({ kind: 'loading' })
    setAttempt((n) => n + 1)
  }, [])

  useEffect(() => {
    let active = true
    onboardingApi
      .demoReview()
      .then((data) => {
        if (!active) return
        setState({ kind: 'ready', data })
        onReviewed?.()
      })
      .catch((err: unknown) => {
        if (active) {
          setState({ kind: 'error', message: err instanceof Error ? err.message : 'The sample review failed.' })
        }
      })
    return () => {
      active = false
    }
  }, [attempt, onReviewed])

  if (state.kind === 'loading') {
    return (
      <div role="status" className="flex items-center gap-3 p-6 rounded-[9px] border border-border text-sm text-ink-secondary">
        <span className="w-4 h-4 rounded-full border-2 border-violet-500 border-t-transparent animate-spin" aria-hidden="true" />
        Reviewing the sample pull request…
      </div>
    )
  }

  if (state.kind === 'error') {
    return (
      <div role="alert" className="p-5 rounded-[9px] border border-red-300 bg-red-50 dark:bg-red-950/30 space-y-3">
        <p className="text-sm font-semibold text-red-700 dark:text-red-300 flex items-center gap-2">
          <AlertCircle className="w-4 h-4" aria-hidden="true" />
          Could not run the sample review: {state.message}
        </p>
        <Button variant="secondary" size="sm" onClick={retry} leftIcon={<RefreshCw className="w-3.5 h-3.5" />}>
          Try again
        </Button>
      </div>
    )
  }

  return <DemoReview data={state.data} fixApplied={fixApplied} onToggleFix={() => setFixApplied((v) => !v)} />
}

const DemoReview: React.FC<{ data: DemoReviewResult; fixApplied: boolean; onToggleFix: () => void }> = ({
  data,
  fixApplied,
  onToggleFix,
}) => {
  const lines = useMemo(() => parseUnifiedDiff(data.diff_text), [data.diff_text])
  const findings = data.result.findings
  const findingsAt = (line: number | null): EngineFinding[] =>
    line == null ? [] : findings.filter((f) => line >= f.line_start && line <= f.line_end)
  const headline = findings.find((f) => f.category === 'security') ?? findings[0]

  return (
    <section aria-label="Sample pull request review" className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Badge variant="secondary">Sample PR</Badge>
        <span className="text-ink-secondary">
          {findings.length} {findings.length === 1 ? 'finding' : 'findings'} from the{' '}
          <span className="font-mono">{data.result.summary.provider_used}</span> in {data.result.summary.duration_ms} ms.
          No AI provider or API key was used.
        </span>
      </div>

      <div className="rounded-[9px] border border-border overflow-hidden">
        <div className="flex items-center gap-2 px-4 py-2.5 bg-canvas border-b border-border">
          <FileCode className="w-4 h-4 text-ink-secondary" aria-hidden="true" />
          <span className="text-xs font-mono font-bold text-ink">{data.filename}</span>
        </div>
        <div className="overflow-x-auto bg-neutral font-mono text-[12px] leading-relaxed p-2">
          {lines.map((line, idx) => {
            const here = line.type === 'header' ? [] : findingsAt(line.newLineNumber)
            return (
              <React.Fragment key={idx}>
                <div
                  className={cn(
                    'flex px-2 rounded-[4px]',
                    here.length > 0
                      ? 'bg-rose-950/50'
                      : line.type === 'add'
                        ? 'bg-emerald-950/40 text-emerald-300'
                        : line.type === 'header'
                          ? 'text-primary font-semibold'
                          : 'text-on-surface/90',
                  )}
                >
                  <span className="w-8 shrink-0 text-right pr-3 text-slate-500 select-none">{line.newLineNumber ?? ''}</span>
                  <span className="w-4 shrink-0 select-none" aria-hidden="true">
                    {line.type === 'add' ? '+' : line.type === 'del' ? '-' : ''}
                  </span>
                  <span className="whitespace-pre">{line.content}</span>
                </div>
                {here.map((f) => (
                  <InlineComment key={`${f.rule_id ?? f.title}-${f.line_start}`} finding={f} />
                ))}
              </React.Fragment>
            )
          })}
        </div>
      </div>

      {headline && (
        <div className="rounded-[9px] border border-violet/30 bg-violet-soft/40 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold text-ink flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-violet-deep" aria-hidden="true" />
              Suggested fix
            </p>
            <Button
              variant={fixApplied ? 'secondary' : 'primary'}
              size="sm"
              aria-pressed={fixApplied}
              onClick={onToggleFix}
              leftIcon={fixApplied ? <CheckCircle2 className="w-3.5 h-3.5" /> : undefined}
            >
              {fixApplied ? 'Fix applied' : 'Apply suggested fix'}
            </Button>
          </div>
          <p className="text-xs text-ink-secondary">
            Curated sample fix for “{headline.title}”. In a real pull request REVORA proposes fixes for you to review.
          </p>
          {fixApplied && (
            <pre className="overflow-x-auto rounded-[6px] bg-neutral p-3 font-mono text-[12px] text-emerald-300" data-testid="demo-fix">
              {data.suggested_fix}
            </pre>
          )}
          <p role="status" className="sr-only">
            {fixApplied ? 'Suggested fix applied to the sample.' : ''}
          </p>
        </div>
      )}
    </section>
  )
}

const InlineComment: React.FC<{ finding: EngineFinding }> = ({ finding }) => (
  <div className="my-2 ml-10 mr-2 rounded-[8px] bg-surface border border-violet/30 p-3 font-sans space-y-1.5" data-testid="demo-finding">
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <SeverityIndicator severity={finding.severity} />
      <span className="font-semibold text-ink">{finding.title}</span>
      {finding.rule_id && (
        <Badge variant="outline" className="font-mono text-[10px]">
          {finding.rule_id}
        </Badge>
      )}
    </div>
    <p className="text-xs text-ink-secondary leading-relaxed">{finding.description}</p>
  </div>
)
