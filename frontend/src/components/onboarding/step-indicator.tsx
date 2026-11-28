import React from 'react'
import { Check } from 'lucide-react'
import { cn } from '@/lib/utils'

export interface StepIndicatorProps {
  steps: string[]
  /** 0-based index of the step on screen. */
  current: number
}

/** Ordered list of wizard steps; the active one carries aria-current="step". */
export const StepIndicator: React.FC<StepIndicatorProps> = ({ steps, current }) => (
  <nav aria-label="Setup progress">
    <p className="text-xs font-semibold text-ink-secondary sm:hidden">
      Step {current + 1} of {steps.length}: <span className="text-ink">{steps[current]}</span>
    </p>
    <ol className="hidden sm:flex items-center gap-2" data-testid="step-indicator">
      {steps.map((label, idx) => {
        const done = idx < current
        const active = idx === current
        return (
          <li
            key={label}
            aria-current={active ? 'step' : undefined}
            className="flex items-center gap-2 min-w-0 flex-1 last:flex-none"
          >
            <span
              className={cn(
                'flex items-center justify-center w-6 h-6 shrink-0 rounded-full text-[11px] font-bold border',
                done && 'bg-violet-deep border-violet-deep text-white',
                active && 'border-violet-deep text-violet-deep bg-violet-soft',
                !done && !active && 'border-border text-ink-secondary',
              )}
            >
              {done ? <Check className="w-3.5 h-3.5" aria-hidden="true" /> : idx + 1}
            </span>
            <span
              className={cn(
                'text-xs font-semibold truncate',
                active ? 'text-ink' : 'text-ink-secondary',
              )}
            >
              {label}
              {done && <span className="sr-only"> (completed)</span>}
            </span>
            {idx < steps.length - 1 && <span aria-hidden="true" className="hidden md:block h-px flex-1 bg-border" />}
          </li>
        )
      })}
    </ol>
  </nav>
)
