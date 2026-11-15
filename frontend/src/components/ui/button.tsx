import React from 'react'
import { cn } from '@/lib/utils'

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger' | 'subtle' | 'violet'
  size?: 'sm' | 'md' | 'lg' | 'icon'
  isLoading?: boolean
  leftIcon?: React.ReactNode
  rightIcon?: React.ReactNode
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'primary', size = 'md', isLoading = false, leftIcon, rightIcon, children, disabled, ...props }, ref) => {
    const baseStyles = 'inline-flex items-center justify-center font-medium rounded-full transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-deep focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:opacity-50 disabled:cursor-not-allowed select-none active:scale-[0.98]'

    const variantStyles = {
      primary: 'bg-ink hover:bg-[#2E3036] dark:hover:bg-[#E4E0EC] text-canvas dark:text-canvas shadow-sm hover:shadow-[0_2px_8px_rgba(31,32,35,0.12)]',
      secondary: 'bg-surface hover:bg-violet-soft text-ink border border-border hover:border-border-hover shadow-[0_1px_2px_rgba(31,32,35,0.04)]',
      outline: 'bg-transparent hover:bg-violet-soft text-ink border border-border hover:border-violet/60',
      ghost: 'bg-transparent hover:bg-violet-soft text-ink-secondary hover:text-ink',
      danger: 'bg-red-50 text-red-700 hover:bg-red-100 border border-red-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800/60 dark:hover:bg-rose-950/70 shadow-sm',
      subtle: 'bg-violet-soft hover:bg-violet-soft/80 text-violet-deep dark:text-violet border border-violet/30',
      violet: 'bg-violet-deep hover:bg-[#6D28D9] dark:hover:bg-[#7C3AED] text-white shadow-sm hover:shadow-[0_2px_12px_rgba(124,58,237,0.3)]',
    }

    const sizeStyles = {
      sm: 'text-xs px-3 py-1.5 h-8 gap-1.5',
      md: 'text-xs sm:text-sm px-4 py-2 h-10 gap-2',
      lg: 'text-sm sm:text-base px-5 py-2.5 h-11 gap-2.5',
      icon: 'p-2 w-9 h-9',
    }

    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
        {...props}
      >
        {isLoading ? (
          <svg className="animate-spin -ml-0.5 mr-2 h-4 w-4 text-current" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
          </svg>
        ) : leftIcon ? (
          <span className="shrink-0">{leftIcon}</span>
        ) : null}
        {children}
        {rightIcon && !isLoading ? <span className="shrink-0">{rightIcon}</span> : null}
      </button>
    )
  }
)
Button.displayName = 'Button'
