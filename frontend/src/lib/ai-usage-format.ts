// Formatting for AI usage telemetry (Issue #117).
// A null cost means "could not be priced" and is shown as an em dash, never "$0".

export const UNPRICED_LABEL = '—'

export function formatUsd(value: number | null | undefined): string {
  if (value === null || value === undefined) return UNPRICED_LABEL
  if (value === 0) return '$0.00'
  if (Math.abs(value) < 0.01) return `$${value.toFixed(4)}`
  return `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function formatRate(rate: number | null | undefined): string {
  if (rate === null || rate === undefined) return UNPRICED_LABEL
  return `${(rate * 100).toFixed(1)}%`
}

export function formatMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return UNPRICED_LABEL
  if (ms < 1000) return `${ms} ms`
  return `${(ms / 1000).toFixed(1)} s`
}

export function formatTokens(tokens: number | null | undefined): string {
  if (tokens === null || tokens === undefined) return UNPRICED_LABEL
  if (tokens >= 1_000_000) return `${(tokens / 1_000_000).toFixed(1)}M`
  if (tokens >= 1_000) return `${(tokens / 1_000).toFixed(1)}k`
  return String(tokens)
}

const OUTCOME_LABELS: Record<string, string> = {
  success: 'Success',
  error: 'Failed',
  skipped_circuit_open: 'Skipped (circuit open)',
  skipped_unconfigured: 'Skipped (not configured)',
  cache_hit: 'Reused',
}

export function outcomeLabel(outcome: string): string {
  return OUTCOME_LABELS[outcome] ?? outcome
}

const OPERATION_LABELS: Record<string, string> = {
  review: 'PR reviews',
  fix_suggestion: 'Fix suggestions',
  test_generation: 'Test generation',
  health_check: 'Provider health checks',
  benchmark: 'Benchmarks',
  analyze_diff: 'Diff analysis',
  mcp: 'MCP tools',
  unscoped: 'Other',
}

export function operationLabel(operation: string): string {
  return OPERATION_LABELS[operation] ?? operation
}
