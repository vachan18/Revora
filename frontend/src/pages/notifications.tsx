import React, { useState, useEffect, useCallback, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Bell,
  CheckCheck,
  Archive,
  Search,
  Filter,
  ShieldAlert,
  GitPullRequest,
  Database,
  Sparkles,
  ExternalLink,
  CheckCircle2,
  Loader2,
  Trash2,
  Check,
} from 'lucide-react'
import { notificationApi } from '@/services/api'
import { notifyNotificationsUpdated } from '@/hooks/useNotificationStream'
import type { NotificationItem } from '@/types/toast'
import { formatRelativeTime } from '@/lib/utils'

type CategoryTab = 'all' | 'unread' | 'security' | 'pull_request' | 'repository' | 'ai_engine'
type SeverityFilter = 'all' | 'critical' | 'high' | 'medium' | 'low'

export const NotificationsPage: React.FC = () => {
  const navigate = useNavigate()
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [loadingMore, setLoadingMore] = useState<boolean>(false)
  const [hasMore, setHasMore] = useState<boolean>(true)
  const [offset, setOffset] = useState<number>(0)
  const limit = 20

  const [activeTab, setActiveTab] = useState<CategoryTab>('all')
  const [severityFilter, setSeverityFilter] = useState<SeverityFilter>('all')
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [actionInProgress, setActionInProgress] = useState<boolean>(false)

  const fetchNotifications = useCallback(
    async (currentOffset: number, append: boolean = false) => {
      if (append) {
        setLoadingMore(true)
      } else {
        setLoading(true)
      }

      try {
        const categoryParam =
          activeTab !== 'all' && activeTab !== 'unread' ? activeTab : undefined
        const unreadParam = activeTab === 'unread' ? true : undefined
        const severityParam = severityFilter !== 'all' ? severityFilter : undefined

        const items = await notificationApi.list({
          limit,
          offset: currentOffset,
          unread_only: unreadParam,
          category: categoryParam,
          severity: severityParam,
          include_archived: false,
        })

        if (append) {
          setNotifications(prev => [...prev, ...items])
        } else {
          setNotifications(items)
        }
        setHasMore(items.length === limit)
      } catch {
        // Handle error gracefully
      } finally {
        setLoading(false)
        setLoadingMore(false)
      }
    },
    [activeTab, severityFilter]
  )

  useEffect(() => {
    setOffset(0)
    setSelectedIds(new Set())
    fetchNotifications(0, false)
  }, [fetchNotifications])

  const handleLoadMore = () => {
    const nextOffset = offset + limit
    setOffset(nextOffset)
    fetchNotifications(nextOffset, true)
  }

  const filteredNotifications = useMemo(() => {
    if (!searchQuery.trim()) return notifications
    const query = searchQuery.toLowerCase()
    return notifications.filter(
      item =>
        item.title.toLowerCase().includes(query) ||
        item.message.toLowerCase().includes(query) ||
        (item.action_url && item.action_url.toLowerCase().includes(query))
    )
  }, [notifications, searchQuery])

  const handleToggleSelect = (id: string) => {
    setSelectedIds(prev => {
      const next = new Set(prev)
      if (next.has(id)) {
        next.delete(id)
      } else {
        next.add(id)
      }
      return next
    })
  }

  const handleSelectAll = () => {
    if (selectedIds.size === filteredNotifications.length) {
      setSelectedIds(new Set())
    } else {
      setSelectedIds(new Set(filteredNotifications.map(n => n.id)))
    }
  }

  const handleMarkAllRead = async () => {
    setActionInProgress(true)
    try {
      const categoryParam =
        activeTab !== 'all' && activeTab !== 'unread' ? activeTab : undefined
      await notificationApi.markAllRead({ category: categoryParam })
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })))
      notifyNotificationsUpdated()
    } catch {
      // Ignore error
    } finally {
      setActionInProgress(false)
    }
  }

  const handleArchiveSelected = async () => {
    if (selectedIds.size === 0 || actionInProgress) return
    setActionInProgress(true)
    try {
      const idsToArchive = Array.from(selectedIds)
      await Promise.all(idsToArchive.map(id => notificationApi.archive(id)))
      setNotifications(prev => prev.filter(n => !selectedIds.has(n.id)))
      setSelectedIds(new Set())
      notifyNotificationsUpdated()
    } catch {
      // Ignore error
    } finally {
      setActionInProgress(false)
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
        // Continue navigation
      }
    }
    if (item.action_url) {
      navigate(item.action_url)
    }
  }

  const handleSingleArchive = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation()
    try {
      await notificationApi.archive(id)
      setNotifications(prev => prev.filter(n => n.id !== id))
      setSelectedIds(prev => {
        const next = new Set(prev)
        next.delete(id)
        return next
      })
      notifyNotificationsUpdated()
    } catch {
      // Ignore error
    }
  }

  const handleSingleMarkRead = async (e: React.MouseEvent, item: NotificationItem) => {
    e.stopPropagation()
    if (item.is_read) return
    try {
      await notificationApi.markAsRead(item.id)
      setNotifications(prev =>
        prev.map(n => (n.id === item.id ? { ...n, is_read: true } : n))
      )
      notifyNotificationsUpdated()
    } catch {
      // Ignore error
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

  const getSeverityBadge = (severity: string) => {
    const s = severity.toLowerCase()
    if (s === 'critical') {
      return (
        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800/60 uppercase">
          Critical
        </span>
      )
    }
    if (s === 'high') {
      return (
        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-50 dark:bg-amber-950/40 text-amber-600 dark:text-amber-400 border border-amber-200 dark:border-amber-800/60 uppercase">
          High
        </span>
      )
    }
    if (s === 'medium') {
      return (
        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 dark:bg-indigo-950/40 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800/60 uppercase">
          Medium
        </span>
      )
    }
    return (
      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-50 dark:bg-slate-900/40 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-800 uppercase">
        {s || 'Info'}
      </span>
    )
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-ink">Notification Center</h1>
            <span className="px-2 py-0.5 text-xs font-semibold rounded-full bg-violet-soft text-violet-deep border border-violet-deep/20">
              Live
            </span>
          </div>
          <p className="text-sm text-ink-secondary mt-1">
            Real-time security findings, pull request reviews, repository events, and system alerts.
          </p>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2.5">
          {selectedIds.size > 0 && (
            <button
              onClick={handleArchiveSelected}
              disabled={actionInProgress}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 text-rose-700 dark:text-rose-300 text-xs font-semibold hover:bg-rose-100 transition-colors cursor-pointer disabled:opacity-50"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Archive Selected ({selectedIds.size})</span>
            </button>
          )}

          <button
            onClick={handleMarkAllRead}
            disabled={actionInProgress}
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border border-border bg-surface text-ink text-xs font-semibold hover:border-violet-deep hover:text-violet-deep transition-colors cursor-pointer shadow-xs disabled:opacity-50"
          >
            <CheckCheck className="w-3.5 h-3.5" />
            <span>Mark all as read</span>
          </button>
        </div>
      </div>

      {/* Category Tabs */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1 border-b border-border/60 scrollbar-none">
        {[
          { key: 'all', label: 'All Notifications' },
          { key: 'unread', label: 'Unread' },
          { key: 'security', label: 'Security Alerts' },
          { key: 'pull_request', label: 'Pull Requests' },
          { key: 'repository', label: 'Repositories & Webhooks' },
          { key: 'ai_engine', label: 'AI Engine' },
        ].map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key as CategoryTab)}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
              activeTab === tab.key
                ? 'bg-violet-deep text-white shadow-xs'
                : 'text-ink-secondary hover:text-ink hover:bg-canvas'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 bg-surface p-3 rounded-2xl border border-border shadow-xs">
        {/* Search */}
        <div className="relative flex-1">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-ink-secondary" />
          <input
            type="text"
            placeholder="Search by title, message, or file path..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-4 py-1.5 text-xs rounded-xl bg-canvas border border-border text-ink placeholder:text-ink-secondary/70 focus:outline-none focus:border-violet-deep"
          />
        </div>

        {/* Severity Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0">
          <div className="flex items-center gap-1 text-xs text-ink-secondary mr-1">
            <Filter className="w-3.5 h-3.5" />
            <span>Severity:</span>
          </div>
          {(['all', 'critical', 'high', 'medium', 'low'] as SeverityFilter[]).map(sev => (
            <button
              key={sev}
              onClick={() => setSeverityFilter(sev)}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium capitalize transition-colors cursor-pointer ${
                severityFilter === sev
                  ? 'bg-ink text-surface font-semibold'
                  : 'text-ink-secondary hover:text-ink hover:bg-canvas'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
      </div>

      {/* Notification List */}
      <div className="space-y-2.5">
        {/* Header bar for selection */}
        {filteredNotifications.length > 0 && (
          <div className="flex items-center justify-between px-3 py-1.5 text-xs text-ink-secondary">
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={
                  selectedIds.size === filteredNotifications.length &&
                  filteredNotifications.length > 0
                }
                onChange={handleSelectAll}
                className="rounded border-border text-violet-deep focus:ring-violet-deep cursor-pointer"
              />
              <span>Select all ({filteredNotifications.length})</span>
            </label>
            <span>Showing {filteredNotifications.length} alerts</span>
          </div>
        )}

        {loading ? (
          <div className="flex flex-col items-center justify-center py-20 text-ink-secondary bg-surface rounded-2xl border border-border">
            <Loader2 className="w-8 h-8 animate-spin text-violet-deep mb-3" />
            <p className="text-sm font-medium">Loading notifications...</p>
          </div>
        ) : filteredNotifications.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-20 px-4 text-center bg-surface rounded-2xl border border-border shadow-xs">
            <div className="w-12 h-12 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mb-3">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <h3 className="text-base font-semibold text-ink mb-1">All caught up</h3>
            <p className="text-xs text-ink-secondary max-w-sm">
              {searchQuery
                ? `No notifications found matching "${searchQuery}".`
                : 'No alerts in this category. All automated review and security gates are passing.'}
            </p>
          </div>
        ) : (
          filteredNotifications.map(item => (
            <div
              key={item.id}
              onClick={() => handleItemClick(item)}
              className={`p-4 rounded-2xl border transition-all cursor-pointer flex items-start gap-4 group ${
                !item.is_read
                  ? 'bg-violet-deep/5 dark:bg-violet-deep/10 border-violet-deep/30 shadow-xs'
                  : 'bg-surface border-border hover:border-violet-deep/40 hover:shadow-xs'
              }`}
            >
              {/* Checkbox */}
              <div
                className="shrink-0 mt-1"
                onClick={e => {
                  e.stopPropagation()
                  handleToggleSelect(item.id)
                }}
              >
                <input
                  type="checkbox"
                  checked={selectedIds.has(item.id)}
                  onChange={() => {}}
                  className="rounded border-border text-violet-deep focus:ring-violet-deep cursor-pointer"
                />
              </div>

              {/* Event Icon */}
              <div className="relative shrink-0 mt-0.5">
                <div className="w-10 h-10 rounded-xl bg-canvas border border-border flex items-center justify-center">
                  {getEventIcon(item.category, item.severity)}
                </div>
              </div>

              {/* Main Information */}
              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2 mb-1">
                  <h4 className="text-sm font-semibold text-ink group-hover:text-violet-deep transition-colors truncate">
                    {item.title}
                  </h4>
                  {getSeverityBadge(item.severity)}
                  <span className="text-[11px] px-2 py-0.5 rounded-full bg-canvas text-ink-secondary border border-border">
                    {item.category.replace('_', ' ')}
                  </span>
                  {!item.is_read && (
                    <span className="w-2 h-2 rounded-full bg-violet-deep" title="Unread" />
                  )}
                </div>

                <p className="text-xs text-ink-secondary leading-relaxed mb-2">
                  {item.message}
                </p>

                <div className="flex items-center gap-4 text-[11px] text-ink-secondary">
                  <span>{formatRelativeTime(item.created_at)}</span>
                  {item.action_url && (
                    <span className="inline-flex items-center gap-1 font-medium text-violet-deep hover:underline">
                      <span>Inspect context</span>
                      <ExternalLink className="w-3 h-3" />
                    </span>
                  )}
                </div>
              </div>

              {/* Row Action Buttons */}
              <div className="flex items-center gap-1.5 shrink-0 opacity-80 group-hover:opacity-100 transition-opacity">
                {!item.is_read && (
                  <button
                    onClick={e => handleSingleMarkRead(e, item)}
                    className="p-1.5 rounded-lg text-ink-secondary hover:text-violet-deep hover:bg-canvas border border-transparent hover:border-border transition-colors cursor-pointer"
                    title="Mark as read"
                  >
                    <Check className="w-4 h-4" />
                  </button>
                )}
                <button
                  onClick={e => handleSingleArchive(e, item.id)}
                  className="p-1.5 rounded-lg text-ink-secondary hover:text-rose-500 hover:bg-canvas border border-transparent hover:border-border transition-colors cursor-pointer"
                  title="Archive notification"
                >
                  <Archive className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))
        )}

        {/* Load More Button */}
        {hasMore && !loading && filteredNotifications.length > 0 && (
          <div className="text-center pt-4 pb-2">
            <button
              onClick={handleLoadMore}
              disabled={loadingMore}
              className="px-5 py-2 rounded-xl border border-border bg-surface text-ink text-xs font-semibold hover:border-violet-deep hover:text-violet-deep transition-colors cursor-pointer disabled:opacity-50"
            >
              {loadingMore ? 'Loading more...' : 'Load more notifications'}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
