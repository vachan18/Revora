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
    critical: {
      label: 'Critical',
      dot: 'bg-[#FF5A5F]',
      text: 'text-[#991B1B] dark:text-[#FCA5A5]',
      bg: 'bg-[#FEF2F2] border-[#FCA5A5] dark:bg-rose-950/40 dark:border-rose-800/60',
    },
    high: {
      label: 'High',
      dot: 'bg-[#F97316]',
      text: 'text-[#C2410C] dark:text-[#FDBA74]',
      bg: 'bg-[#FFF7ED] border-[#FDBA74] dark:bg-orange-950/40 dark:border-orange-800/60',
    },
    medium: {
      label: 'Medium',
      dot: 'bg-[#F59E0B]',
      text: 'text-[#B45309] dark:text-[#FCD34D]',
      bg: 'bg-[#FFFBEB] border-[#FCD34D] dark:bg-amber-950/40 dark:border-amber-800/60',
    },
    low: {
      label: 'Low',
      dot: 'bg-[#3B82F6]',
      text: 'text-[#1D4ED8] dark:text-[#93C5FD]',
      bg: 'bg-[#EFF6FF] border-[#93C5FD] dark:bg-blue-950/40 dark:border-blue-800/60',
    },
    info: {
      label: 'Info',
      dot: 'bg-[#6E6A7A] dark:bg-[#AAA5B8]',
      text: 'text-[#475569] dark:text-[#D4D0DE]',
      bg: 'bg-[#F8FAFC] border-[#E2E8F0] dark:bg-slate-900/60 dark:border-slate-800',
    },
  }

  const config = configs[severity] || configs.info

  return (
    <span className={cn('inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-xs font-semibold shadow-xs', config.bg, config.text, className)}>
      <span className={cn('w-1.5 h-1.5 rounded-full shrink-0', config.dot)} />
      {showLabel && <span>{config.label}</span>}
    </span>
  )
}
