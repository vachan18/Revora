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
    <Card className={cn('p-5 border-border/80 bg-surface/90 hover:border-purple-highlight/30 transition-all', className)}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-muted uppercase tracking-wider">{title}</span>
        <div className="p-2 rounded-lg bg-deep-navy border border-border text-purple-highlight">
          {icon}
        </div>
      </div>
      <div className="mt-3 flex items-baseline gap-2">
        <span className="text-2xl font-bold tracking-tight text-white">{value}</span>
        {trendValue && (
          <span
            className={cn(
              'text-xs font-medium flex items-center gap-0.5',
              trend === 'up' && 'text-success',
              trend === 'down' && 'text-error',
              trend === 'neutral' && 'text-muted'
            )}
          >
            {trend === 'up' && '↑'}
            {trend === 'down' && '↓'}
            {trendValue}
          </span>
        )}
      </div>
      {description && <p className="mt-1 text-xs text-muted/80">{description}</p>}
    </Card>
  )
}

