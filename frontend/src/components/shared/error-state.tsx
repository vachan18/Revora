import React from 'react'
import { AlertCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export interface ErrorStateProps {
  title?: string
  message: string
  onRetry?: () => void
  className?: string
}

export const ErrorState: React.FC<ErrorStateProps> = ({
  title = 'Something went wrong',
  message,
  onRetry,
  className,
}) => {
  return (
    <div className={cn('flex flex-col items-center justify-center p-8 text-center border border-rose-200 dark:border-rose-800/60 rounded-[9px] bg-rose-50/50 dark:bg-rose-950/20 shadow-xs', className)}>
      <div className="w-12 h-12 rounded-full bg-rose-100 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800/60 flex items-center justify-center text-rose-600 dark:text-rose-400 mb-3 shadow-xs">
        <AlertCircle className="w-6 h-6" />
      </div>
      <h4 className="text-sm font-bold text-ink mb-1">{title}</h4>
      <p className="text-xs text-ink-secondary max-w-sm mb-4 leading-relaxed">{message}</p>
      {onRetry && (
        <Button onClick={onRetry} variant="secondary" size="sm">
          Retry Action
        </Button>
      )}
    </div>
  )
}
