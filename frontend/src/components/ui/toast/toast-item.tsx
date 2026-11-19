import React from 'react'
import {
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Info,
  ShieldAlert,
  X,
  ExternalLink,
} from 'lucide-react'
import type { Toast, ToastVariant } from '@/types/toast'

interface ToastItemProps {
  toast: Toast
  onDismiss: (id: string) => void
}

const VARIANT_CONFIG: Record<
  ToastVariant,
  {
    icon: React.ReactNode
    borderClass: string
    badgeClass: string
    bgClass: string
    accentClass: string
  }
> = {
  success: {
    icon: <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />,
    borderClass: 'border-emerald-500/40 dark:border-emerald-500/30',
    badgeClass: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20',
    bgClass: 'bg-surface shadow-card',
    accentClass: 'text-emerald-600 dark:text-emerald-400',
  },
  info: {
    icon: <Info className="w-4 h-4 text-violet-deep shrink-0" />,
    borderClass: 'border-violet-deep/30 dark:border-violet/30',
    badgeClass: 'bg-violet-deep/10 text-violet-deep dark:text-violet border-violet-deep/20',
    bgClass: 'bg-surface shadow-card',
    accentClass: 'text-violet-deep dark:text-violet',
  },
  warning: {
    icon: <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" />,
    borderClass: 'border-amber-500/40 dark:border-amber-500/30',
    badgeClass: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20',
    bgClass: 'bg-surface shadow-card',
    accentClass: 'text-amber-600 dark:text-amber-400',
  },
  error: {
    icon: <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />,
    borderClass: 'border-rose-500/40 dark:border-rose-500/30',
    badgeClass: 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20',
    bgClass: 'bg-surface shadow-card',
    accentClass: 'text-rose-600 dark:text-rose-400',
  },
  critical: {
    icon: <ShieldAlert className="w-5 h-5 text-rose-500 animate-pulse shrink-0" />,
    borderClass: 'border-rose-600 dark:border-rose-500 ring-1 ring-rose-500/40',
    badgeClass: 'bg-rose-600 text-white font-bold',
    bgClass: 'bg-surface shadow-2xl',
    accentClass: 'text-rose-600 dark:text-rose-400',
  },
}

export const ToastItem: React.FC<ToastItemProps> = ({ toast, onDismiss }) => {
  const config = VARIANT_CONFIG[toast.variant]
  const isCritical = toast.variant === 'critical'

  const handleAction = () => {
    if (toast.action?.onClick) {
      toast.action.onClick()
    }
    if (toast.action?.href) {
      window.location.href = toast.action.href
    }
    onDismiss(toast.id)
  }

  return (
    <div
      role={isCritical ? 'alert' : 'status'}
      aria-live={isCritical ? 'assertive' : 'polite'}
      className={`pointer-events-auto w-full max-w-sm rounded-xl border p-4 transition-all duration-200 animate-in slide-in-from-bottom-2 fade-in ${config.bgClass} ${config.borderClass}`}
    >
      <div className="flex items-start gap-3">
        <div className="pt-0.5">{config.icon}</div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h4 className="text-xs font-bold text-ink leading-tight truncate">
              {toast.title}
            </h4>

            {toast.count && toast.count > 1 && (
              <span className="px-1.5 py-0.2 rounded-full text-[10px] font-extrabold bg-violet-deep text-white">
                x{toast.count}
              </span>
            )}

            {isCritical && (
              <span className="px-1.5 py-0.2 rounded text-[9px] font-black uppercase tracking-wider bg-rose-600 text-white">
                Critical
              </span>
            )}
          </div>

          {toast.message && (
            <p className="mt-1 text-[11px] text-ink-secondary leading-relaxed break-words">
              {toast.message}
            </p>
          )}

          {toast.action && (
            <div className="mt-2.5">
              <button
                type="button"
                onClick={handleAction}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                  isCritical
                    ? 'bg-rose-600 hover:bg-rose-700 text-white shadow-xs'
                    : 'bg-violet-deep hover:bg-violet-deep/90 text-white shadow-xs'
                }`}
              >
                <span>{toast.action.label}</span>
                <ExternalLink className="w-3 h-3" />
              </button>
            </div>
          )}
        </div>

        {toast.dismissible && (
          <button
            type="button"
            onClick={() => onDismiss(toast.id)}
            className="p-1 -mr-1 -mt-1 rounded-lg text-ink-secondary hover:text-ink hover:bg-surface-hover transition-colors cursor-pointer"
            aria-label="Dismiss notification"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        )}
      </div>
    </div>
  )
}
