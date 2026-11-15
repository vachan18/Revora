import React from 'react'
import { cn } from '@/lib/utils'

export interface PageHeaderProps {
  title: string
  description?: string
  children?: React.ReactNode
  className?: string
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  title,
  description,
  children,
  className,
}) => {
  return (
    <div className={cn('flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-6 border-b border-border/80', className)}>
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">{title}</h1>
        {description && <p className="text-sm text-ink-secondary mt-1.5 leading-relaxed max-w-3xl">{description}</p>}
      </div>
      {children && <div className="flex items-center gap-3 shrink-0 flex-wrap">{children}</div>}
    </div>
  )
}
