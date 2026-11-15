import React, { useEffect } from 'react'
import { cn } from '@/lib/utils'

export interface DialogProps {
  open: boolean
  onClose: () => void
  title?: string
  description?: string
  children: React.ReactNode
  className?: string
  theme?: 'dark' | 'light'
}

export const Dialog: React.FC<DialogProps> = ({
  open,
  onClose,
  title,
  description,
  children,
  className,
  theme,
}) => {
  useEffect(() => {
    if (!open) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, onClose])

  if (!open) return null

  const isDark = theme === 'dark'

  return (
    <div
      className={cn(
        'fixed inset-0 z-50 flex items-center justify-center p-4 backdrop-blur-xs animate-in fade-in duration-150',
        isDark ? 'bg-black/70' : 'bg-ink/40'
      )}
    >
      <div
        className="fixed inset-0"
        onClick={onClose}
        aria-hidden="true"
      />
      <div
        role="dialog"
        aria-modal="true"
        className={cn(
          'relative z-10 w-full max-w-lg sm:min-w-[460px] rounded-2xl border p-6 shadow-2xl transition-all',
          isDark
            ? 'border-[#34313F] bg-[#191920] text-[#F4F2F8]'
            : 'border-border bg-surface text-ink',
          className
        )}
      >
        <div className="flex items-start justify-between mb-4">
          <div>
            {title && (
              <h3
                className={cn(
                  'text-lg font-bold tracking-tight',
                  isDark ? 'text-[#F4F2F8]' : 'text-ink'
                )}
              >
                {title}
              </h3>
            )}
            {description && (
              <p
                className={cn(
                  'text-xs mt-1 leading-relaxed',
                  isDark ? 'text-[#AAA5B8]' : 'text-ink-secondary'
                )}
              >
                {description}
              </p>
            )}
          </div>
          <button
            onClick={onClose}
            className={cn(
              'rounded-full p-1.5 transition-colors cursor-pointer',
              isDark
                ? 'text-[#AAA5B8] hover:text-[#F4F2F8] hover:bg-white/10'
                : 'text-ink-secondary hover:text-ink hover:bg-violet-soft'
            )}
            aria-label="Close dialog"
          >
            ✕
          </button>
        </div>
        <div>{children}</div>
      </div>
    </div>
  )
}
