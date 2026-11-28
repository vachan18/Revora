import React, { useCallback, useEffect, useId, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, BadgeCheck, GitPullRequest, MessageSquareCode, Sparkles, Users } from 'lucide-react'
import { OnboardingLayout } from '@/components/onboarding/onboarding-layout'
import { ErrorState } from '@/components/shared/error-state'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useUser } from '@/hooks/useUser'
import { GITHUB_LOGIN_PATTERN, readStepParam } from '@/lib/onboarding'
import { onboardingApi, organizationApi, repositoryApi } from '@/services/api'
import { getUserDisplayName, type OrganizationMember, type OrganizationSummary } from '@/types'
import { DemoPrSimulator } from './demo-pr-simulator'

const STEPS = ['Your team', 'GitHub account', 'Review tour']
const LAST_STEP = STEPS.length - 1

/** Member and viewer welcome tour at /welcome (Issue #145). */
export const MemberWelcome: React.FC = () => {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { user, refreshUser } = useUser()
  const [step, setStep] = useState(0)
  const [ready, setReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    onboardingApi
      .getStatus()
      .then((status) => {
        if (!active) return
        const deepLink = readStepParam(searchParams.get('step'), STEPS.length)
        setStep(deepLink ?? Math.min(status.current_step, LAST_STEP))
      })
      .catch(() => {
        // Progress is a convenience: without it the tour simply starts at the beginning.
      })
      .finally(() => active && setReady(true))
    return () => {
      active = false
    }
  }, [searchParams])

  const goTo = (next: number) => {
    setError(null)
    setStep(next)
    onboardingApi.saveStep(next).catch(() => {
      // Not fatal; the user can still finish the tour.
    })
  }

  const leave = async (skipped: boolean) => {
    setBusy(true)
    setError(null)
    try {
      await onboardingApi.complete(skipped)
      await refreshUser()
      navigate('/dashboard', { replace: true })
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not finish the tour. Please try again.')
      setBusy(false)
    }
  }

  if (!ready) {
    return (
      <div className="min-h-screen bg-canvas flex items-center justify-center" role="status" aria-label="Loading welcome tour">
        <span className="w-6 h-6 rounded-full border-2 border-violet-500 border-t-transparent animate-spin" />
      </div>
    )
  }

  const headings = [
    { heading: 'Welcome to your team on REVORA', description: 'Here is who you work with and what REVORA reviews.' },
    {
      heading: 'Link your GitHub account',
      description: 'REVORA uses your GitHub username to attribute pull requests and review comments to you.',
    },
    {
      heading: 'How reviews work',
      description: 'A 60-second look at a review on a sample pull request.',
    },
  ]

  const footer = (
    <>
      <div>
        <Button variant="ghost" size="sm" onClick={() => void leave(true)} disabled={busy}>
          Skip to dashboard
        </Button>
      </div>
      <div className="flex items-center gap-2 justify-end">
        {step > 0 && (
          <Button variant="secondary" size="sm" onClick={() => goTo(step - 1)} disabled={busy} leftIcon={<ArrowLeft className="w-4 h-4" />}>
            Back
          </Button>
        )}
        {step < LAST_STEP ? (
          <Button size="sm" onClick={() => goTo(step + 1)} disabled={busy} rightIcon={<ArrowRight className="w-4 h-4" />}>
            Continue
          </Button>
        ) : (
          <Button size="sm" onClick={() => void leave(false)} isLoading={busy}>
            Finish tour
          </Button>
        )}
      </div>
    </>
  )

  return (
    <OnboardingLayout
      title="Welcome"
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
      {step === 0 && <TeamStep currentUserId={user?.id ?? null} organizationId={user?.organization_id ?? null} />}
      {step === 1 && (
        <GithubLinkStep
          login={user?.github_login ?? null}
          verified={user?.github_login_verified ?? false}
          onLinked={refreshUser}
        />
      )}
      {step === 2 && <TourStep />}
    </OnboardingLayout>
  )
}

type TeamData = { org: OrganizationSummary | null; members: OrganizationMember[]; repos: { id: string; full_name: string }[] }

