import React, { useEffect, useState, useMemo } from 'react'
import {
  Sliders,
  Building2,
  Cpu,
  History,
  RotateCcw,
  Check,
  AlertCircle,
  FileCode,
  ShieldCheck,
  Zap,
  TestTube,
  Filter,
  X,
  Plus,
} from 'lucide-react'
import { Dialog } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { PolicyHistoryModal } from './policy-history-modal'
import { repositoryApi } from '@/services/api'
import type {
  Repository,
  EffectivePolicyResponse,
  EffectiveReviewPolicy,
  Severity,
} from '@/types'

export interface ReviewPolicyModalProps {
  repository: Repository
  open: boolean
  onClose: () => void
  canEdit?: boolean
}

const PROVIDER_OPTIONS = [
  { value: 'gemini', label: 'Google Gemini (gemini-2.5-pro)' },
  { value: 'groq', label: 'Groq (llama-3.3-70b-versatile)' },
  { value: 'openai', label: 'OpenAI (gpt-4o)' },
  { value: 'anthropic', label: 'Anthropic (claude-3-7-sonnet)' },
  { value: 'custom', label: 'Custom / Self-Hosted' },
]

const SEVERITY_OPTIONS = [
  { value: 'critical', label: 'Critical Only' },
  { value: 'high', label: 'High & Above' },
  { value: 'medium', label: 'Medium & Above (Standard)' },
  { value: 'low', label: 'Low & Above' },
  { value: 'info', label: 'All Findings (Info & Above)' },
]

const PROFILE_OPTIONS = [
  { value: 'strict', label: 'Strict Security & Reliability' },
  { value: 'balanced', label: 'Balanced (Standard)' },
  { value: 'relaxed', label: 'Relaxed / Lenient' },
]

