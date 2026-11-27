import React, { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Bell, Search, ShieldAlert, ShieldCheck } from 'lucide-react'
import { GithubIcon } from '@/components/ui/icons'
import { Input } from '@/components/ui/input'
import { Avatar } from '@/components/ui/avatar'
import { ThemeToggle } from '@/components/ui/theme-toggle'
import { useUser } from '@/hooks/useUser'
import { useTelemetry } from '@/hooks/useTelemetry'
import { useSharedNotificationStream } from '@/hooks/useSharedNotificationStream'
import { NotificationPopover } from '@/components/notifications/notification-popover'

interface HeaderProps {
  onOpenMobileNav?: () => void
}

export const Header: React.FC<HeaderProps> = ({ onOpenMobileNav }) => {
  const { user } = useUser()
  const { criticalCount } = useTelemetry()
  const { unreadCount } = useSharedNotificationStream()
  const [isPopoverOpen, setIsPopoverOpen] = useState<boolean>(false)
  return (
    <header className="h-16 border-b border-border bg-surface/90 backdrop-blur-md sticky top-0 z-20 flex items-center justify-between px-4 md:px-8 shadow-[0_1px_2px_0_rgba(31,32,35,0.02)]">
      <div className="flex items-center gap-3 flex-1 max-w-md">
        <button
          onClick={onOpenMobileNav}
          className="md:hidden p-2 rounded-xl border border-border bg-surface text-ink-secondary hover:text-ink hover:bg-violet-soft cursor-pointer"
          aria-label="Toggle navigation"
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        <div className="relative w-full hidden sm:block">
          <Input
            placeholder="Search PRs, repositories, or findings..."
            leftIcon={<Search className="w-4 h-4 text-ink-secondary" />}
            className="h-9 text-xs bg-canvas/80 border-border focus:border-violet-deep"
          />
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <NavLink
          to="/security"
          className={
            criticalCount > 0
              ? 'hidden lg:flex items-center gap-1.5 px-3 py-1 rounded-full bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800/60 text-rose-700 dark:text-rose-300 text-xs font-semibold hover:bg-rose-100 dark:hover:bg-rose-950/70 transition-colors shadow-xs'
              : 'hidden lg:flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 text-emerald-700 dark:text-emerald-300 text-xs font-semibold hover:bg-emerald-100 dark:hover:bg-emerald-950/70 transition-colors shadow-xs'
          }
        >
          {criticalCount > 0 ? (
            <>
              <ShieldAlert className="w-3.5 h-3.5" />
              <span>{criticalCount} Critical Finding{criticalCount > 1 ? 's' : ''}</span>
            </>
          ) : (
            <>
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
              <span>0 Critical Findings</span>
            </>
          )}
        </NavLink>

        <div className="relative">
          <button
            type="button"
            onClick={() => setIsPopoverOpen(prev => !prev)}
            aria-expanded={isPopoverOpen}
            aria-haspopup="dialog"
            aria-label={unreadCount > 0 ? `Notifications (${unreadCount} unread)` : 'Notifications'}
            title={unreadCount > 0 ? `${unreadCount} unread notification${unreadCount > 1 ? 's' : ''}` : 'Notifications'}
            className="relative p-2 rounded-full text-ink-secondary hover:text-ink hover:bg-violet-soft border border-transparent hover:border-border transition-colors cursor-pointer"
          >
            <Bell className="w-4 h-4" />
            {unreadCount > 0 && (
              <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1.5 py-0.5 rounded-full bg-violet-deep text-white text-[10px] font-bold flex items-center justify-center ring-2 ring-surface shadow-xs animate-in zoom-in-75">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          <NotificationPopover
            isOpen={isPopoverOpen}
            onClose={() => setIsPopoverOpen(false)}
            unreadCount={unreadCount}
          />
        </div>

        <ThemeToggle />

        <a
          href="https://github.com/vachan18/revora"
          target="_blank"
          rel="noreferrer"
          className="p-2 rounded-full text-ink-secondary hover:text-ink hover:bg-violet-soft border border-transparent hover:border-border transition-colors"
          title="GitHub Repo"
        >
          <GithubIcon className="w-4 h-4" />
        </a>

        <div className="h-5 w-px bg-border mx-1" />

        <NavLink to="/settings" className="flex items-center gap-2">
          <Avatar src={user.avatar_url} fallback={user.display_name} size="sm" />
        </NavLink>
      </div>
    </header>
  )
}
