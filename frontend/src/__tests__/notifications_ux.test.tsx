/**
 * Unit & Integration Tests for Notification UX Layer (Issue #93).
 *
 * Verifies:
 * 1. Global navigation notification bell & dynamic unread badge.
 * 2. Interactive popover: open/close, click outside, Escape dismissal, item click, and mark-all-read.
 * 3. Dedicated Notification Center (/notifications): tabs, search, severity filters, and bulk actions.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { Header } from '../components/layout/header'
import { Sidebar } from '../components/layout/sidebar'
import { MobileNav } from '../components/layout/mobile-nav'
import { NotificationStreamProvider } from '../context/notification-stream-context'
import { NotificationPopover } from '../components/notifications/notification-popover'
import { NotificationsPage } from '../pages/notifications'
import { notificationApi } from '../services/api'
import type { NotificationItem } from '../types/toast'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

vi.mock('../services/api', () => ({
  notificationApi: {
    list: vi.fn(),
    markAsRead: vi.fn(),
    markAllRead: vi.fn(),
    archive: vi.fn(),
    getUnreadCount: vi.fn().mockResolvedValue({ unread_count: 3 }),
    getStreamUrl: vi.fn().mockReturnValue('http://localhost:8000/api/v1/notifications/stream'),
  },
}))

vi.mock('../hooks/useUser', () => ({
  useUser: () => ({
    user: {
      id: 'test-user',
      full_name: 'Test Dev',
      email: 'dev@revora.test',
      role: 'admin',
      is_active: true,
      organization_id: null,
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
    },
    status: 'authenticated',
  }),
}))

vi.mock('../hooks/useTelemetry', () => ({
  useTelemetry: () => ({
    criticalCount: 0,
    highCount: 0,
  }),
}))

vi.mock('../hooks/useToast', () => {
  // Stable identity, like the real memoized ToastProvider value.
  const value = { showToast: vi.fn() }
  return { useToast: () => value }
})

vi.mock('../hooks/useTheme', () => ({
  useTheme: () => ({
    theme: 'light',
    resolvedTheme: 'light',
    setTheme: vi.fn(),
  }),
}))

describe('Notification User Experience (Issue #93)', () => {
  let container: HTMLDivElement
  let root: Root

  const mockNotifications: NotificationItem[] = [
    {
      id: 'notif-1',
      recipient_user_id: 'user-1',
      event_type: 'security.critical_finding',
      category: 'security',
      severity: 'critical',
      title: 'SQL Injection in Auth Service',
      message: 'Critical vulnerability detected in login handler.',
      action_url: '/pull-requests/101',
      is_read: false,
      created_at: new Date().toISOString(),
    },
    {
      id: 'notif-2',
      recipient_user_id: 'user-1',
      event_type: 'pr.review_completed',
      category: 'pull_request',
      severity: 'low',
      title: 'PR #102 Approved',
      message: 'Automated review passed with zero findings.',
      action_url: '/pull-requests/102',
      is_read: true,
      created_at: new Date(Date.now() - 3600000).toISOString(),
    },
    {
      id: 'notif-3',
      recipient_user_id: 'user-1',
      event_type: 'ai.provider_failed',
      category: 'ai_engine',
      severity: 'high',
      title: 'Gemini Quota Exceeded',
      message: 'Rate limit encountered on primary AI provider.',
      is_read: false,
      created_at: new Date(Date.now() - 7200000).toISOString(),
    },
  ]

  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(notificationApi.list).mockResolvedValue(mockNotifications)
    vi.mocked(notificationApi.markAsRead).mockResolvedValue({
      ...mockNotifications[0],
      is_read: true,
    })
    vi.mocked(notificationApi.markAllRead).mockResolvedValue({
      status: 'ok',
      marked_read: 2,
    })
    vi.mocked(notificationApi.archive).mockResolvedValue({
      ...mockNotifications[0],
      is_archived: true,
    })

    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(() => {
    act(() => {
      root.unmount()
    })
    container.remove()
  })

  it('opens a single notification stream for the whole shell: header, sidebar and mobile nav (Issue #219)', async () => {
    // Count streams open at the same time (the mocked useToast is not memoized, so the hook may
    // legitimately close and reopen its stream across renders).
    const open = new Set<object>()
    let maxConcurrent = 0
    class CountingEventSource {
      constructor() {
        open.add(this)
        maxConcurrent = Math.max(maxConcurrent, open.size)
      }
      addEventListener() {}
      close() {
        open.delete(this)
      }
      onerror: (() => void) | null = null
    }
    vi.stubGlobal('EventSource', CountingEventSource)

    await act(async () => {
      root.render(
        <MemoryRouter>
          <NotificationStreamProvider>
            <Sidebar />
            <MobileNav open onClose={() => {}} />
            <Header />
          </NotificationStreamProvider>
        </MemoryRouter>
      )
    })

    expect(open.size).toBe(1)
    expect(maxConcurrent).toBe(1)
    expect(notificationApi.getUnreadCount).toHaveBeenCalledTimes(1)
    // All three surfaces render the shared unread count (3 from the mocked API).
    expect(container.querySelector('button[aria-label="Notifications (3 unread)"]')).not.toBeNull()
    const badgesShowingThree = Array.from(container.querySelectorAll('span')).filter(
      (el) => el.children.length === 0 && el.textContent?.trim() === '3',
    )
    expect(badgesShowingThree.length).toBeGreaterThanOrEqual(3)
    vi.unstubAllGlobals()
  })

  it('renders global bell button and displays unread badge when unreadCount > 0', async () => {
    await act(async () => {
      root.render(
        <MemoryRouter>
          <NotificationStreamProvider>
            <Header />
          </NotificationStreamProvider>
        </MemoryRouter>
      )
    })

    const bellBtn = container.querySelector('button[aria-haspopup="dialog"]')
    expect(bellBtn).not.toBeNull()
    expect(bellBtn?.getAttribute('aria-expanded')).toBe('false')

    // Click bell to toggle popover open
    await act(async () => {
      bellBtn?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })

    expect(bellBtn?.getAttribute('aria-expanded')).toBe('true')
    expect(container.querySelector('[role="region"]')).not.toBeNull()
  })

  it('renders interactive notification popover with items and handles mark all as read', async () => {
    const onClose = vi.fn()

    await act(async () => {
      root.render(
        <MemoryRouter>
          <NotificationPopover isOpen={true} onClose={onClose} unreadCount={2} />
        </MemoryRouter>
      )
    })

    expect(notificationApi.list).toHaveBeenCalledWith({ limit: 8, unread_only: false })
    expect(container.textContent).toContain('Notifications')
    expect(container.textContent).toContain('2 unread')
    expect(container.textContent).toContain('SQL Injection in Auth Service')
    expect(container.textContent).toContain('PR #102 Approved')

    // Click "Mark all as read"
    const markAllBtn = Array.from(container.querySelectorAll('button')).find(btn =>
      btn.textContent?.includes('Mark all as read')
    )
    expect(markAllBtn).toBeDefined()

    await act(async () => {
      markAllBtn?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })

    expect(notificationApi.markAllRead).toHaveBeenCalled()
  })

  it('handles item click in popover: marks read, navigates, and closes popover', async () => {
    const onClose = vi.fn()

    await act(async () => {
      root.render(
        <MemoryRouter>
          <NotificationPopover isOpen={true} onClose={onClose} unreadCount={1} />
        </MemoryRouter>
      )
    })

    const unreadItem = Array.from(container.querySelectorAll('h5')).find(h =>
      h.textContent?.includes('SQL Injection')
    )?.closest('div.cursor-pointer')

    expect(unreadItem).toBeDefined()

    await act(async () => {
      unreadItem?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })

    expect(notificationApi.markAsRead).toHaveBeenCalledWith('notif-1')
    expect(onClose).toHaveBeenCalled()
  })

  it('dismisses popover on Escape key press and outside click', async () => {
    const onClose = vi.fn()

    await act(async () => {
      root.render(
        <MemoryRouter>
          <NotificationPopover isOpen={true} onClose={onClose} unreadCount={0} />
        </MemoryRouter>
      )
    })

    // Press Escape
    await act(async () => {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    })
    expect(onClose).toHaveBeenCalledTimes(1)

    // Click outside
    await act(async () => {
      document.body.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
    })
    expect(onClose).toHaveBeenCalledTimes(2)
  })

  it('renders zero-state in popover when no notifications exist', async () => {
    vi.mocked(notificationApi.list).mockResolvedValueOnce([])

    await act(async () => {
      root.render(
        <MemoryRouter>
          <NotificationPopover isOpen={true} onClose={vi.fn()} unreadCount={0} />
        </MemoryRouter>
      )
    })

    expect(container.textContent).toContain('All caught up')
  })

  it('renders dedicated Notification Center with category tabs, search, and bulk actions', async () => {
    await act(async () => {
      root.render(
        <MemoryRouter>
          <NotificationsPage />
        </MemoryRouter>
      )
    })

    expect(container.textContent).toContain('Notification Center')
    expect(container.textContent).toContain('All Notifications')
    expect(container.textContent).toContain('Security Alerts')
    expect(container.textContent).toContain('Pull Requests')
    expect(container.textContent).toContain('Repositories & Webhooks')
    expect(container.textContent).toContain('AI Engine')

    // Check items rendered
    expect(container.textContent).toContain('SQL Injection in Auth Service')
    expect(container.textContent).toContain('PR #102 Approved')
    expect(container.textContent).toContain('Gemini Quota Exceeded')

    // Switch to "Security Alerts" tab
    const securityTab = Array.from(container.querySelectorAll('button')).find(btn =>
      btn.textContent?.includes('Security Alerts')
    )
    expect(securityTab).toBeDefined()

    await act(async () => {
      securityTab?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })

    expect(notificationApi.list).toHaveBeenCalledWith(
      expect.objectContaining({
        category: 'security',
      })
    )

    // Test search filter
    const searchInput = container.querySelector('input[type="text"]') as HTMLInputElement
    expect(searchInput).not.toBeNull()

    await act(async () => {
      searchInput.value = 'SQL'
      searchInput.dispatchEvent(new Event('input', { bubbles: true }))
      searchInput.dispatchEvent(new Event('change', { bubbles: true }))
    })

    expect(container.textContent).toContain('SQL Injection in Auth Service')

    // Test select all and bulk archive button display
    const selectAllCheckbox = container.querySelector(
      'input[type="checkbox"]'
    ) as HTMLInputElement
    expect(selectAllCheckbox).not.toBeNull()

    await act(async () => {
      selectAllCheckbox.click()
    })

    expect(container.textContent).toContain('Archive Selected')
  })
})
