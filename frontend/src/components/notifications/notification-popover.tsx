import React, { useEffect, useRef, useState, useCallback } from 'react'
import { useNavigate, NavLink } from 'react-router-dom'
import {
  Bell,
  CheckCheck,
  ShieldAlert,
  GitPullRequest,
  Database,
  Sparkles,
  ExternalLink,
  Loader2,
  CheckCircle2,
} from 'lucide-react'
import { notificationApi } from '@/services/api'
import { notifyNotificationsUpdated } from '@/hooks/useNotificationStream'
import type { NotificationItem } from '@/types/toast'
import { formatRelativeTime } from '@/lib/utils'

interface NotificationPopoverProps {
  isOpen: boolean
  onClose: () => void
  unreadCount: number
}

export const NotificationPopover: React.FC<NotificationPopoverProps> = ({
  isOpen,
  onClose,
  unreadCount,
}) => {
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [loading, setLoading] = useState<boolean>(false)
  const [markingAll, setMarkingAll] = useState<boolean>(false)
  const popoverRef = useRef<HTMLDivElement>(null)
  const navigate = useNavigate()

  const loadRecentNotifications = useCallback(async () => {
    setLoading(true)
    try {
      const items = await notificationApi.list({ limit: 8, unread_only: false })
      setNotifications(items)
    } catch {
      // Gracefully handle fetch failure
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (isOpen) {
      loadRecentNotifications()
    }
  }, [isOpen, loadRecentNotifications])

  // Handle escape key and click outside
  useEffect(() => {
    if (!isOpen) return

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose()
      }
    }

    const handleClickOutside = (e: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target as Node)) {
        onClose()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    document.addEventListener('mousedown', handleClickOutside)

    return () => {
      document.removeEventListener('keydown', handleKeyDown)
      document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [isOpen, onClose])

  const handleMarkAllRead = async () => {
    if (markingAll) return
    setMarkingAll(true)
    try {
      await notificationApi.markAllRead()
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })))
      notifyNotificationsUpdated()
    } catch {
      // Ignore error
    } finally {
      setMarkingAll(false)
    }
  }

  const handleItemClick = async (item: NotificationItem) => {
    if (!item.is_read) {
      try {
        await notificationApi.markAsRead(item.id)
        setNotifications(prev =>
          prev.map(n => (n.id === item.id ? { ...n, is_read: true } : n))
        )
        notifyNotificationsUpdated()
      } catch {
        // Continue navigation even if read update fails
      }
    }
    onClose()
    if (item.action_url) {
      navigate(item.action_url)
    }
  }

  const getEventIcon = (category: string, severity: string) => {
    const cat = category.toLowerCase()
    const sev = severity.toLowerCase()
    if (cat === 'security' || sev === 'critical') {
      return <ShieldAlert className="w-4 h-4 text-rose-500" />
    }
    if (cat === 'pull_request') {
      return <GitPullRequest className="w-4 h-4 text-violet-500" />
    }
    if (cat === 'repository' || cat === 'webhook') {
      return <Database className="w-4 h-4 text-emerald-500" />
    }
    if (cat === 'ai_engine' || cat === 'ai') {
      return <Sparkles className="w-4 h-4 text-amber-500" />
    }
    return <Bell className="w-4 h-4 text-indigo-500" />
  }

  const getSeverityBadgeClass = (severity: string) => {
    const s = severity.toLowerCase()
    if (s === 'critical') return 'bg-rose-500'
    if (s === 'high') return 'bg-amber-500'
    if (s === 'medium') return 'bg-indigo-500'
    return 'bg-slate-400'
  }

  if (!isOpen) return null

  return (
    <div
      ref={popoverRef}
      role="region"
      aria-label="Recent Notifications"
      className="absolute right-0 top-full mt-2 w-80 sm:w-96 z-50 rounded-2xl border border-border bg-surface shadow-2xl overflow-hidden animate-in fade-in-50 zoom-in-95 duration-150 flex flex-col max-h-[520px]"
    >
      {/* Popover Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-canvas/40 backdrop-blur-xs">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-sm text-ink">Notifications</span>
          {unreadCount > 0 && (
            <span className="px-1.5 py-0.5 rounded-full bg-violet-deep text-white text-[10px] font-bold">
              {unreadCount} unread
            </span>
          )}
        </div>
        {unreadCount > 0 && (
          <button
            onClick={handleMarkAllRead}
            disabled={markingAll}
            className="flex items-center gap-1 text-xs text-ink-secondary hover:text-violet-deep transition-colors cursor-pointer disabled:opacity-50"
            title="Mark all as read"
          >
            {markingAll ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <CheckCheck className="w-3.5 h-3.5" />
            )}
            <span>Mark all as read</span>
          </button>
        )}
      </div>

      {/* Popover Body / Scrollable List */}
      <div className="overflow-y-auto flex-1 divide-y divide-border/60">
        {loading && notifications.length === 0 ? (
          <div className="flex items-center justify-center p-8 text-ink-secondary">
            <Loader2 className="w-5 h-5 animate-spin mr-2 text-violet-deep" />
            <span className="text-xs">Loading notifications...</span>
          </div>
        ) : notifications.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-10 px-4 text-center">
            <div className="w-10 h-10 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mb-2.5">
              <CheckCircle2 className="w-5 h-5" />
            </div>
            <h4 className="text-sm font-semibold text-ink mb-1">All caught up</h4>
            <p className="text-xs text-ink-secondary max-w-[220px]">
              No new notifications. All review quality and security checks are nominal.
            </p>
          </div>
        ) : (
          notifications.map(item => (
            <div
              key={item.id}
              onClick={() => handleItemClick(item)}
              className={`p-3.5 flex items-start gap-3 transition-colors cursor-pointer hover:bg-violet-soft/60 group ${
                !item.is_read ? 'bg-violet-deep/5 dark:bg-violet-deep/10' : ''
              }`}
            >
              {/* Severity & Event Icon */}
              <div className="relative shrink-0 mt-0.5">
                <div className="w-8 h-8 rounded-xl bg-canvas border border-border flex items-center justify-center">
                  {getEventIcon(item.category, item.severity)}
                </div>
                <span
                  className={`absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full ring-2 ring-surface ${getSeverityBadgeClass(
                    item.severity
                  )}`}
                />
              </div>

              {/* Notification Content */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-1 mb-0.5">
                  <h5 className="text-xs font-semibold text-ink truncate group-hover:text-violet-deep transition-colors">
                    {item.title}
                  </h5>
                  <span className="text-[10px] text-ink-secondary shrink-0 whitespace-nowrap">
                    {formatRelativeTime(item.created_at)}
                  </span>
                </div>
                <p className="text-xs text-ink-secondary line-clamp-2 leading-relaxed mb-1">
                  {item.message}
                </p>
                {item.action_url && (
                  <span className="inline-flex items-center gap-1 text-[11px] font-medium text-violet-deep hover:underline">
                    <span>Inspect details</span>
                    <ExternalLink className="w-2.5 h-2.5" />
                  </span>
                )}
              </div>

              {/* Unread indicator */}
              {!item.is_read && (
                <div className="shrink-0 mt-2">
                  <span className="block w-2 h-2 rounded-full bg-violet-deep ring-2 ring-surface" />
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Popover Footer */}
      <div className="p-2.5 border-t border-border bg-canvas/30 text-center">
        <NavLink
          to="/notifications"
          onClick={onClose}
          className="text-xs font-medium text-violet-deep hover:text-violet-deep/80 transition-colors inline-flex items-center justify-center w-full py-1.5 rounded-lg hover:bg-violet-soft/70"
        >
          View all in Notification Center &rarr;
        </NavLink>
      </div>
    </div>
  )
}
