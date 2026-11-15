import React from 'react'
import { Card } from '@/components/ui/card'
import { cn } from '@/lib/utils'

export interface MetricCardProps {
  title: string
  value: string | number
  icon: React.ReactNode
  trend?: 'up' | 'down' | 'neutral'
  trendValue?: string
  description?: string
  className?: string
}

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  icon,
  trend,
  trendValue,
  description,
  className,
}) => {
  return (
    <Card className={cn('p-5 border-border bg-surface hover:border-primary/50 hover:shadow-md transition-all', className)}>
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold text-ink-secondary uppercase tracking-wider">{title}</span>
        <div className="p-2 rounded-[8px] bg-violet-soft border border-violet/25 text-violet-deep dark:text-violet flex items-center justify-center shadow-xs">
          {icon}
        </div>
      </div>
      <div className="mt-3 flex items-baseline gap-2.5">
        <span className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">{value}</span>
        {trendValue && (
          <span
            className={cn(
              'text-[11px] font-semibold px-2 py-0.5 rounded-full flex items-center gap-0.5',
              trend === 'up' && 'bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800/60',
              trend === 'down' && 'bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800/60',
              trend === 'neutral' && 'bg-canvas text-ink-secondary border border-border'
            )}
          >
            {trend === 'up' && '↑'}
            {trend === 'down' && '↓'}
            {trendValue}
          </span>
        )}
      </div>
      {description && <p className="mt-1 text-xs text-ink-secondary leading-relaxed">{description}</p>}
    </Card>
  )
}
