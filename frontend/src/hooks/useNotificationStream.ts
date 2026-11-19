/**
 * Real-Time Notification Stream Hook (Issue #95)
 *
 * Connects to REVORA SSE stream `/api/v1/notifications/stream`.
 * Supports automatic reconnection with exponential backoff and graceful fallback
 * to 30-second background polling when stream is disrupted.
 */

import { useEffect, useRef, useState, useCallback } from 'react'
import { notificationApi } from '@/services/api'
import { useToast } from '@/hooks/useToast'
import type { ToastVariant } from '@/types/toast'

export type StreamConnectionStatus =
  | 'idle'
  | 'connecting'
  | 'connected'
  | 'reconnecting'
  | 'polling'

export interface LiveNotificationPayload {
  id: string
  event_type: string
  category: string
  severity: string
  title: string
  message: string
  action_url?: string
  created_at: string
  unread_count?: number
}

export interface UseNotificationStreamReturn {
  status: StreamConnectionStatus
  unreadCount: number
  setUnreadCount: React.Dispatch<React.SetStateAction<number>>
  reconnect: () => void
  refreshUnreadCount: () => Promise<void>
}

export function notifyNotificationsUpdated() {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('revora:notifications-updated'))
  }
}

export function useNotificationStream(enabled: boolean = true): UseNotificationStreamReturn {
  const [status, setStatus] = useState<StreamConnectionStatus>('idle')
  const [unreadCount, setUnreadCount] = useState<number>(0)
  const { showToast } = useToast()

  const eventSourceRef = useRef<EventSource | null>(null)
  const reconnectAttemptRef = useRef<number>(0)
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const connectRef = useRef<() => void>(() => {})

  const mapSeverityToVariant = (severity: string, eventType: string): ToastVariant => {
    const s = severity?.toLowerCase()
    const e = eventType?.toLowerCase()
    if (s === 'critical' || s === 'blocker') return 'critical'
    if (s === 'high' || e.includes('fail') || e.includes('error')) return 'error'
    if (s === 'medium' || s === 'warning') return 'warning'
    if (e.includes('pass') || e.includes('complete') || e.includes('approved')) return 'success'
    return 'info'
  }

  const refreshUnreadCount = useCallback(async () => {
    try {
      const res = await notificationApi.getUnreadCount()
      setUnreadCount(res.unread_count)
    } catch {
      // Ignore background fetch error
    }
  }, [])

  const startPollingFallback = useCallback(() => {
    if (pollingTimerRef.current) return
    setStatus('polling')
    pollingTimerRef.current = setInterval(() => {
      refreshUnreadCount()
    }, 30000)
  }, [refreshUnreadCount])

  const stopPollingFallback = useCallback(() => {
    if (pollingTimerRef.current) {
      clearInterval(pollingTimerRef.current)
      pollingTimerRef.current = null
    }
  }, [])

  const cleanup = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close()
      eventSourceRef.current = null
    }
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current)
      reconnectTimerRef.current = null
    }
    stopPollingFallback()
  }, [stopPollingFallback])

  const connect = useCallback(() => {
    cleanup()

    if (!enabled) {
      setStatus('idle')
      return
    }

    if (typeof EventSource === 'undefined') {
      startPollingFallback()
      return
    }

    setStatus(reconnectAttemptRef.current > 0 ? 'reconnecting' : 'connecting')

    try {
      const streamUrl = notificationApi.getStreamUrl()
      const es = new EventSource(streamUrl, { withCredentials: true })
      eventSourceRef.current = es

      es.addEventListener('open', () => {
        setStatus('connected')
        reconnectAttemptRef.current = 0
        stopPollingFallback()
      })

      es.addEventListener('connected', () => {
        setStatus('connected')
        reconnectAttemptRef.current = 0
      })

      es.addEventListener('notification', (e: MessageEvent) => {
        try {
          const data: LiveNotificationPayload = JSON.parse(e.data)
          if (typeof data.unread_count === 'number') {
            setUnreadCount(data.unread_count)
          } else {
            setUnreadCount((prev) => prev + 1)
          }

          // Trigger accessible toast
          const variant = mapSeverityToVariant(data.severity, data.event_type)
          showToast({
            title: data.title,
            message: data.message,
            variant,
            action: data.action_url
              ? {
                  label: variant === 'critical' ? 'Inspect Finding' : 'View Details',
                  href: data.action_url,
                }
              : undefined,
          })
        } catch {
          // Ignore JSON parse errors
        }
      })

      es.addEventListener('ping', () => {
        // Heartbeat received
      })

      es.onerror = () => {
        if (eventSourceRef.current) {
          eventSourceRef.current.close()
          eventSourceRef.current = null
        }

        reconnectAttemptRef.current += 1
        const attempts = reconnectAttemptRef.current

        // Switch to polling fallback if multiple connection attempts fail
        if (attempts >= 3) {
          startPollingFallback()
        } else {
          setStatus('reconnecting')
        }

        // Exponential backoff: 1s, 2s, 4s, 8s, up to 30s
        const backoffMs = Math.min(1000 * Math.pow(2, attempts - 1), 30000)
        reconnectTimerRef.current = setTimeout(() => {
          connectRef.current()
        }, backoffMs)
      }
    } catch {
      startPollingFallback()
    }
  }, [enabled, cleanup, showToast, startPollingFallback, stopPollingFallback])

  useEffect(() => {
    connectRef.current = connect
  }, [connect])

  useEffect(() => {
    refreshUnreadCount()
    connect()

    const handleNotificationsUpdated = () => {
      refreshUnreadCount()
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('revora:notifications-updated', handleNotificationsUpdated)
    }

    return () => {
      cleanup()
      if (typeof window !== 'undefined') {
        window.removeEventListener('revora:notifications-updated', handleNotificationsUpdated)
      }
    }
  }, [connect, cleanup, refreshUnreadCount])

  const reconnect = useCallback(() => {
    reconnectAttemptRef.current = 0
    connect()
  }, [connect])

  return {
    status,
    unreadCount,
    setUnreadCount,
    reconnect,
    refreshUnreadCount,
  }
}
