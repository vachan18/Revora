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

interface NavItem {
  label: string
  to: string
  icon: React.ReactNode
  badge?: string
}

export const Sidebar: React.FC = () => {
  const [collapsed, setCollapsed] = React.useState(false)
  const { user } = useUser()

  const navItems: NavItem[] = [
    { label: 'Dashboard', to: '/dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { label: 'Repositories', to: '/repositories', icon: <GitBranch className="w-4 h-4" /> },
    { label: 'Pull Requests', to: '/pull-requests', icon: <GitPullRequest className="w-4 h-4" /> },
    { label: 'Security Center', to: '/security', icon: <Shield className="w-4 h-4" />, badge: '5' },
    { label: 'Analytics', to: '/analytics', icon: <BarChart3 className="w-4 h-4" /> },
    { label: 'Review History', to: '/reviews', icon: <History className="w-4 h-4" /> },
    { label: 'AI Settings', to: '/settings/ai', icon: <Cpu className="w-4 h-4" /> },
    { label: 'Settings', to: '/settings', icon: <Settings className="w-4 h-4" /> },
  ]

  return (
    <aside
      className={cn(
        'hidden md:flex flex-col border-r border-border bg-deep-navy transition-all duration-200 select-none z-30 shrink-0 h-screen sticky top-0',
        collapsed ? 'w-18' : 'w-64'
      )}
    >
      {/* Brand Header */}
      <div className="flex items-center justify-between h-16 px-4 border-b border-border/80">
        <NavLink to="/dashboard" className="flex items-center gap-2.5 overflow-hidden">
          <div className="w-8 h-8 rounded-lg bg-electric-violet flex items-center justify-center shrink-0 shadow-[0_0_12px_rgba(139,92,246,0.5)]">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          {!collapsed && (
            <div className="flex flex-col">
              <span className="font-bold text-base tracking-tight text-white leading-tight">REVORA</span>
              <span className="text-[10px] text-muted tracking-wider uppercase font-semibold">AI Code Review</span>
            </div>
          )}
        </NavLink>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="p-1.5 rounded-md text-muted hover:text-white hover:bg-surface border border-transparent hover:border-border transition-colors"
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
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-all group relative',
                isActive
                  ? 'bg-electric-violet/15 text-white border border-electric-violet/30 shadow-[inset_0_0_12px_rgba(139,92,246,0.1)]'
                  : 'text-muted hover:text-white hover:bg-surface/80 border border-transparent'
              )
            }
          >
            <span className="text-purple-highlight shrink-0">{item.icon}</span>
            {!collapsed && <span className="truncate">{item.label}</span>}
            {!collapsed && item.badge && (
              <span className="ml-auto text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-error/20 text-error border border-error/30">
                {item.badge}
              </span>
            )}
            {collapsed && (
              <div className="absolute left-full ml-3 px-2 py-1 bg-surface border border-border rounded-md text-xs text-white whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity z-50 shadow-lg">
                {item.label}
              </div>
            )}
          </NavLink>
        ))}
      </nav>

      {/* User Footer */}
      <div className="p-3 border-t border-border/80">
        <NavLink
          to="/settings"
          className="flex items-center gap-3 p-2 rounded-lg hover:bg-surface border border-transparent hover:border-border transition-colors group"
        >
          <Avatar src={user.avatar_url} fallback={user.display_name} size="sm" />
          {!collapsed && (
            <div className="flex flex-col min-w-0">
              <span className="text-xs font-semibold text-white truncate">{user.display_name}</span>
              <span className="text-[11px] text-muted truncate">@{user.username}</span>
            </div>
          )}
        </NavLink>
      </div>
    </aside>
  )
}

