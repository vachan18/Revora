import React, { useEffect, useRef } from 'react'
import { RevoraLogoMark } from '@/components/ui/icons'
import { StepIndicator } from './step-indicator'

export interface OnboardingLayoutProps {
  title: string
  steps: string[]
  current: number
  heading: string
  description?: string
  children: React.ReactNode
  /** Back / Next / Skip controls under the step body. */
  footer: React.ReactNode
}

/**
 * Full-screen frame shared by the admin wizard and the member welcome tour (Issue #145).
 * Focus moves to the step heading on every step change so keyboard and screen-reader users land on
 * the new content instead of a button that no longer exists.
 */
export const OnboardingLayout: React.FC<OnboardingLayoutProps> = ({
  title,
  steps,
  current,
  heading,
  description,
  children,
  footer,
}) => {
  const headingRef = useRef<HTMLHeadingElement>(null)
  const firstRender = useRef(true)

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false
      return
    }
    headingRef.current?.focus()
  }, [current])

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <div className="mx-auto w-full max-w-3xl px-4 py-6 sm:py-10 space-y-6">
        <header className="flex items-center gap-3">
          <RevoraLogoMark className="w-7 h-7" aria-hidden="true" />
          <span className="text-sm font-semibold text-ink-secondary">{title}</span>
        </header>

        <StepIndicator steps={steps} current={current} />

        <main className="rounded-[12px] border border-border bg-surface shadow-card p-5 sm:p-8 space-y-6">
          <div className="space-y-1.5">
            <h1 ref={headingRef} tabIndex={-1} className="text-xl sm:text-2xl font-semibold text-ink outline-none">
              {heading}
            </h1>
            {description && <p className="text-sm text-ink-secondary leading-relaxed">{description}</p>}
          </div>
          {children}
        </main>

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">{footer}</div>
      </div>
    </div>
  )
}
