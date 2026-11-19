/**
 * Toast Notification Context Definition (Issue #95)
 */

import { createContext } from 'react'
import type { ShowToastOptions, Toast } from '@/types/toast'

export interface ToastContextValue {
  toasts: Toast[]
  showToast: (options: ShowToastOptions) => string
  dismissToast: (id: string) => void
  clearAllToasts: () => void
  success: (title: string, message?: string, options?: Partial<ShowToastOptions>) => string
  error: (title: string, message?: string, options?: Partial<ShowToastOptions>) => string
  warning: (title: string, message?: string, options?: Partial<ShowToastOptions>) => string
  info: (title: string, message?: string, options?: Partial<ShowToastOptions>) => string
  critical: (title: string, message?: string, options?: Partial<ShowToastOptions>) => string
}

export const ToastContext = createContext<ToastContextValue | null>(null)
