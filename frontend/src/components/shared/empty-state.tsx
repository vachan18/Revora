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
    <div className={cn('flex flex-col items-center justify-center p-12 text-center border border-dashed border-border/80 rounded-xl bg-surface/40', className)}>
      {icon && (
        <div className="w-12 h-12 rounded-full bg-deep-navy border border-border flex items-center justify-center text-purple-highlight mb-4">
          {icon}
        </div>
      )}
      <h4 className="text-base font-semibold text-white mb-1">{title}</h4>
      <p className="text-sm text-muted max-w-sm mb-5 leading-relaxed">{description}</p>
      {actionLabel && onAction && (
        <Button onClick={onAction} variant="primary" size="sm">
          {actionLabel}
        </Button>
      )}
    </div>
  )
}

