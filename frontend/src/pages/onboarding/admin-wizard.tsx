import React, { useCallback, useEffect, useId, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, CheckCircle2, ExternalLink, RefreshCw, XCircle } from 'lucide-react'
import { GithubFilledIcon } from '@/components/ui/icons'
import { OnboardingLayout } from '@/components/onboarding/onboarding-layout'
import { AIProviderForm } from '@/components/settings/ai-provider-form'
import { ErrorState } from '@/components/shared/error-state'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useUser } from '@/hooks/useUser'
import { readStepParam } from '@/lib/onboarding'
import { cn } from '@/lib/utils'
import { apiClient, integrationsApi, onboardingApi, organizationApi, settingsApi } from '@/services/api'
import type {
  ConfiguredAIProvider,
  GitHubInstallationSummary,
  GitHubIntegrationStatus,
  OnboardingStatus,
  ReviewPreset,
  TechStack,
} from '@/types'
import { DemoPrSimulator } from './demo-pr-simulator'

const STEPS = ['Workspace', 'AI provider', 'GitHub', 'Demo review']
const LAST_STEP = STEPS.length - 1

const TECH_STACK: { value: TechStack; label: string }[] = [
  { value: 'python', label: 'Python' },
  { value: 'typescript', label: 'TypeScript' },
  { value: 'javascript', label: 'JavaScript' },
  { value: 'go', label: 'Go' },
  { value: 'java', label: 'Java' },
  { value: 'rust', label: 'Rust' },
  { value: 'ruby', label: 'Ruby' },
  { value: 'csharp', label: 'C#' },
  { value: 'php', label: 'PHP' },
  { value: 'kotlin', label: 'Kotlin' },
]

const PRESETS: { value: ReviewPreset; label: string; description: string }[] = [
  {
    value: 'strict_security',
    label: 'Strict security',
    description: 'Flag every risky pattern. Best for regulated or security-sensitive code.',
  },
  { value: 'standard', label: 'Standard', description: 'Balanced coverage with fewer low-value comments.' },
  { value: 'high_speed', label: 'High speed', description: 'Only the issues that matter most, for fast-moving teams.' },
]

interface WorkspaceDraft {
  organizationName: string
  techStack: TechStack[]
  preset: ReviewPreset
}

type TestResult = { state: 'idle' } | { state: 'testing' } | { state: 'done'; healthy: boolean; message: string }

