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
  ChevronLeft,
  ChevronRight,
  Sparkles,
  Bell,
} from 'lucide-react'
import { cn, MARKETING_URL } from '@/lib/utils'
import { Avatar } from '@/components/ui/avatar'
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

export const Sidebar: React.FC = () => {
  const [collapsed, setCollapsed] = React.useState(false)
  const { user } = useUser()
  const { criticalCount, highCount } = useTelemetry()
  const { unreadCount } = useSharedNotificationStream()
  const totalThreats = criticalCount + highCount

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
    <aside
      className={cn(
        'hidden md:flex flex-col border-r border-border bg-surface transition-all duration-200 select-none z-30 shrink-0 h-screen sticky top-0 shadow-[1px_0_3px_0_rgba(31,32,35,0.02)]',
        collapsed ? 'w-20' : 'w-64'
      )}
    >
      {/* Brand Header */}
      <div className="flex items-center justify-between h-16 px-4 border-b border-border">
        <a href={MARKETING_URL} className="flex items-center gap-2.5 overflow-hidden group cursor-pointer" title="Back to Main Page">
          <div className="w-8 h-8 rounded-[8px] bg-primary flex items-center justify-center shrink-0 shadow-[0_0_14px_rgba(113,112,255,0.35)] transition-transform group-hover:scale-105">
            <Sparkles className="w-4 h-4 text-[#08090A]" />
          </div>
          {!collapsed && (
            <div className="flex flex-col">
              <span className="font-bold text-base tracking-tight text-ink leading-tight group-hover:text-primary transition-colors">REVORA</span>
              <span className="text-[10px] text-ink-secondary tracking-wider uppercase font-semibold">AI Code Review</span>
            </div>
          )}
        </a>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="p-1.5 rounded-full text-ink-secondary hover:text-ink hover:bg-white/5 border border-transparent hover:border-border transition-colors cursor-pointer"
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Nav List */}
      <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
        {filteredNavItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 px-3.5 py-2.5 rounded-[8px] text-xs sm:text-sm font-medium transition-all group relative',
                isActive
                  ? 'bg-white/5 text-ink font-[510] border border-border/80 shadow-xs'
                  : 'text-ink-secondary hover:text-ink hover:bg-white/[0.03]'
              )
            }
          >
            {({ isActive }) => (
              <>
                <span className={cn('shrink-0 transition-colors', isActive ? 'text-primary' : 'text-ink-secondary group-hover:text-ink')}>
                  {item.icon}
                </span>
                {!collapsed && <span className="truncate">{item.label}</span>}
                {!collapsed && item.badge && (
                  <span className="ml-auto text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/60">
                    {item.badge}
                  </span>
                )}
                {collapsed && (
                  <div className="absolute left-full ml-3 px-2.5 py-1 bg-ink text-canvas rounded-md text-xs whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity z-50 shadow-lg border border-border">
                    {item.label}
                  </div>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* User Footer Profile */}
      <div className="p-3 border-t border-border">
        <NavLink
          to="/settings"
          className="flex items-center gap-3 p-2 rounded-xl hover:bg-violet-soft/60 transition-colors group"
        >
          <Avatar src={user.avatar_url} fallback={user.display_name} size="sm" />
          {!collapsed && (
            <div className="flex flex-col min-w-0">
              <span className="text-xs font-semibold text-ink truncate group-hover:text-violet-deep">{user.display_name}</span>
              <span className="text-[10px] text-ink-secondary truncate">@{user.username}</span>
            </div>
          )}
        </NavLink>
      </div>
    </aside>
  )
}
