import React from 'react'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  GitPullRequest,
  GitBranch,
  Shield,
  BarChart3,
  Cpu,
  History,
  Settings,
  ChevronLeft,
  ChevronRight,
  Sparkles,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { Avatar } from '@/components/ui/avatar'
import { useUser } from '@/hooks/useUser'
import { useTelemetry } from '@/hooks/useTelemetry'

interface NavItem {
  label: string
  to: string
  icon: React.ReactNode
  badge?: string
  end?: boolean
}

export const Sidebar: React.FC = () => {
  const [collapsed, setCollapsed] = React.useState(false)
  const { user } = useUser()
  const { criticalCount, highCount } = useTelemetry()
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
    { label: 'Analytics', to: '/analytics', icon: <BarChart3 className="w-4 h-4" /> },
    { label: 'Review History', to: '/reviews', icon: <History className="w-4 h-4" /> },
    { label: 'AI Settings', to: '/settings/ai', icon: <Cpu className="w-4 h-4" /> },
    { label: 'Settings', to: '/settings', icon: <Settings className="w-4 h-4" />, end: true },
  ]

  return (
    <aside
      className={cn(
        'hidden md:flex flex-col border-r border-border bg-surface transition-all duration-200 select-none z-30 shrink-0 h-screen sticky top-0 shadow-[1px_0_3px_0_rgba(31,32,35,0.02)]',
        collapsed ? 'w-20' : 'w-64'
      )}
    >
      {/* Brand Header */}
      <div className="flex items-center justify-between h-16 px-4 border-b border-border">
        <NavLink to="/" className="flex items-center gap-2.5 overflow-hidden group cursor-pointer" title="Back to Main Page">
          <div className="w-8 h-8 rounded-xl bg-violet-deep flex items-center justify-center shrink-0 shadow-[0_2px_10px_rgba(124,58,237,0.35)] transition-transform group-hover:scale-105">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          {!collapsed && (
            <div className="flex flex-col">
              <span className="font-bold text-base tracking-tight text-ink leading-tight group-hover:text-violet-deep transition-colors">REVORA</span>
              <span className="text-[10px] text-ink-secondary tracking-wider uppercase font-semibold">AI Code Review</span>
            </div>
          )}
        </NavLink>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="p-1.5 rounded-full text-ink-secondary hover:text-ink hover:bg-violet-soft border border-transparent hover:border-border transition-colors cursor-pointer"
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Nav List */}
      <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm font-medium transition-all group relative',
                isActive
                  ? 'bg-violet-soft text-ink font-semibold shadow-xs'
                  : 'text-ink-secondary hover:text-ink hover:bg-violet-soft/40'
              )
            }
          >
            {({ isActive }) => (
              <>
                <span className={cn('shrink-0 transition-colors', isActive ? 'text-violet-deep dark:text-violet' : 'text-ink-secondary group-hover:text-ink')}>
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
