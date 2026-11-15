import React from 'react'
import { cn } from '@/lib/utils'

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string
  options: { value: string; label: string }[]
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, label, options, ...props }, ref) => {
    return (
      <div className="w-full">
        {label && <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-wider">{label}</label>}
        <div className="relative">
          <select
            ref={ref}
            className={cn(
              'w-full h-10 rounded-[10px] bg-surface border border-border px-3.5 py-2 text-sm text-ink transition-all duration-150 shadow-[0_1px_2px_rgba(31,32,35,0.03)] appearance-none cursor-pointer',
              'focus:outline-none focus:border-violet-deep focus:ring-2 focus:ring-violet/25',
              'disabled:opacity-50 disabled:cursor-not-allowed disabled:bg-canvas',
              className
            )}
            {...props}
          >
            {options.map((opt) => (
              <option key={opt.value} value={opt.value} className="bg-surface text-ink py-1">
                {opt.label}
              </option>
            ))}
          </select>
          <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-3 text-ink-secondary">
            <svg className="h-4 w-4 fill-current" viewBox="0 0 20 20">
              <path d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" />
            </svg>
          </div>
        </div>
      </div>
    )
  }
)
Select.displayName = 'Select'
