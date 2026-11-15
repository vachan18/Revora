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
      text: 'text-[#991B1B]',
      bg: 'bg-[#FEF2F2] border-[#FCA5A5]',
    },
    high: {
      label: 'High',
      dot: 'bg-[#F97316]',
      text: 'text-[#C2410C]',
      bg: 'bg-[#FFF7ED] border-[#FDBA74]',
    },
    medium: {
      label: 'Medium',
      dot: 'bg-[#F59E0B]',
      text: 'text-[#B45309]',
      bg: 'bg-[#FFFBEB] border-[#FCD34D]',
    },
    low: {
      label: 'Low',
      dot: 'bg-[#3B82F6]',
      text: 'text-[#1D4ED8]',
      bg: 'bg-[#EFF6FF] border-[#93C5FD]',
    },
    info: {
      label: 'Info',
      dot: 'bg-[#6E6A7A]',
      text: 'text-[#475569]',
      bg: 'bg-[#F8FAFC] border-[#E2E8F0]',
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
