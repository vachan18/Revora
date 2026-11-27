import React from 'react'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  GitPullRequest,
  GitBranch,
  Shield,
  BarChart3,
  Cpu,
  Gauge,
  History,
  Settings,
  Sparkles,
  Bell,
  X,
} from 'lucide-react'
import { cn, MARKETING_URL } from '@/lib/utils'
import { Avatar } from '@/components/ui/avatar'
import { ThemeToggle } from '@/components/ui/theme-toggle'
import { useUser } from '@/hooks/useUser'
import { useTelemetry } from '@/hooks/useTelemetry'
import { useSharedNotificationStream } from '@/hooks/useSharedNotificationStream'
import { hasRequiredRole, type UserRole } from '@/types'

interface NavItem {
  label: string
  to: string
  icon: React.ReactNode
  badge?: string
  end?: boolean
  roles?: UserRole[]
}

interface MobileNavProps {
  open: boolean
  onClose: () => void
}

export const MobileNav: React.FC<MobileNavProps> = ({ open, onClose }) => {
  const { user } = useUser()
  const { criticalCount, highCount } = useTelemetry()
  const { unreadCount } = useSharedNotificationStream()
  const totalThreats = criticalCount + highCount
  if (!open) return null

  const navItems: NavItem[] = [
    { label: 'Dashboard', to: '/dashboard', icon: <LayoutDashboard className="w-4 h-4" />, end: true },
    { label: 'Repositories', to: '/repositories', icon: <GitBranch className="w-4 h-4" /> },
    { label: 'Pull Requests', to: '/pull-requests', icon: <GitPullRequest className="w-4 h-4" /> },
    {
      label: 'Security Center',
      to: '/security',
      icon: <Shield className="w-4 h-4" />,
      badge: totalThreats > 0 ? String(totalThreats) : undefined,
    },
    {
      label: 'Notifications',
      to: '/notifications',
      icon: <Bell className="w-4 h-4" />,
      badge: unreadCount > 0 ? String(unreadCount) : undefined,
    },
    { label: 'Analytics', to: '/analytics', icon: <BarChart3 className="w-4 h-4" /> },
    { label: 'Review History', to: '/reviews', icon: <History className="w-4 h-4" /> },
    { label: 'AI Usage', to: '/ai-usage', icon: <Gauge className="w-4 h-4" />, roles: ['admin'] },
    { label: 'AI Settings', to: '/settings/ai', icon: <Cpu className="w-4 h-4" />, roles: ['admin'] },
    { label: 'Settings', to: '/settings', icon: <Settings className="w-4 h-4" />, end: true, roles: ['admin', 'member'] },
  ]

  const filteredNavItems = navItems.filter((item) => {
    if (!item.roles) return true
    return hasRequiredRole(user.role, item.roles)
  })

  return (
    <div className="fixed inset-0 z-50 md:hidden flex">
      <div className="fixed inset-0 bg-ink/40 backdrop-blur-xs" onClick={onClose} />
      <div className="relative z-10 w-64 bg-surface h-full border-r border-border p-4 flex flex-col justify-between animate-in slide-in-from-left duration-200 shadow-2xl">
        <div>
          <div className="flex items-center justify-between pb-4 border-b border-border">
            <a href={MARKETING_URL} onClick={onClose} className="flex items-center gap-2.5 group cursor-pointer" title="Back to Main Page">
              <div className="w-8 h-8 rounded-[8px] bg-primary flex items-center justify-center shadow-xs transition-transform group-hover:scale-105">
                <Sparkles className="w-4 h-4 text-[#08090A]" />
              </div>
              <div className="flex flex-col">
                <span className="font-bold text-ink text-base tracking-tight leading-tight group-hover:text-primary transition-colors">REVORA</span>
                <span className="text-[10px] text-ink-secondary tracking-wider uppercase font-semibold">AI Code Review</span>
              </div>
            </a>
            <button
              onClick={onClose}
              className="p-1 rounded-full text-ink-secondary hover:text-ink hover:bg-white/5 cursor-pointer"
              aria-label="Close menu"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <nav className="mt-4 space-y-1">
            {filteredNavItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={onClose}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 px-3.5 py-2.5 rounded-[8px] text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-white/5 text-ink font-[510] border border-border/80'
                      : 'text-ink-secondary hover:text-ink hover:bg-white/[0.03]'
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span className={isActive ? 'text-primary' : 'text-ink-secondary'}>{item.icon}</span>
                    <span>{item.label}</span>
                    {item.badge && (
                      <span className="ml-auto text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/60">
                        {item.badge}
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="pt-4 border-t border-border flex items-center justify-between">
          <div className="flex items-center gap-2.5 min-w-0">
            <Avatar src={user.avatar_url} fallback={user.display_name} size="sm" />
            <div className="flex flex-col min-w-0">
              <span className="text-xs font-semibold text-ink truncate">{user.display_name}</span>
              <span className="text-[11px] text-ink-secondary truncate">@{user.username}</span>
            </div>
          </div>
          <ThemeToggle />
        </div>
      </div>
    </div>
  )
}
