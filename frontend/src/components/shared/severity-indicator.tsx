import React from 'react'
import { cn } from '@/lib/utils'
import type { Severity } from '@/types'

export interface SeverityIndicatorProps {
  severity: Severity
  showLabel?: boolean
  className?: string
}

export const SeverityIndicator: React.FC<SeverityIndicatorProps> = ({
  severity,
  showLabel = true,
  className,
}) => {
  const configs: Record<Severity, { label: string; dot: string; text: string; bg: string }> = {
    critical: { label: 'Critical', dot: 'bg-severity-critical shadow-[0_0_8px_rgba(239,68,68,0.5)]', text: 'text-error', bg: 'bg-error/10 border-error/20' },
    high: { label: 'High', dot: 'bg-severity-high shadow-[0_0_8px_rgba(249,115,22,0.4)]', text: 'text-warning', bg: 'bg-warning/10 border-warning/20' },
    medium: { label: 'Medium', dot: 'bg-severity-medium', text: 'text-warning/90', bg: 'bg-warning/10 border-warning/20' },
    low: { label: 'Low', dot: 'bg-severity-low', text: 'text-info', bg: 'bg-info/10 border-info/20' },
    info: { label: 'Info', dot: 'bg-severity-info', text: 'text-muted', bg: 'bg-surface border-border' },
  }

  const config = configs[severity] || configs.info

  return (
    <span className={cn('inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full border text-xs font-medium', config.bg, config.text, className)}>
      <span className={cn('w-1.5 h-1.5 rounded-full', config.dot)} />
      {showLabel && <span>{config.label}</span>}
    </span>
  )
}

