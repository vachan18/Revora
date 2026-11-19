/**
 * Real-Time Review Progress Streaming Hook (Issue #55)
 * Connects to REVORA SSE stream `/api/v1/reviews/{review_id}/stream`.
 */

import { useEffect, useRef, useState, useCallback } from 'react'
import { reviewApi } from '@/services/api'

export type StreamStage =
  | 'diff_parsed'
  | 'static_scan_progress'
  | 'ai_evaluating'
  | 'findings_discovered'
  | 'review_completed'
  | 'review_failed'

export type StreamStatus = 'idle' | 'connecting' | 'streaming' | 'completed' | 'failed'

export interface StreamEvent {
  timestamp: string
  stage: StreamStage
  message: string
  progress: number
}

export interface StreamPayload {
  stage: StreamStage
  progress: number
  message?: string
  scanners?: string[]
  total_findings?: number
  critical_count?: number
  high_count?: number
  conclusion?: string
  summary?: string
  duration_ms?: number
  error?: string
}

export interface UseReviewStreamReturn {
  status: StreamStatus
  stage: StreamStage | null
  progress: number
  message: string
  scanners: string[]
  totalFindings: number
  criticalCount: number
  highCount: number
  conclusion: string | null
  summary: string | null
  durationMs: number | null
  events: StreamEvent[]
  error: string | null
  reconnect: () => void
}

export function useReviewStream(reviewId: string | null | undefined): UseReviewStreamReturn {
  const [status, setStatus] = useState<StreamStatus>('idle')
  const [stage, setStage] = useState<StreamStage | null>(null)
  const [progress, setProgress] = useState<number>(0)
  const [message, setMessage] = useState<string>('')
  const [scanners, setScanners] = useState<string[]>([])
  const [totalFindings, setTotalFindings] = useState<number>(0)
  const [criticalCount, setCriticalCount] = useState<number>(0)
  const [highCount, setHighCount] = useState<number>(0)
  const [conclusion, setConclusion] = useState<string | null>(null)
  const [summary, setSummary] = useState<string | null>(null)
  const [durationMs, setDurationMs] = useState<number | null>(null)
  const [events, setEvents] = useState<StreamEvent[]>([])
  const [error, setError] = useState<string | null>(null)

  const eventSourceRef = useRef<EventSource | null>(null)
  const reconnectAttemptRef = useRef<number>(0)
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const connectRef = useRef<() => void>(() => {})
  const statusRef = useRef<StreamStatus>(status)

  useEffect(() => {
    statusRef.current = status
  }, [status])

  const cleanup = useCallback(() => {
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current)
      reconnectTimerRef.current = null
    }
    if (eventSourceRef.current) {
      eventSourceRef.current.onerror = null
      eventSourceRef.current.onmessage = null
      eventSourceRef.current.close()
      eventSourceRef.current = null
    }
  }, [])

  const connect = useCallback(() => {
    if (!reviewId) {
      cleanup()
      setStatus('idle')
      setProgress(0)
      setStage(null)
      setMessage('')
      return
    }

    cleanup()
    setStatus('connecting')
    setError(null)

    try {
      const streamUrl = reviewApi.getStreamUrl(reviewId)
      const es = new EventSource(streamUrl, { withCredentials: true })
      eventSourceRef.current = es

      const handleProgressEvent = (payload: StreamPayload) => {
        setStatus('streaming')
        setStage(payload.stage)
        setProgress(payload.progress)
        if (payload.message) setMessage(payload.message)
        if (payload.scanners) setScanners(payload.scanners)
        if (payload.total_findings !== undefined) setTotalFindings(payload.total_findings)
        if (payload.critical_count !== undefined) setCriticalCount(payload.critical_count)
        if (payload.high_count !== undefined) setHighCount(payload.high_count)

        setEvents((prev) => [
          ...prev,
          {
            timestamp: new Date().toLocaleTimeString(),
            stage: payload.stage,
            message: payload.message || `Stage updated: ${payload.stage}`,
            progress: payload.progress,
          },
        ])
      }

      es.addEventListener('progress', (e: MessageEvent) => {
        try {
          const data: StreamPayload = JSON.parse(e.data)
          handleProgressEvent(data)
        } catch {
          // Ignore JSON parse errors
        }
      })

      es.addEventListener('review_completed', (e: MessageEvent) => {
        statusRef.current = 'completed'
        try {
          const data: StreamPayload = JSON.parse(e.data)
          handleProgressEvent(data)
          setStatus('completed')
          setProgress(100)
          if (data.conclusion) setConclusion(data.conclusion)
          if (data.summary) setSummary(data.summary)
          if (data.duration_ms) setDurationMs(data.duration_ms)
        } catch {
          setStatus('completed')
          setProgress(100)
        }
        cleanup()
      })

      es.addEventListener('review_failed', (e: MessageEvent) => {
        statusRef.current = 'failed'
        try {
          const data: StreamPayload = JSON.parse(e.data)
          handleProgressEvent(data)
          setStatus('failed')
          setError(data.error || 'Review execution encountered an error')
        } catch {
          setStatus('failed')
          setError('Review execution failed')
        }
        cleanup()
      })

      es.onmessage = (e: MessageEvent) => {
        try {
          const data: StreamPayload = JSON.parse(e.data)
          if (data.stage === 'review_completed') {
            statusRef.current = 'completed'
            setStatus('completed')
            setProgress(100)
            cleanup()
          } else if (data.stage === 'review_failed') {
            statusRef.current = 'failed'
            setStatus('failed')
            setError(data.error || 'Review execution failed')
            cleanup()
          } else {
            handleProgressEvent(data)
          }
        } catch {
          // Fallback message
        }
      }

      es.onerror = () => {
        // If already completed or explicitly closed, ignore
        if (statusRef.current === 'completed' || statusRef.current === 'failed') return

        if (reconnectAttemptRef.current < 3) {
          reconnectAttemptRef.current += 1
          // Retry after brief backoff
          reconnectTimerRef.current = setTimeout(() => {
            if (eventSourceRef.current === es) {
              connectRef.current()
            }
          }, 1500)
        } else {
          statusRef.current = 'failed'
          setStatus('failed')
          setError('Real-time event stream disconnected. Please refresh or retry.')
          cleanup()
        }
      }
    } catch (err: unknown) {
      setStatus('failed')
      setError(err instanceof Error ? err.message : 'Failed to establish event stream')
    }
  }, [reviewId, cleanup])

  useEffect(() => {
    connectRef.current = connect
  }, [connect])

  useEffect(() => {
    reconnectAttemptRef.current = 0
    connect()
    return () => {
      cleanup()
    }
  }, [reviewId, connect, cleanup])

  return {
    status,
    stage,
    progress,
    message,
    scanners,
    totalFindings,
    criticalCount,
    highCount,
    conclusion,
    summary,
    durationMs,
    events,
    error,
    reconnect: connect,
  }
}
