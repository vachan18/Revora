import React, { useId, useState } from 'react'
import { Key } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { settingsApi } from '@/services/api'
import type { ConfiguredAIProvider } from '@/types'

const PROVIDER_MODEL_PRESETS: Record<string, string[]> = {
  groq: [
    'llama-3.3-70b-versatile',
    'llama-3.1-8b-instant',
    'deepseek-r1-distill-llama-70b',
    'mixtral-8x7b-32768',
    'gemma2-9b-it',
  ],
  gemini: ['gemini-2.5-pro', 'gemini-2.0-flash', 'gemini-1.5-pro', 'gemini-1.5-flash'],
  openai: ['gpt-4o', 'gpt-4o-mini', 'o3-mini', 'gpt-4-turbo'],
  anthropic: ['claude-3-7-sonnet', 'claude-3-5-sonnet-20241022', 'claude-3-5-haiku-20241022'],
  custom: ['deepseek-v3', 'mistral-large-latest', 'meta-llama/Llama-3.3-70B-Instruct'],
}

const KEY_PLACEHOLDERS: Record<string, string> = {
  groq: 'gsk_...',
  gemini: 'AIzaSy...',
  anthropic: 'sk-ant-...',
}

export interface AIProviderFormProps {
  /** Mark the new provider as the organization default. */
  isDefault: boolean
  submitLabel?: string
  onCreated: (provider: ConfiguredAIProvider) => void | Promise<void>
  onCancel?: () => void
}

/**
 * Register an AI provider (shared by AI settings and the onboarding wizard, Issue #145).
 * The API key lives only in this form's state and is cleared as soon as the request finishes,
 * whether it succeeded or not. It is never logged, stored, or put in a URL.
 */
export const AIProviderForm: React.FC<AIProviderFormProps> = ({
  isDefault,
  submitLabel = 'Register Provider',
  onCreated,
  onCancel,
}) => {
  const id = useId()
  const [providerName, setProviderName] = useState('groq')
  const [modelName, setModelName] = useState(PROVIDER_MODEL_PRESETS.groq[0])
  const [apiKey, setApiKey] = useState('')
  const [baseUrl, setBaseUrl] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!apiKey || !modelName.trim()) return
    setIsSubmitting(true)
    setError(null)
    try {
      const provider = await settingsApi.createAiProvider({
        provider_name: providerName,
        model_name: modelName.trim(),
        api_key: apiKey,
        api_base_url: providerName === 'custom' && baseUrl ? baseUrl : undefined,
        is_default: isDefault,
      })
      setBaseUrl('')
      await onCreated(provider)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to create AI provider')
    } finally {
      setApiKey('')
      setIsSubmitting(false)
    }
  }

  const labelClass = 'block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-wider'
  const presets = PROVIDER_MODEL_PRESETS[providerName]

  return (
    <form onSubmit={handleSubmit} className="space-y-4" aria-describedby={error ? `${id}-error` : undefined}>
      <div>
        <label htmlFor={`${id}-provider`} className={labelClass}>
          Provider Service
        </label>
        <select
          id={`${id}-provider`}
          name="provider_name"
          value={providerName}
          onChange={(e) => {
            const val = e.target.value
            setProviderName(val)
            setModelName((PROVIDER_MODEL_PRESETS[val] ?? PROVIDER_MODEL_PRESETS.custom)[0])
          }}
          className="w-full h-10 px-3.5 rounded-[10px] bg-surface border border-border text-xs font-semibold text-ink focus:outline-none focus:border-violet-deep shadow-xs cursor-pointer"
        >
          <option value="groq">⚡ Groq (Ultra-Fast LPU Inference)</option>
          <option value="gemini">Google Gemini</option>
          <option value="anthropic">Anthropic Claude</option>
          <option value="openai">OpenAI</option>
          <option value="custom">Custom / Together AI / Self-Hosted</option>
        </select>
      </div>

      <div>
        <div className="flex items-center justify-between mb-1.5">
          <label htmlFor={`${id}-model`} className="text-xs font-semibold text-ink-secondary uppercase tracking-wider">
            Model Name
          </label>
          {presets && <span className="text-[11px] text-ink-muted">Quick presets:</span>}
        </div>
        {presets && (
          <div className="flex flex-wrap gap-1.5 mb-2">
            {presets.map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={modelName === m}
                onClick={() => setModelName(m)}
                className={`px-2 py-0.5 rounded-md text-[10px] font-mono transition-colors border ${
                  modelName === m
                    ? 'bg-violet-soft text-violet-deep dark:text-violet border-violet/40 font-bold'
                    : 'bg-surface text-ink-secondary border-border hover:bg-canvas'
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        )}
        <Input
          id={`${id}-model`}
          name="model_name"
          value={modelName}
          onChange={(e) => setModelName(e.target.value)}
          placeholder="e.g. llama-3.3-70b-versatile"
          autoComplete="off"
          spellCheck={false}
          required
        />
      </div>

      <div>
        <label htmlFor={`${id}-key`} className={labelClass}>
          API Secret Key
        </label>
        <Input
          id={`${id}-key`}
          name="api_key"
          type="password"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          placeholder={KEY_PLACEHOLDERS[providerName] ?? 'sk-...'}
          leftIcon={<Key className="w-4 h-4 text-ink-secondary" />}
          autoComplete="off"
          spellCheck={false}
          required
        />
      </div>

      {providerName === 'custom' && (
        <div>
          <label htmlFor={`${id}-base`} className={labelClass}>
            API Base URL (Optional)
          </label>
          <Input
            id={`${id}-base`}
            name="api_base_url"
            type="url"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="https://api.together.xyz/v1"
          />
        </div>
      )}

      {error && (
        <p id={`${id}-error`} role="alert" className="text-xs font-medium text-red-600">
          {error}
        </p>
      )}

      <div className="flex items-center justify-end gap-2.5 pt-2">
        {onCancel && (
          <Button type="button" onClick={onCancel} variant="ghost" size="sm">
            Cancel
          </Button>
        )}
        <Button type="submit" variant="primary" size="sm" disabled={isSubmitting}>
          {isSubmitting ? 'Saving...' : submitLabel}
        </Button>
      </div>
    </form>
  )
}
