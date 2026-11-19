/**
 * Centralized Toast Notification Context & Provider (Issue #95)
 *
 * Implements accessible, high-contrast, deduplicating toast notification engine
 * adhering to REVORA Mixpanel Modern design system.
 */

import React, { useCallback, useEffect, useRef, useState } from 'react'
import type { ShowToastOptions, Toast, ToastVariant } from '@/types/toast'
import { ToastContext } from './toast-context-def'

const DEFAULT_DURATIONS: Record<ToastVariant, number> = {
  success: 4000,
  info: 4000,
  warning: 6000,
  error: 6000,
  critical: 0, // 0 = persistent until manual dismissal
}

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<Toast[]>([])
  const timersRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map())

  const dismissToast = useCallback((id: string) => {
    // Clear auto-dismiss timer if present
    const existingTimer = timersRef.current.get(id)
    if (existingTimer) {
      clearTimeout(existingTimer)
      timersRef.current.delete(id)
    }

    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const clearAllToasts = useCallback(() => {
    timersRef.current.forEach((timer) => clearTimeout(timer))
    timersRef.current.clear()
    setToasts([])
  }, [])

  const showToast = useCallback(
    (options: ShowToastOptions): string => {
      const {
        title,
        message,
        variant = 'info',
        action,
        dismissible = true,
      } = options

      const duration =
        options.duration !== undefined ? options.duration : DEFAULT_DURATIONS[variant]

      // 1. Deduplication check: coalesce identical consecutive notifications within active toasts
      let existingId: string | null = null

      setToasts((prev) => {
        const matchIndex = prev.findIndex(
          (t) => t.title === title && t.message === message && t.variant === variant
        )

        if (matchIndex !== -1) {
          const existing = prev[matchIndex]
          existingId = existing.id
          const updated = [...prev]
          updated[matchIndex] = {
            ...existing,
            count: (existing.count || 1) + 1,
            action: action || existing.action,
          }
          return updated
        }

        const newId = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
        existingId = newId

        const newToast: Toast = {
          id: newId,
          title,
          message,
          variant,
          duration,
          count: 1,
          action,
          dismissible,
          createdAt: Date.now(),
        }

        // Limit to 5 active toasts to prevent screen crowding
        return [...prev.slice(-4), newToast]
      })

      const targetId = existingId!

      // 2. Set auto-dismiss timer if duration > 0
      if (duration > 0) {
        if (timersRef.current.has(targetId)) {
          clearTimeout(timersRef.current.get(targetId)!)
        }
        const timer = setTimeout(() => {
          dismissToast(targetId)
        }, duration)
        timersRef.current.set(targetId, timer)
      }

      return targetId
    },
    [dismissToast]
  )

  const success = useCallback(
    (title: string, message?: string, options?: Partial<ShowToastOptions>) =>
      showToast({ ...options, title, message, variant: 'success' }),
    [showToast]
  )

  const error = useCallback(
    (title: string, message?: string, options?: Partial<ShowToastOptions>) =>
      showToast({ ...options, title, message, variant: 'error' }),
    [showToast]
  )

  const warning = useCallback(
    (title: string, message?: string, options?: Partial<ShowToastOptions>) =>
      showToast({ ...options, title, message, variant: 'warning' }),
    [showToast]
  )

  const info = useCallback(
    (title: string, message?: string, options?: Partial<ShowToastOptions>) =>
      showToast({ ...options, title, message, variant: 'info' }),
    [showToast]
  )

  const critical = useCallback(
    (title: string, message?: string, options?: Partial<ShowToastOptions>) =>
      showToast({ ...options, title, message, variant: 'critical', duration: 0 }),
    [showToast]
  )

  // Cleanup all timers on unmount
  useEffect(() => {
    const timers = timersRef.current
    return () => {
      timers.forEach((timer) => clearTimeout(timer))
      timers.clear()
    }
  }, [])

  return (
    <ToastContext.Provider
      value={{
        toasts,
        showToast,
        dismissToast,
        clearAllToasts,
        success,
        error,
        warning,
        info,
        critical,
      }}
    >
      {children}
    </ToastContext.Provider>
  )
}