/** Admin setup wizard at /onboarding (Issue #145). */
export const AdminOnboardingWizard: React.FC = () => {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { refreshUser } = useUser()
  const formId = useId()

  const [status, setStatus] = useState<OnboardingStatus | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [step, setStep] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  // Every step's draft lives here, so moving Back and Next never loses what was entered.
  const [workspace, setWorkspace] = useState<WorkspaceDraft>({ organizationName: '', techStack: [], preset: 'standard' })
  const [nameError, setNameError] = useState<string | null>(null)
  const [provider, setProvider] = useState<ConfiguredAIProvider | null>(null)
  const [testResult, setTestResult] = useState<TestResult>({ state: 'idle' })

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const next = await onboardingApi.getStatus()
      setStatus(next)
      const deepLink = readStepParam(searchParams.get('step'), STEPS.length)
      // A user without a workspace always starts at the workspace step.
      setStep(next.needs_workspace ? 0 : (deepLink ?? Math.min(next.current_step, LAST_STEP)))
      if (!next.needs_workspace) {
        const org = await organizationApi.getMine().catch(() => null)
        if (org) setWorkspace((w) => (w.organizationName ? w : { ...w, organizationName: org.name }))
      }
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : 'Could not load your setup progress.')
    }
  }, [searchParams])

  useEffect(() => {
    void load()
  }, [load])

  const goTo = async (next: number) => {
    setError(null)
    setStep(next)
    try {
      setStatus(await onboardingApi.saveStep(next))
      setNotice(null)
    } catch {
      // Progress is a convenience; the user keeps going and is told it was not saved.
      setNotice('Your progress could not be saved. You can keep going.')
    }
  }

  const leave = async (skipped: boolean) => {
    setBusy(true)
    setError(null)
    try {
      await onboardingApi.complete(skipped)
      await refreshUser()
      navigate('/dashboard', { replace: true })
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not finish setup. Please try again.')
      setBusy(false)
    }
  }

  const submitWorkspace = async (e?: React.FormEvent) => {
    e?.preventDefault()
    const name = workspace.organizationName.trim()
    if (!name) {
      setNameError('Enter a name for your workspace.')
      document.getElementById(`${formId}-org`)?.focus()
      return
    }
    setBusy(true)
    setError(null)
    try {
      const result = await onboardingApi.setupWorkspace({
        organization_name: name,
        tech_stack: workspace.techStack,
        review_preset: workspace.preset,
      })
      if (result.session) {
        // The new organization is carried in the session, so the in-memory token is replaced too.
        apiClient.setToken(result.session.access_token)
        await refreshUser()
      }
      setStatus((s) => (s ? { ...s, needs_workspace: false } : s))
      await goTo(1)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not save your workspace.')
    } finally {
      setBusy(false)
    }
  }

  const testConnection = async () => {
    if (!provider) return
    setTestResult({ state: 'testing' })
    try {
      const res = await settingsApi.testAiProvider(provider.id)
      setTestResult({ state: 'done', healthy: res.healthy, message: res.message })
    } catch (err: unknown) {
      setTestResult({
        state: 'done',
        healthy: false,
        message: err instanceof Error ? err.message : 'Connection check failed.',
      })
    }
  }

  if (loadError) {
    return (
      <div className="min-h-screen bg-canvas p-4 flex items-center justify-center">
        <ErrorState title="Setup is unavailable" message={loadError} onRetry={() => void load()} />
      </div>
    )
  }
  if (!status) {
    return (
      <div className="min-h-screen bg-canvas flex items-center justify-center" role="status" aria-label="Loading setup">
        <span className="w-6 h-6 rounded-full border-2 border-violet-500 border-t-transparent animate-spin" />
      </div>
    )
  }

  const canSkip = !status.needs_workspace
  const providerDone = Boolean(provider) || status.checklist.some((i) => i.id === 'ai_provider' && i.done)

  const headings = [
    {
      heading: 'Set up your workspace',
      description: 'Name your workspace and tell REVORA what you build, so reviews match your stack.',
    },
    {
      heading: 'Connect an AI review engine',
      description: 'Pick the model that reviews your pull requests. Your key is encrypted at rest and never shown again.',
    },
    {
      heading: 'Connect GitHub',
      description: 'Install the REVORA GitHub App on your account or organization, then choose repositories.',
    },
    {
      heading: 'See REVORA review a pull request',
      description: 'A sample pull request with a deliberate SQL injection, reviewed by the real static engine.',
    },
  ]

  const footer = (
    <>
      <div>
        {canSkip && (
          <Button variant="ghost" size="sm" onClick={() => void leave(true)} disabled={busy}>
            Skip to dashboard
          </Button>
        )}
      </div>
      <div className="flex items-center gap-2 justify-end">
        {step > 0 && (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void goTo(step - 1)}
            disabled={busy}
            leftIcon={<ArrowLeft className="w-4 h-4" />}
          >
            Back
          </Button>
        )}
        {step === 0 ? (
          <Button type="submit" form={`${formId}-workspace`} size="sm" isLoading={busy} rightIcon={<ArrowRight className="w-4 h-4" />}>
            Save and continue
          </Button>
        ) : step < LAST_STEP ? (
          <Button size="sm" onClick={() => void goTo(step + 1)} disabled={busy} rightIcon={<ArrowRight className="w-4 h-4" />}>
            {step === 1 && !providerDone ? 'Do this later' : 'Continue'}
          </Button>
        ) : (
          <Button size="sm" onClick={() => void leave(false)} isLoading={busy}>
            Finish setup
          </Button>
        )}
      </div>
    </>
  )

  return (
    <OnboardingLayout
      title="Workspace setup"
      steps={STEPS}
      current={step}
      heading={headings[step].heading}
      description={headings[step].description}
      footer={footer}
    >
      {error && (
        <p role="alert" className="text-sm font-medium text-red-600">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="text-xs text-ink-secondary">
          {notice}
        </p>
      )}

      {step === 0 && (
        <form id={`${formId}-workspace`} onSubmit={(e) => void submitWorkspace(e)} className="space-y-6" noValidate>
          <div className="space-y-1.5">
            <label htmlFor={`${formId}-org`} className="block text-sm font-semibold text-ink">
              Workspace name <span aria-hidden="true">*</span>
            </label>
            <Input
              id={`${formId}-org`}
              name="organization_name"
              value={workspace.organizationName}
              onChange={(e) => {
                setWorkspace((w) => ({ ...w, organizationName: e.target.value }))
                if (nameError) setNameError(null)
              }}
              maxLength={100}
              required
              autoComplete="organization"
              aria-invalid={nameError ? true : undefined}
              aria-describedby={`${formId}-org-hint`}
              error={nameError ?? undefined}
            />
            <p id={`${formId}-org-hint`} className="text-xs text-ink-secondary">
              Usually your company or team name. Up to 100 characters.
            </p>
          </div>

          <fieldset className="space-y-2">
            <legend className="text-sm font-semibold text-ink">Primary tech stack</legend>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {TECH_STACK.map((t) => {
                const checked = workspace.techStack.includes(t.value)
                return (
                  <label
                    key={t.value}
                    className={cn(
                      'flex items-center gap-2 min-h-11 px-3 rounded-[8px] border text-sm cursor-pointer has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary',
                      checked ? 'border-violet-deep bg-violet-soft text-ink' : 'border-border text-ink-secondary',
                    )}
                  >
                    <input
                      type="checkbox"
                      name="tech_stack"
                      value={t.value}
                      checked={checked}
                      onChange={() =>
                        setWorkspace((w) => ({
                          ...w,
                          techStack: checked ? w.techStack.filter((v) => v !== t.value) : [...w.techStack, t.value],
                        }))
                      }
                      className="accent-violet-600"
                    />
                    {t.label}
                  </label>
                )
              })}
            </div>
          </fieldset>

          <fieldset className="space-y-2">
            <legend className="text-sm font-semibold text-ink">Review strictness</legend>
            <div className="grid gap-2 sm:grid-cols-3">
              {PRESETS.map((p) => (
                <label
                  key={p.value}
                  className={cn(
                    'flex gap-3 p-3 rounded-[8px] border cursor-pointer has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary',
                    workspace.preset === p.value ? 'border-violet-deep bg-violet-soft' : 'border-border',
                  )}
                >
                  <input
                    type="radio"
                    name="review_preset"
                    value={p.value}
                    checked={workspace.preset === p.value}
                    onChange={() => setWorkspace((w) => ({ ...w, preset: p.value }))}
                    className="mt-1 accent-violet-600"
                  />
                  <span className="space-y-0.5">
                    <span className="block text-sm font-semibold text-ink">{p.label}</span>
                    <span className="block text-xs text-ink-secondary">{p.description}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
        </form>
      )}

      {step === 1 &&
        (provider ? (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-sm text-ink">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" aria-hidden="true" />
              Saved <span className="font-semibold capitalize">{provider.provider_name}</span>
              <span className="font-mono text-xs">{provider.model_name}</span>
              <span className="text-xs text-ink-secondary">
                key <span className="font-mono">{provider.masked_api_key}</span>
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void testConnection()}
                isLoading={testResult.state === 'testing'}
                leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
              >
                Test connection
              </Button>
              <p role="status" className="text-sm">
                {testResult.state === 'done' && (
                  <span className={cn('flex items-center gap-1.5', testResult.healthy ? 'text-emerald-600' : 'text-red-600')}>
                    {testResult.healthy ? (
                      <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                    ) : (
                      <XCircle className="w-4 h-4" aria-hidden="true" />
                    )}
                    {testResult.healthy ? 'Connection works' : 'Connection failed'}: {testResult.message}
                  </span>
                )}
              </p>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {providerDone && (
              <p className="text-sm text-ink-secondary flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" aria-hidden="true" />
                Your workspace already has an AI provider. You can add another or continue.
              </p>
            )}
            <AIProviderForm
              isDefault={!providerDone}
              submitLabel="Save provider"
              onCreated={(p) => {
                setProvider(p)
                setTestResult({ state: 'idle' })
              }}
            />
          </div>
        ))}

      {step === 2 && <GitHubStep />}

      {step === 3 && <DemoPrSimulator />}
    </OnboardingLayout>
  )
}

const GitHubStep: React.FC = () => {
  const [gh, setGh] = useState<GitHubIntegrationStatus | null>(null)
  const [installations, setInstallations] = useState<GitHubInstallationSummary[] | null>(null)
  const [checking, setChecking] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    integrationsApi
      .getGithubStatus()
      .then((s) => active && setGh(s))
      .catch((err: unknown) => active && setError(err instanceof Error ? err.message : 'Could not load GitHub status.'))
    return () => {
      active = false
    }
  }, [])

  const checkInstallation = async () => {
    setChecking(true)
    setError(null)
    setMessage(null)
    try {
      const found = await integrationsApi.listInstallations()
      setInstallations(found)
      if (found.length === 0) {
        setMessage('No installation found yet. Finish installing the app on GitHub, then check again.')
        return
      }
      let synced = 0
      for (const inst of found) {
        synced += (await integrationsApi.syncInstallation(inst.installation_id)).synced_count
      }
      setMessage(`Connected ${found.length} ${found.length === 1 ? 'installation' : 'installations'} and synced ${synced} ${synced === 1 ? 'repository' : 'repositories'}.`)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not check the installation.')
    } finally {
      setChecking(false)
    }
  }

  if (error && !gh) {
    return <ErrorState title="GitHub status unavailable" message={error} />
  }
  if (!gh) {
    return (
      <p role="status" className="text-sm text-ink-secondary">
        Checking GitHub configuration…
      </p>
    )
  }
  if (!gh.install_url) {
    return (
      <div className="rounded-[9px] border border-border p-4 space-y-2 text-sm">
        <p className="font-semibold text-ink">The GitHub App is not configured on this REVORA server yet.</p>
        <p className="text-ink-secondary">
          Your administrator needs to set <code className="font-mono text-xs">GITHUB_APP_SLUG</code> and the GitHub App
          credentials. You can skip this step and connect repositories later from Repositories.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <a
          href={gh.install_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 h-9 px-4 rounded-full bg-ink text-canvas text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <GithubFilledIcon className="w-4 h-4" aria-hidden="true" />
          Install GitHub App
          <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="sr-only">(opens in a new tab)</span>
        </a>
        <Button variant="secondary" size="sm" onClick={() => void checkInstallation()} isLoading={checking}>
          I&apos;ve installed it: check now
        </Button>
      </div>
      <p className="text-xs text-ink-secondary">
        On GitHub, choose the account and the repositories REVORA should review. Then come back here.
      </p>
      <div role="status" className="text-sm">
        {message && <p className={installations?.length ? 'text-emerald-600' : 'text-ink-secondary'}>{message}</p>}
        {error && <p className="text-red-600">{error}</p>}
      </div>
    </div>
  )
}
