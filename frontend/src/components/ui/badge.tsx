import React from 'react'
import { cn } from '@/lib/utils'

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'secondary' | 'outline' | 'success' | 'warning' | 'error' | 'info' | 'violet' | 'mint'
  size?: 'sm' | 'md'
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant = 'default',
  size = 'sm',
  children,
  ...props
}) => {
  const baseStyles = 'inline-flex items-center font-medium rounded-full whitespace-nowrap transition-colors'

  const sizeStyles = {
    sm: 'text-[11px] px-2.5 py-0.5 tracking-tight',
    md: 'text-xs px-3 py-1 tracking-tight',
  }

  const variantStyles = {
    default: 'bg-[#1A1B1D] text-ink border border-border/80 font-medium',
    secondary: 'bg-canvas text-ink-secondary border border-border',
    outline: 'border border-border text-ink bg-transparent',
    success: 'bg-emerald-950/40 text-emerald-300 border border-emerald-800/60 font-medium',
    warning: 'bg-amber-950/40 text-amber-300 border border-amber-800/60 font-medium',
    error: 'bg-rose-950/40 text-rose-300 border border-rose-800/60 font-medium',
    info: 'bg-blue-950/40 text-blue-300 border border-blue-800/60 font-medium',
    violet: 'bg-violet-soft text-violet-deep dark:text-violet border border-violet/30 font-semibold',
    mint: 'bg-teal-950/40 text-[#8FE5D9] border border-teal-800/60 font-semibold',
  }

  return (
    <span className={cn(baseStyles, sizeStyles[size], variantStyles[variant], className)} {...props}>
      {children}
    </span>
  )
}
