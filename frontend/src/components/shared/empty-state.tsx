import React from 'react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export interface EmptyStateProps {
  icon?: React.ReactNode
  title: string
  description: string
  actionLabel?: string
  onAction?: () => void
  className?: string
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon,
  title,
  description,
  actionLabel,
  onAction,
  className,
}) => {
  return (
    <div className={cn('flex flex-col items-center justify-center p-12 text-center border border-dashed border-border rounded-[9px] bg-surface shadow-xs', className)}>
      {icon && (
        <div className="w-14 h-14 rounded-full bg-violet-soft border border-violet/30 flex items-center justify-center text-violet-deep dark:text-violet mb-4 shadow-xs">
          {icon}
        </div>
      )}
      <h4 className="text-base font-bold text-ink mb-1.5 tracking-tight">{title}</h4>
      <p className="text-sm text-ink-secondary max-w-sm mb-6 leading-relaxed">{description}</p>
      {actionLabel && onAction && (
        <Button onClick={onAction} variant="primary" size="sm">
          {actionLabel}
        </Button>
      )}
    </div>
  )
}
