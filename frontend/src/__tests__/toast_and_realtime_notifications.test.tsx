/**
 * Frontend Unit & Integration Tests for Centralized Toast System,
 * Notification Preferences, and Real-Time SSE Stream (Issue #95).
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { ToastProvider } from '../context/toast-context'
import { ToastContainer } from '../components/ui/toast/toast-container'
import { useToast } from '../hooks/useToast'
import { useNotificationStream } from '../hooks/useNotificationStream'
import { useSharedNotificationStream } from '../hooks/useSharedNotificationStream'
import { NotificationStreamProvider } from '../context/notification-stream-context'
import { notificationApi } from '../services/api'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

// Mock EventSource
class MockEventSource {
  static instances: MockEventSource[] = []
  url: string
  initDict?: Record<string, unknown>
  listeners: Record<string, ((e: unknown) => void)[]> = {}
  onmessage: ((e: unknown) => void) | null = null
  onerror: (() => void) | null = null

  constructor(url: string, initDict?: Record<string, unknown>) {
    this.url = url
    this.initDict = initDict
    MockEventSource.instances.push(this)
  }

  addEventListener(event: string, callback: (e: unknown) => void) {
    if (!this.listeners[event]) this.listeners[event] = []
    this.listeners[event].push(callback)
  }

  removeEventListener(event: string, callback: (e: unknown) => void) {
    if (this.listeners[event]) {
      this.listeners[event] = this.listeners[event].filter((cb) => cb !== callback)
    }
  }

  close() {}

  emit(event: string, data: unknown) {
    const payload = { data: JSON.stringify(data) }
    if (this.listeners[event]) {
      this.listeners[event].forEach((cb) => cb(payload))
    }
    if (event === 'message' && this.onmessage) {
      this.onmessage(payload)
    }
  }
}

describe('Centralized Toast Notification Engine (Issue #95)', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    vi.useFakeTimers()
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
    vi.useRealTimers()
  })

  const TestToastTrigger: React.FC = () => {
    const { success, error, critical, showToast } = useToast()

    return (
      <div>
        <button
          data-testid="trigger-success"
          onClick={() => success('Review Completed', 'All checks passed.')}
        >
          Success
        </button>
        <button
          data-testid="trigger-error"
          onClick={() => error('Analysis Failed', 'Linter timed out.')}
        >
          Error
        </button>
        <button
          data-testid="trigger-critical"
          onClick={() =>
            critical('Critical Vulnerability', 'SQL injection detected.', {
              action: { label: 'Inspect Finding', onClick: vi.fn() },
            })
          }
        >
          Critical
        </button>
        <button
          data-testid="trigger-duplicate"
          onClick={() => showToast({ title: 'Repeated Event', message: 'Same message' })}
        >
          Duplicate
        </button>
      </div>
    )
  }

  it('renders and auto-dismisses standard success toast after configured duration', async () => {
    await act(async () => {
      root.render(
        <ToastProvider>
          <TestToastTrigger />
          <ToastContainer />
        </ToastProvider>
      )
    })

    const successBtn = container.querySelector('[data-testid="trigger-success"]') as HTMLButtonElement
    await act(async () => {
      successBtn.click()
    })

    // Verify toast is rendered
    expect(container.textContent).toContain('Review Completed')
    expect(container.textContent).toContain('All checks passed.')

    // Fast-forward past default duration (4000ms)
    await act(async () => {
      vi.advanceTimersByTime(4500)
    })

    // Toast should now be dismissed
    expect(container.textContent).not.toContain('Review Completed')
  })

  it('coalesces consecutive duplicate toasts with multiplier badge (x2, x3)', async () => {
    await act(async () => {
      root.render(
        <ToastProvider>
          <TestToastTrigger />
          <ToastContainer />
        </ToastProvider>
      )
    })

    const dupBtn = container.querySelector('[data-testid="trigger-duplicate"]') as HTMLButtonElement

    // Trigger twice
    await act(async () => {
      dupBtn.click()
    })
    await act(async () => {
      dupBtn.click()
    })

    // Should only have 1 card with multiplier badge x2
    expect(container.textContent).toContain('Repeated Event')
    expect(container.textContent).toContain('x2')

    // Trigger third time
    await act(async () => {
      dupBtn.click()
    })
    expect(container.textContent).toContain('x3')
  })

  it('renders critical security alert with assertive aria-live and persistent dismissal', async () => {
    await act(async () => {
      root.render(
        <ToastProvider>
          <TestToastTrigger />
          <ToastContainer />
        </ToastProvider>
      )
    })

    const criticalBtn = container.querySelector('[data-testid="trigger-critical"]') as HTMLButtonElement
    await act(async () => {
      criticalBtn.click()
    })

    expect(container.textContent).toContain('Critical Vulnerability')
    expect(container.textContent).toContain('Inspect Finding')

    const alertEl = container.querySelector('[role="alert"]')
    expect(alertEl).not.toBeNull()
    expect(alertEl?.getAttribute('aria-live')).toBe('assertive')

    // Fast-forward 10 seconds - critical toast MUST NOT auto-dismiss
    await act(async () => {
      vi.advanceTimersByTime(10000)
    })
    expect(container.textContent).toContain('Critical Vulnerability')

    // Manually dismiss via close button
    const closeBtn = container.querySelector('[aria-label="Dismiss notification"]') as HTMLButtonElement
    expect(closeBtn).not.toBeNull()
    await act(async () => {
      closeBtn.click()
    })
    expect(container.textContent).not.toContain('Critical Vulnerability')
  })
})

describe('Real-Time Notification Stream Hook & API Integration (Issue #95)', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    MockEventSource.instances = []
    globalThis.EventSource = MockEventSource as unknown as typeof EventSource
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
    vi.restoreAllMocks()
  })

  it('generates clean SSE stream URL without raw bearer token in query parameter', () => {
    const streamUrl = notificationApi.getStreamUrl()
    expect(streamUrl).toContain('/notifications/stream')
    expect(streamUrl).not.toContain('token=')
  })

  it('processes incoming live SSE events and updates unread badge counter', async () => {
    vi.spyOn(notificationApi, 'getUnreadCount').mockResolvedValue({ unread_count: 2 })

    const StreamTestComponent: React.FC = () => {
      const { unreadCount, status } = useNotificationStream(true)
      return (
        <div>
          <span data-testid="status">{status}</span>
          <span data-testid="unread-count">{unreadCount}</span>
        </div>
      )
    }

    await act(async () => {
      root.render(
        <ToastProvider>
          <StreamTestComponent />
          <ToastContainer />
        </ToastProvider>
      )
    })

    const instance = MockEventSource.instances[0]
    expect(instance).toBeDefined()

    // Trigger open
    await act(async () => {
      const openCb = instance.listeners['open']?.[0]
      if (openCb) openCb({})
    })

    expect(container.querySelector('[data-testid="status"]')?.textContent).toBe('connected')

    // Emit live notification
    await act(async () => {
      instance.emit('notification', {
        id: 'live-notif-1',
        title: 'Security Gate Blocked',
        message: 'Critical finding found in commit 9a8b7c',
        severity: 'critical',
        event_type: 'gate_blocked',
        unread_count: 5,
        action_url: '/pull-requests/10',
      })
    })

    // Unread count updated to 5
    expect(container.querySelector('[data-testid="unread-count"]')?.textContent).toBe('5')

    // Toast triggered
    expect(container.textContent).toContain('Security Gate Blocked')
    expect(container.textContent).toContain('Inspect Finding')
  })

  it('shares one stream across every unread-count consumer in the app shell (Issue #219)', async () => {
    const unreadSpy = vi.spyOn(notificationApi, 'getUnreadCount').mockResolvedValue({ unread_count: 1 })

    // Header, sidebar and mobile nav each show the unread count.
    const Badge: React.FC<{ id: string }> = ({ id }) => {
      const { unreadCount } = useSharedNotificationStream()
      return <span data-testid={`badge-${id}`}>{unreadCount}</span>
    }

    await act(async () => {
      root.render(
        <ToastProvider>
          <NotificationStreamProvider>
            <Badge id="header" />
            <Badge id="sidebar" />
            <Badge id="mobile" />
          </NotificationStreamProvider>
          <ToastContainer />
        </ToastProvider>,
      )
    })

    expect(MockEventSource.instances).toHaveLength(1)
    expect(unreadSpy).toHaveBeenCalledTimes(1)

    await act(async () => {
      MockEventSource.instances[0].emit('notification', {
        id: 'live-notif-2',
        title: 'Review Completed',
        message: 'No blocking findings',
        severity: 'low',
        event_type: 'review_completed',
        unread_count: 4,
      })
    })

    for (const id of ['header', 'sidebar', 'mobile']) {
      expect(container.querySelector(`[data-testid="badge-${id}"]`)?.textContent).toBe('4')
    }
    expect(container.textContent?.split('Review Completed').length).toBe(2) // exactly one toast
  })

  it('refuses to read the shared stream outside its provider', () => {
    const Orphan: React.FC = () => {
      useSharedNotificationStream()
      return null
    }
    const errorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() =>
      act(() => {
        root.render(<Orphan />)
      }),
    ).toThrow(/NotificationStreamProvider/)
    errorSpy.mockRestore()
  })
})