const TeamStep: React.FC<{ currentUserId: string | null; organizationId: string | null }> = ({
  currentUserId,
  organizationId,
}) => {
  const [data, setData] = useState<TeamData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    setError(null)
    if (!organizationId) {
      // Not in an organization yet (e.g. an invitation not accepted): nothing to load, not an error.
      setData({ org: null, members: [], repos: [] })
      return
    }
    Promise.all([
      organizationApi.getMine(),
      organizationApi.listMembers(),
      repositoryApi.list({ page: 1, page_size: 10 }),
    ])
      .then(([org, members, repos]) => {
        if (!active) return
        setData({
          org,
          members: members.filter((m) => m.is_active),
          repos: repos.items.map((r) => ({ id: r.id, full_name: r.full_name })),
        })
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : 'Could not load your team.')
      })
    return () => {
      active = false
    }
  }, [attempt, organizationId])

  if (error) return <ErrorState message={error} onRetry={() => setAttempt((n) => n + 1)} />
  if (!data) {
    return (
      <p role="status" className="text-sm text-ink-secondary">
        Loading your team…
      </p>
    )
  }
  if (!data.org) {
    return (
      <p className="text-sm text-ink-secondary">
        You are not part of an organization yet. Ask an admin to invite you; your team and repositories will show up here.
      </p>
    )
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <section aria-labelledby="team-members" className="rounded-[9px] border border-border p-4 space-y-3">
        <h2 id="team-members" className="text-sm font-semibold text-ink flex items-center gap-2">
          <Users className="w-4 h-4 text-violet-deep" aria-hidden="true" />
          {data.org.name} · {data.members.length} {data.members.length === 1 ? 'member' : 'members'}
        </h2>
        <ul className="space-y-1.5 text-sm">
          {data.members.slice(0, 8).map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-2">
              <span className="truncate text-ink">
                {getUserDisplayName(m)}
                {m.id === currentUserId && <span className="text-ink-secondary"> (you)</span>}
              </span>
              <span className="text-xs capitalize text-ink-secondary">{m.role}</span>
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="team-repos" className="rounded-[9px] border border-border p-4 space-y-3">
        <h2 id="team-repos" className="text-sm font-semibold text-ink flex items-center gap-2">
          <GitPullRequest className="w-4 h-4 text-violet-deep" aria-hidden="true" />
          Repositories REVORA reviews
        </h2>
        {data.repos.length === 0 ? (
          <p className="text-sm text-ink-secondary">No repositories are connected yet. Your admin adds them from Repositories.</p>
        ) : (
          <ul className="space-y-1.5 text-sm font-mono">
            {data.repos.map((r) => (
              <li key={r.id} className="truncate text-ink">
                {r.full_name}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

const GithubLinkStep: React.FC<{ login: string | null; verified: boolean; onLinked: () => Promise<unknown> }> = ({
  login,
  verified,
  onLinked,
}) => {
  const id = useId()
  const [value, setValue] = useState(login ?? '')
  const [fieldError, setFieldError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  const validate = useCallback((raw: string): string | null => {
    const candidate = raw.trim().replace(/^@/, '')
    if (!candidate) return 'Enter your GitHub username.'
    if (!GITHUB_LOGIN_PATTERN.test(candidate)) {
      return 'Use letters, numbers and single hyphens only (up to 39 characters, no leading or trailing hyphen).'
    }
    return null
  }, [])

  if (verified && login) {
    return (
      <p className="flex items-center gap-2 text-sm text-ink">
        <BadgeCheck className="w-5 h-5 text-emerald-600" aria-hidden="true" />
        Linked to <span className="font-mono font-semibold">@{login}</span>, verified through GitHub sign-in.
      </p>
    )
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    const problem = validate(value)
    setFieldError(problem)
    setSaved(false)
    if (problem) {
      document.getElementById(`${id}-login`)?.focus()
      return
    }
    setSaving(true)
    try {
      await onboardingApi.linkGithub(value.trim().replace(/^@/, ''))
      await onLinked()
      setSaved(true)
    } catch (err: unknown) {
      setFieldError(err instanceof Error ? err.message : 'Could not link your GitHub account.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="space-y-3 max-w-md" noValidate>
      <label htmlFor={`${id}-login`} className="block text-sm font-semibold text-ink">
        GitHub username
      </label>
      <Input
        id={`${id}-login`}
        name="github_login"
        value={value}
        onChange={(e) => {
          setValue(e.target.value)
          if (fieldError) setFieldError(null)
          setSaved(false)
        }}
        onBlur={() => value && setFieldError(validate(value))}
        placeholder="octocat"
        autoComplete="username"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        maxLength={40}
        aria-invalid={fieldError ? true : undefined}
        aria-describedby={`${id}-hint`}
        error={fieldError ?? undefined}
      />
      <p id={`${id}-hint`} className="text-xs text-ink-secondary">
        Signing in with GitHub verifies this automatically. A username entered here is saved as unverified.
      </p>
      <div className="flex items-center gap-3">
        <Button type="submit" size="sm" variant="secondary" isLoading={saving}>
          {login ? 'Update username' : 'Link account'}
        </Button>
        <p role="status" className="text-sm text-emerald-600">
          {saved ? 'GitHub username saved.' : ''}
        </p>
      </div>
    </form>
  )
}

const TOUR_POINTS = [
  {
    icon: GitPullRequest,
    title: 'Reviews start on their own',
    body: 'Open or update a pull request in a connected repository and REVORA reviews the changes.',
  },
  {
    icon: MessageSquareCode,
    title: 'Comments land on the exact line',
    body: 'Each finding appears inline on the changed line, with severity, rule and an explanation.',
  },
  {
    icon: Sparkles,
    title: 'Fixes are proposals, not surprises',
    body: 'Suggested fixes are shown for you to review. Nothing is applied until you choose to apply it.',
  },
]

const TourStep: React.FC = () => (
  <div className="space-y-5">
    <ul className="grid gap-3 sm:grid-cols-3">
      {TOUR_POINTS.map(({ icon: Icon, title, body }) => (
        <li key={title} className="rounded-[9px] border border-border p-3 space-y-1">
          <Icon className="w-4 h-4 text-violet-deep" aria-hidden="true" />
          <p className="text-sm font-semibold text-ink">{title}</p>
          <p className="text-xs text-ink-secondary leading-relaxed">{body}</p>
        </li>
      ))}
    </ul>
    <DemoPrSimulator />
  </div>
)
