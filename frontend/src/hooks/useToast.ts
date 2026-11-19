/**
 * Hook to access centralized Toast notification system (Issue #95).
 */

import { useContext } from 'react'
import { ToastContext, type ToastContextValue } from '@/context/toast-context-def'

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext)
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider')
  }
  return context
}
