import React, { useEffect, useId, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, ChevronDown, Circle, Rocket } from 'lucide-react'
import { cn } from '@/lib/utils'
import { onboardingApi } from '@/services/api'
import type { OnboardingStatus } from '@/types'

const COLLAPSED_KEY = 'revora:onboarding-checklist-collapsed'

function readCollapsed(): boolean {
  try {
    return window.localStorage.getItem(COLLAPSED_KEY) === '1'
  } catch {
    return false
  }
}

function writeCollapsed(collapsed: boolean): void {
  try {
    if (collapsed) window.localStorage.setItem(COLLAPSED_KEY, '1')
    else window.localStorage.removeItem(COLLAPSED_KEY)
  } catch {
    // Storage blocked (private mode, policy): the banner just starts expanded next time.
  }
}

/**
 * Getting Started checklist on the dashboard (Issue #145).
 *
 * Shown once onboarding is finished or skipped, until every item is done. Each item reflects real
 * data from the backend. If the status cannot be loaded, nothing is shown: the checklist is
 * guidance and must never get in the way of the dashboard.
 */
export const OnboardingChecklist: React.FC = () => {
  const panelId = useId()
  const [status, setStatus] = useState<OnboardingStatus | null>(null)
  const [collapsed, setCollapsed] = useState<boolean>(readCollapsed)

  useEffect(() => {
    let active = true
    onboardingApi
      .getStatus()
      .then((s) => active && setStatus(s))
      .catch(() => active && setStatus(null))
    return () => {
      active = false
    }
  }, [])

  if (!status || !status.completed || status.checklist_complete || status.checklist.length === 0) return null

  const done = status.checklist.filter((i) => i.done).length
  const total = status.checklist.length

  const toggle = () => {
    setCollapsed((c) => {
      writeCollapsed(!c)
      return !c
    })
  }

  return (
    <section
      aria-labelledby={`${panelId}-title`}
      className="rounded-[9px] border border-violet/30 bg-violet-soft/40 p-4 sm:p-5 space-y-3"
      data-testid="onboarding-checklist"
    >
      <div className="flex items-center gap-3">
        <Rocket className="w-5 h-5 text-violet-deep shrink-0" aria-hidden="true" />
        <div className="flex-1 min-w-0 space-y-1.5">
          <h2 id={`${panelId}-title`} className="text-sm font-semibold text-ink">
            Getting started
            <span className="ml-2 font-normal text-ink-secondary" data-testid="onboarding-checklist-count">
              {done}/{total} completed
            </span>
          </h2>
          <progress
            value={done}
            max={total}
            aria-labelledby={`${panelId}-title`}
            className="revora-progress w-full max-w-xs block"
          />
        </div>
        <button
          type="button"
          onClick={toggle}
          aria-expanded={!collapsed}
          aria-controls={`${panelId}-items`}
          className="shrink-0 inline-flex items-center gap-1 rounded-full px-3 min-h-9 text-xs font-semibold text-ink-secondary hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          {collapsed ? 'Show steps' : 'Hide steps'}
          <ChevronDown className={cn('w-4 h-4 transition-transform', !collapsed && 'rotate-180')} aria-hidden="true" />
        </button>
      </div>

      <ul id={`${panelId}-items`} hidden={collapsed} className="grid gap-2 sm:grid-cols-2">
        {status.checklist.map((item) => (
          <li key={item.id}>
            {item.done ? (
              <span className="flex items-center gap-2 text-sm text-ink-secondary">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" aria-hidden="true" />
                <span className="line-through">{item.label}</span>
                <span className="sr-only">(done)</span>
              </span>
            ) : (
              <Link
                to={item.href}
                className="flex items-center gap-2 text-sm font-medium text-ink hover:text-violet-deep underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded"
              >
                <Circle className="w-4 h-4 text-ink-secondary shrink-0" aria-hidden="true" />
                {item.label}
              </Link>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
