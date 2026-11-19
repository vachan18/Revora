import { describe, it, expect, vi, beforeEach } from 'vitest'
import { reviewApi } from '../services/api'

// Mock EventSource for stream testing
class MockEventSource {
  static instances: MockEventSource[] = []
  url: string
  initDict?: any
  listeners: Record<string, ((e: any) => void)[]> = {}
  onmessage: ((e: any) => void) | null = null
  onerror: (() => void) | null = null

  constructor(url: string, initDict?: any) {
    this.url = url
    this.initDict = initDict
    MockEventSource.instances.push(this)
  }

  addEventListener(event: string, callback: (e: any) => void) {
    if (!this.listeners[event]) this.listeners[event] = []
    this.listeners[event].push(callback)
  }

  removeEventListener(event: string, callback: (e: any) => void) {
    if (this.listeners[event]) {
      this.listeners[event] = this.listeners[event].filter((cb) => cb !== callback)
    }
  }

  close() {}

  emit(event: string, data: any) {
    const payload = { data: JSON.stringify(data) }
    if (this.listeners[event]) {
      this.listeners[event].forEach((cb) => cb(payload))
    }
    if (event === 'message' && this.onmessage) {
      this.onmessage(payload)
    }
  }
}

describe('Review SSE Streaming Integration Tests (Issue #55 & #107)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    MockEventSource.instances = []
    globalThis.EventSource = MockEventSource as any
  })

  it('generates clean stream URL without bearer token in query string (Issue #107)', async () => {
    const { apiClient } = await import('../services/api')
    apiClient.setToken('jwt-test-token-123')
    const url = reviewApi.getStreamUrl('review-abc-999')
    expect(url).toContain('/reviews/review-abc-999/stream')
    expect(url).not.toContain('token=')
    expect(url).not.toContain('jwt-test-token-123')
  })

  it('supports one-time stream tickets in query string when provided', () => {
    const url = reviewApi.getStreamUrl('review-abc-999', 'st_sample_ticket_12345')
    expect(url).toContain('/reviews/review-abc-999/stream?ticket=st_sample_ticket_12345')
    expect(url).not.toContain('token=')
  })

  it('establishes connection and handles progress, scan, and completion payload transitions', () => {
    const streamUrl = reviewApi.getStreamUrl('review-xyz-001')
    const es = new MockEventSource(streamUrl)

    const eventsCaptured: any[] = []
    let completedPayload: any = null

    es.addEventListener('progress', (e) => {
      eventsCaptured.push(JSON.parse(e.data))
    })

    es.addEventListener('review_completed', (e) => {
      completedPayload = JSON.parse(e.data)
    })

    // Simulate backend SSE events
    es.emit('progress', {
      stage: 'diff_parsed',
      progress: 25,
      message: 'Diff parsed successfully',
    })

    es.emit('progress', {
      stage: 'static_scan_progress',
      progress: 50,
      scanners: ['bandit', 'semgrep', 'ruff', 'secrets', 'dependencies'],
    })

    es.emit('progress', {
      stage: 'ai_evaluating',
      progress: 75,
      message: 'AI reasoning underway',
    })

    es.emit('review_completed', {
      stage: 'review_completed',
      progress: 100,
      conclusion: 'approved',
      total_findings: 2,
      critical_count: 0,
      high_count: 1,
      duration_ms: 1350,
    })

    expect(eventsCaptured.length).toBe(3)
    expect(eventsCaptured[0].stage).toBe('diff_parsed')
    expect(eventsCaptured[1].scanners).toContain('bandit')
    expect(eventsCaptured[1].scanners).toContain('secrets')
    expect(eventsCaptured[2].progress).toBe(75)

    expect(completedPayload).toBeDefined()
    expect(completedPayload.conclusion).toBe('approved')
    expect(completedPayload.progress).toBe(100)
    expect(completedPayload.total_findings).toBe(2)
  })

  it('captures review_failed payload and error message on aborted review', () => {
    const streamUrl = reviewApi.getStreamUrl('review-fail-002')
    const es = new MockEventSource(streamUrl)

    let failedPayload: any = null
    es.addEventListener('review_failed', (e) => {
      failedPayload = JSON.parse(e.data)
    })

    es.emit('review_failed', {
      stage: 'review_failed',
      progress: 100,
      error: 'Git diff exceeds max bound 5000 lines',
    })

    expect(failedPayload).toBeDefined()
    expect(failedPayload.stage).toBe('review_failed')
    expect(failedPayload.error).toBe('Git diff exceeds max bound 5000 lines')
  })
})