export const ReviewPolicyModal: React.FC<ReviewPolicyModalProps> = ({
  repository,
  open,
  onClose,
  canEdit = true,
}) => {
  const [policyData, setPolicyData] = useState<EffectivePolicyResponse | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [isResetting, setIsResetting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [isHistoryOpen, setIsHistoryOpen] = useState(false)

  // Form State
  const [provider, setProvider] = useState<string>('gemini')
  const [severityThreshold, setSeverityThreshold] = useState<Severity>('medium')
  const [rulesProfile, setRulesProfile] = useState<'strict' | 'balanced' | 'relaxed'>('strict')
  const [ignorePatterns, setIgnorePatterns] = useState<string[]>([])
  const [newPatternInput, setNewPatternInput] = useState<string>('')
  const [maxDiffSizeKb, setMaxDiffSizeKb] = useState<number>(500)
  const [maxFilesLimit, setMaxFilesLimit] = useState<number>(100)
  const [autoSuggestFixes, setAutoSuggestFixes] = useState<boolean>(true)
  const [generateUnitTests, setGenerateUnitTests] = useState<boolean>(true)
  const [autoReviewEnabled, setAutoReviewEnabled] = useState<boolean>(true)
  const [customInstructions, setCustomInstructions] = useState<string>('')

  const loadPolicy = React.useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const data = await repositoryApi.getEffectivePolicy(repository.id)
      setPolicyData(data)
      const eff = data.effective_policy
      setProvider(eff.provider || 'gemini')
      setSeverityThreshold((eff.severity_threshold as Severity) || 'medium')
      setRulesProfile(eff.rules_profile || 'strict')
      setIgnorePatterns(eff.ignore_patterns || [])
      setMaxDiffSizeKb(eff.max_diff_size_kb || 500)
      setMaxFilesLimit(eff.max_files_limit || 100)
      setAutoSuggestFixes(eff.auto_suggest_fixes ?? true)
      setGenerateUnitTests(eff.generate_unit_tests ?? true)
      setAutoReviewEnabled(eff.auto_review_enabled ?? true)
      setCustomInstructions(eff.custom_instructions || '')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load policy')
    } finally {
      setIsLoading(false)
    }
  }, [repository.id])

  useEffect(() => {
    if (open) {
      loadPolicy()
    }
  }, [open, loadPolicy])

  const handleAddPattern = (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    const trimmed = newPatternInput.trim()
    if (trimmed && !ignorePatterns.includes(trimmed)) {
      setIgnorePatterns([...ignorePatterns, trimmed])
      setNewPatternInput('')
    }
  }

  const handleRemovePattern = (pattern: string) => {
    setIgnorePatterns(ignorePatterns.filter((p) => p !== pattern))
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!canEdit) return

    setIsSaving(true)
    setError(null)
    setSuccessMessage(null)

    try {
      const payload = {
        provider,
        severity_threshold: severityThreshold,
        rules_profile: rulesProfile,
        ignore_patterns: ignorePatterns,
        max_diff_size_kb: maxDiffSizeKb,
        max_files_limit: maxFilesLimit,
        auto_suggest_fixes: autoSuggestFixes,
        generate_unit_tests: generateUnitTests,
        auto_review_enabled: autoReviewEnabled,
        custom_instructions: customInstructions.trim() || undefined,
      }
      const updated = await repositoryApi.updatePolicy(repository.id, payload)
      setPolicyData(updated)
      setSuccessMessage(`Review policy updated successfully (v${updated.version}).`)
      setTimeout(() => setSuccessMessage(null), 3000)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to save review policy')
    } finally {
      setIsSaving(false)
    }
  }

  const handleReset = async () => {
    if (!canEdit) return
    const confirmed = window.confirm(
      'Reset all repository overrides to inherit organization baseline policies?'
    )
    if (!confirmed) return

    setIsResetting(true)
    setError(null)
    try {
      const resetRes = await repositoryApi.resetPolicy(repository.id)
      setPolicyData(resetRes)
      const eff = resetRes.effective_policy
      setProvider(eff.provider || 'gemini')
      setSeverityThreshold((eff.severity_threshold as Severity) || 'medium')
      setRulesProfile(eff.rules_profile || 'strict')
      setIgnorePatterns(eff.ignore_patterns || [])
      setMaxDiffSizeKb(eff.max_diff_size_kb || 500)
      setMaxFilesLimit(eff.max_files_limit || 100)
      setAutoSuggestFixes(eff.auto_suggest_fixes ?? true)
      setGenerateUnitTests(eff.generate_unit_tests ?? true)
      setAutoReviewEnabled(eff.auto_review_enabled ?? true)
      setCustomInstructions(eff.custom_instructions || '')
      setSuccessMessage(`Reset to organization baseline defaults (v${resetRes.version}).`)
      setTimeout(() => setSuccessMessage(null), 3000)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to reset review policy')
    } finally {
      setIsResetting(false)
    }
  }

  // Provenance Badge Helper
  const renderSourceBadge = (fieldName: keyof EffectiveReviewPolicy | string) => {
    const source = policyData?.sources?.[fieldName] || 'system_default'
    if (source === 'repository') {
      return (
        <Badge variant="violet" className="text-[10px] gap-1 shrink-0">
          <Sliders className="w-2.5 h-2.5" /> Overridden (Repo)
        </Badge>
      )
    }
    if (source === 'organization') {
      return (
        <Badge variant="default" className="text-[10px] gap-1 shrink-0 text-ink-secondary bg-surface border-border">
          <Building2 className="w-2.5 h-2.5" /> Inherited (Org)
        </Badge>
      )
    }
    return (
      <Badge variant="outline" className="text-[10px] gap-1 shrink-0 text-ink-tertiary">
        <Cpu className="w-2.5 h-2.5" /> Default (System)
      </Badge>
    )
  }

  const overrideCount = useMemo(() => {
    if (!policyData?.sources) return 0
    return Object.values(policyData.sources).filter((s) => s === 'repository').length
  }, [policyData])

  return (
    <>
      <Dialog
        open={open}
        onClose={onClose}
        title="Repository Review Policy & Precedence"
        description={`Configure AI review policy, limits, and inheritance for ${repository.full_name}.`}
        className="max-w-3xl"
      >
        <div className="space-y-5 max-h-[75vh] overflow-y-auto pr-1">
          {isLoading ? (
            <div className="space-y-4 py-4">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="p-4 rounded-xl border border-border bg-canvas space-y-2">
                  <Skeleton className="h-4 w-1/4" />
                  <Skeleton className="h-9 w-full" />
                </div>
              ))}
            </div>
          ) : (
            <form onSubmit={handleSave} className="space-y-5">
              {/* Status / Notice Messages */}
              {!canEdit && (
                <div className="p-3 rounded-xl border border-amber-300 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/20 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0" />
                  <span>
                    You have read-only access to this repository's policy. Only organization administrators and members can modify settings.
                  </span>
                </div>
              )}

              {error && (
                <div className="p-3 rounded-xl border border-rose-300 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/30 text-xs text-rose-700 dark:text-rose-400">
                  {error}
                </div>
              )}

              {successMessage && (
                <div className="p-3 rounded-xl border border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/30 text-xs text-emerald-800 dark:text-emerald-300 flex items-center gap-2">
                  <Check className="w-4 h-4 shrink-0" />
                  <span>{successMessage}</span>
                </div>
              )}

              {/* Policy Header & Inheritance Summary */}
              <div className="p-3.5 rounded-xl border border-border bg-canvas flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-bold text-ink">Effective Policy Precedence:</span>
                    <Badge variant="violet" className="font-mono text-[10px]">
                      Revision v{policyData?.version || 1}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-ink-secondary">
                    {overrideCount === 0
                      ? 'Currently inheriting 100% of organization baseline policies and guardrails.'
                      : `${overrideCount} custom overrides active for this repository.`}
                  </p>
                </div>
                <div className="flex items-center gap-2 self-end sm:self-center">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="gap-1.5 text-xs"
                    onClick={() => setIsHistoryOpen(true)}
                  >
                    <History className="w-3.5 h-3.5" />
                    <span>Audit Trail</span>
                  </Button>
                </div>
              </div>

              {/* Control 1: Primary AI Review Provider */}
              <div className="p-4 rounded-xl border border-border bg-surface space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <label className="text-xs font-bold text-ink flex items-center gap-1.5">
                    <Cpu className="w-4 h-4 text-violet" />
                    <span>Primary AI Review Engine</span>
                  </label>
                  {renderSourceBadge('provider')}
                </div>
                <p className="text-[11px] text-ink-secondary">
                  Designate the foundational intelligence model used to review code changes and extract AST/logic patterns.
                </p>
                <Select
                  value={provider}
                  onChange={(e) => setProvider(e.target.value)}
                  options={PROVIDER_OPTIONS}
                  disabled={!canEdit || isSaving}
                />
              </div>

              {/* Control 2: Minimum Severity Threshold & Profile */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl border border-border bg-surface space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <label className="text-xs font-bold text-ink flex items-center gap-1.5">
                      <Filter className="w-4 h-4 text-violet" />
                      <span>Severity Comment Threshold</span>
                    </label>
                    {renderSourceBadge('severity_threshold')}
                  </div>
                  <p className="text-[11px] text-ink-secondary">
                    Minimum finding severity required to post an inline comment on pull requests.
                  </p>
                  <Select
                    value={severityThreshold}
                    onChange={(e) => setSeverityThreshold(e.target.value as Severity)}
                    options={SEVERITY_OPTIONS}
                    disabled={!canEdit || isSaving}
                  />
                </div>

                <div className="p-4 rounded-xl border border-border bg-surface space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <label className="text-xs font-bold text-ink flex items-center gap-1.5">
                      <ShieldCheck className="w-4 h-4 text-violet" />
                      <span>Review Rules Profile</span>
                    </label>
                    {renderSourceBadge('rules_profile')}
                  </div>
                  <p className="text-[11px] text-ink-secondary">
                    Balance between strict quality enforcement and signal-to-noise ratio.
                  </p>
                  <Select
                    value={rulesProfile}
                    onChange={(e) => setRulesProfile(e.target.value as 'strict' | 'balanced' | 'relaxed')}
                    options={PROFILE_OPTIONS}
                    disabled={!canEdit || isSaving}
                  />
                </div>
              </div>

              {/* Control 3: Ignore Patterns */}
              <div className="p-4 rounded-xl border border-border bg-surface space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <label className="text-xs font-bold text-ink flex items-center gap-1.5">
                    <FileCode className="w-4 h-4 text-violet" />
                    <span>Excluded Path & File Patterns</span>
                  </label>
                  {renderSourceBadge('ignore_patterns')}
                </div>
                <p className="text-[11px] text-ink-secondary">
                  Wildcards and glob paths excluded from automated security and code audits.
                </p>

                {/* Pattern Tag Chips */}
                <div className="flex flex-wrap gap-1.5 min-h-[38px] p-2 rounded-lg bg-canvas border border-border">
                  {ignorePatterns.length === 0 ? (
                    <span className="text-xs text-ink-tertiary">No ignore patterns specified</span>
                  ) : (
                    ignorePatterns.map((pat) => (
                      <span
                        key={pat}
                        className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-xs font-mono bg-surface border border-border text-ink"
                      >
                        <span>{pat}</span>
                        {canEdit && (
                          <button
                            type="button"
                            onClick={() => handleRemovePattern(pat)}
                            className="text-ink-secondary hover:text-rose-500 rounded p-0.5"
                            aria-label={`Remove pattern ${pat}`}
                          >
                            <X className="w-3 h-3" />
                          </button>
                        )}
                      </span>
                    ))
                  )}
                </div>

                {/* Add Pattern Input */}
                {canEdit && (
                  <div className="flex items-center gap-2">
                    <Input
                      value={newPatternInput}
                      onChange={(e) => setNewPatternInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          handleAddPattern()
                        }
                      }}
                      placeholder="e.g. *.lock, dist/**, vendor/**"
                      className="text-xs font-mono"
                    />
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => handleAddPattern()}
                      leftIcon={<Plus className="w-3.5 h-3.5" />}
                    >
                      Add
                    </Button>
                  </div>
                )}
              </div>

              {/* Control 4: Diff Limits & File Bounds */}
              <div className="p-4 rounded-xl border border-border bg-surface space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <label className="text-xs font-bold text-ink flex items-center gap-1.5">
                    <Zap className="w-4 h-4 text-violet" />
                    <span>Diff & Payload Limits</span>
                  </label>
                  {renderSourceBadge('max_diff_size_kb')}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <div className="flex justify-between text-xs">
                      <span className="text-ink font-semibold">Max Diff Size:</span>
                      <span className="font-mono text-violet font-bold">{maxDiffSizeKb} KB</span>
                    </div>
                    <input
                      type="range"
                      min="10"
                      max="10000"
                      step="50"
                      value={maxDiffSizeKb}
                      onChange={(e) => setMaxDiffSizeKb(Number(e.target.value))}
                      disabled={!canEdit || isSaving}
                      className="w-full accent-violet"
                    />
                    <p className="text-[10px] text-ink-tertiary">
                      Bounds PR diff payloads to prevent LLM context overflows or excessive token usage.
                    </p>
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex justify-between text-xs">
                      <span className="text-ink font-semibold">Max Changed Files Limit:</span>
                      <span className="font-mono text-violet font-bold">{maxFilesLimit} files</span>
                    </div>
                    <Input
                      type="number"
                      min={1}
                      max={500}
                      value={maxFilesLimit}
                      onChange={(e) => setMaxFilesLimit(Number(e.target.value))}
                      disabled={!canEdit || isSaving}
                      className="text-xs"
                    />
                  </div>
                </div>
              </div>

              {/* Control 5: AI Fix Proposals & Unit Test Generation */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl border border-border bg-surface space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-ink flex items-center gap-1.5">
                      <Zap className="w-4 h-4 text-emerald-500" />
                      <span>Inline Fix Proposals</span>
                    </span>
                    {renderSourceBadge('auto_suggest_fixes')}
                  </div>
                  <p className="text-[11px] text-ink-secondary">
                    Automatically propose git diff patch replacements for detected vulnerabilities.
                  </p>
                  <Button
                    type="button"
                    variant={autoSuggestFixes ? 'violet' : 'secondary'}
                    size="sm"
                    className="w-full justify-center"
                    disabled={!canEdit || isSaving}
                    onClick={() => setAutoSuggestFixes(!autoSuggestFixes)}
                  >
                    {autoSuggestFixes ? 'Fix Proposals Enabled' : 'Fix Proposals Disabled'}
                  </Button>
                </div>

                <div className="p-4 rounded-xl border border-border bg-surface space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-ink flex items-center gap-1.5">
                      <TestTube className="w-4 h-4 text-violet" />
                      <span>Unit Test Suggestions</span>
                    </span>
                    {renderSourceBadge('generate_unit_tests')}
                  </div>
                  <p className="text-[11px] text-ink-secondary">
                    Generate regression unit tests targeting edge conditions in modified pull request logic.
                  </p>
                  <Button
                    type="button"
                    variant={generateUnitTests ? 'violet' : 'secondary'}
                    size="sm"
                    className="w-full justify-center"
                    disabled={!canEdit || isSaving}
                    onClick={() => setGenerateUnitTests(!generateUnitTests)}
                  >
                    {generateUnitTests ? 'Test Generation Enabled' : 'Test Generation Disabled'}
                  </Button>
                </div>
              </div>

              {/* Form Action Buttons */}
              <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-4 border-t border-border mt-4">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleReset}
                  disabled={!canEdit || isResetting || isSaving || overrideCount === 0}
                  className="text-amber-600 hover:text-amber-700 hover:bg-amber-50 dark:hover:bg-amber-950/20 text-xs gap-1.5"
                  leftIcon={<RotateCcw className="w-3.5 h-3.5" />}
                >
                  {isResetting ? 'Resetting...' : 'Reset to Org Baseline'}
                </Button>

                <div className="flex items-center gap-2 self-end sm:self-auto">
                  <Button type="button" variant="secondary" size="sm" onClick={onClose}>
                    Close
                  </Button>
                  {canEdit && (
                    <Button
                      type="submit"
                      variant="violet"
                      size="sm"
                      disabled={isSaving}
                      leftIcon={<Check className="w-3.5 h-3.5" />}
                    >
                      {isSaving ? 'Saving Policy...' : 'Save Policy Overrides'}
                    </Button>
                  )}
                </div>
              </div>
            </form>
          )}
        </div>
      </Dialog>

      {/* Audit History Modal */}
      <PolicyHistoryModal
        repositoryId={repository.id}
        repositoryName={repository.full_name}
        open={isHistoryOpen}
        onClose={() => setIsHistoryOpen(false)}
      />
    </>
  )
}
