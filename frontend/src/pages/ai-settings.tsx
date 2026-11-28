import React, { useState, useEffect, useCallback } from 'react'
import {
  Cpu,
  Shield,
  Trash2,
  Plus,
  Check,
  AlertCircle,
  ToggleLeft,
  ToggleRight,
  Zap,
  RefreshCw,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState } from '@/components/shared/empty-state'
import { Dialog } from '@/components/ui/dialog'
import { AIBudgetCard } from '@/components/shared/ai-budget-card'
import { settingsApi } from '@/services/api'
import { AIProviderForm } from '@/components/settings/ai-provider-form'
import type { AIProvider } from '@/types'

export const AISettingsPage: React.FC = () => {
  const [providers, setProviders] = useState<AIProvider[]>([])
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  // Testing connection state
  const [testingId, setTestingId] = useState<string | null>(null)
  const [testResults, setTestResults] = useState<Record<string, { healthy: boolean; message: string }>>({})

  // Add Provider Dialog State
  const [isAddOpen, setIsAddOpen] = useState<boolean>(false)

  const loadProviders = useCallback(async () => {
    setIsLoading(true)
    setErrorMessage(null)
    try {
      const data = await settingsApi.listAiProviders()
      if (Array.isArray(data)) {
        setProviders(data)
      } else {
        setProviders([])
      }
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to load AI providers from backend')
      setProviders([])
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    loadProviders()
  }, [loadProviders])

  const handleToggle = async (id: string) => {
    try {
      await settingsApi.toggleAiProvider(id)
      setProviders((prev) =>
        prev.map((p) => (p.id === id ? { ...p, is_active: !p.is_active } : p))
      )
      setStatusMessage('AI Provider status updated.')
      setTimeout(() => setStatusMessage(null), 2500)
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to toggle AI provider')
    }
  }

  const handleTest = async (id: string) => {
    setTestingId(id)
    try {
      const res = await settingsApi.testAiProvider(id)
      setTestResults((prev) => ({
        ...prev,
        [id]: { healthy: res.healthy, message: res.message },
      }))
    } catch (err: unknown) {
      setTestResults((prev) => ({
        ...prev,
        [id]: {
          healthy: false,
          message: err instanceof Error ? err.message : 'Connection check failed',
        },
      }))
    } finally {
      setTestingId(null)
    }
  }

  const handleDelete = async (id: string) => {
    try {
      await settingsApi.deleteAiProvider(id)
      setProviders((prev) => prev.filter((p) => p.id !== id))
      setStatusMessage('AI Provider removed.')
      setTimeout(() => setStatusMessage(null), 2500)
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to delete AI provider')
    }
  }

  const handleCreated = async () => {
    setIsAddOpen(false)
    setStatusMessage('New AI Provider successfully registered.')
    setTimeout(() => setStatusMessage(null), 2500)
    await loadProviders()
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-200 max-w-4xl">
      <PageHeader
        title="AI Review Engine Configuration"
        description="Select AI models, manage API credentials, and configure active review providers."
      >
        <Button
          onClick={() => setIsAddOpen(true)}
          variant="primary"
          size="sm"
          leftIcon={<Plus className="w-4 h-4" />}
        >
          Add AI Provider
        </Button>
      </PageHeader>

      {statusMessage && (
        <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
          <Check className="w-4 h-4 shrink-0 text-emerald-600" />
          <span className="font-semibold">{statusMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
          <span className="font-semibold">{errorMessage}</span>
        </div>
      )}

      {isLoading ? (
        <div className="space-y-4">
          {[1, 2].map((i) => (
            <div key={i} className="p-6 rounded-[9px] border border-border bg-surface space-y-2 shadow-card">
              <Skeleton className="h-6 w-1/3" />
              <Skeleton className="h-4 w-1/2" />
            </div>
          ))}
        </div>
      ) : providers.length === 0 ? (
        <EmptyState
          icon={<Cpu className="w-6 h-6" />}
          title="No AI Providers Configured"
          description="Register an API provider (Google Gemini, Anthropic Claude, OpenAI, or Custom) to power the review engine."
          actionLabel="Add AI Provider"
          onAction={() => setIsAddOpen(true)}
        />
      ) : (
        <div className="space-y-4">
          {providers.map((prov: any) => (
            <Card
              key={prov.id}
              className="p-5 border-border bg-surface hover:border-violet/40 hover:shadow-md transition-all"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-bold text-ink capitalize text-base">{prov.provider_name}</span>
                    <Badge variant="violet" className="font-mono text-xs">
                      {prov.model_name}
                    </Badge>
                    {prov.is_default && <Badge variant="mint" size="sm">Default</Badge>}
                    {prov.is_active ? (
                      <Badge variant="success" size="sm">Active</Badge>
                    ) : (
                      <Badge variant="warning" size="sm">Disabled</Badge>
                    )}
                  </div>
                  <div className="flex items-center gap-3 text-xs text-ink-secondary">
                    <span>Key: <strong className="font-mono text-ink">{prov.masked_api_key || '••••••••'}</strong></span>
                    {prov.api_base_url && (
                      <>
                        <span>•</span>
                        <span>Endpoint: <strong className="font-mono text-ink">{prov.api_base_url}</strong></span>
                      </>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2 self-end sm:self-center flex-wrap">
                  <Button
                    onClick={() => handleTest(prov.id)}
                    variant="secondary"
                    size="sm"
                    disabled={testingId === prov.id}
                    leftIcon={
                      testingId === prov.id ? (
                        <RefreshCw className="w-3.5 h-3.5 animate-spin text-violet" />
                      ) : (
                        <Zap className="w-3.5 h-3.5 text-amber-500" />
                      )
                    }
                  >
                    {testingId === prov.id ? 'Testing...' : 'Test Connection'}
                  </Button>
                  <Button
                    onClick={() => handleToggle(prov.id)}
                    variant="secondary"
                    size="sm"
                    leftIcon={prov.is_active ? <ToggleRight className="w-4 h-4 text-emerald-600" /> : <ToggleLeft className="w-4 h-4 text-ink-secondary" />}
                  >
                    {prov.is_active ? 'Disable' : 'Enable'}
                  </Button>
                  <Button
                    onClick={() => handleDelete(prov.id)}
                    variant="ghost"
                    size="sm"
                    className="text-ink-secondary hover:text-rose-700 hover:bg-rose-50"
                    leftIcon={<Trash2 className="w-4 h-4" />}
                  >
                    Remove
                  </Button>
                </div>
              </div>

              {testResults[prov.id] && (
                <div
                  className={`mt-3 p-2.5 rounded-lg text-xs flex items-center justify-between gap-2 ${
                    testResults[prov.id].healthy
                      ? 'bg-emerald-50 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/40'
                      : 'bg-rose-50 dark:bg-rose-950/30 text-rose-800 dark:text-rose-300 border border-rose-200 dark:border-rose-800/40'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    {testResults[prov.id].healthy ? (
                      <Check className="w-4 h-4 text-emerald-600 shrink-0" />
                    ) : (
                      <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                    )}
                    <span>{testResults[prov.id].message}</span>
                  </div>
                  <Badge variant={testResults[prov.id].healthy ? 'success' : 'error'} size="sm">
                    {testResults[prov.id].healthy ? 'Online' : 'Failed'}
                  </Badge>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      <AIBudgetCard />

      {/* Security & Privacy notice */}
      <div className="flex items-center gap-3 text-xs text-ink-secondary p-4 rounded-[9px] border border-violet/20 bg-violet-soft/50 shadow-xs">
        <Shield className="w-4 h-4 text-violet-deep dark:text-violet shrink-0" />
        <span>
          Secrets are encrypted at rest using AES-256 encryption. REVORA never exposes raw keys in responses or logs.
        </span>
      </div>

      {/* Add Provider Dialog */}
      <Dialog
        open={isAddOpen}
        onClose={() => setIsAddOpen(false)}
        title="Register AI Provider"
        description="Configure an LLM provider (Groq LPU, Google Gemini, Anthropic Claude, or OpenAI) for fast automated reviews."
      >
        <AIProviderForm
          isDefault={providers.length === 0}
          onCreated={handleCreated}
          onCancel={() => setIsAddOpen(false)}
        />
      </Dialog>
    </div>
  )
}
