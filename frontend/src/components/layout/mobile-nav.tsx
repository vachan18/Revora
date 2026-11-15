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
  Sparkles,
  X,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { Avatar } from '@/components/ui/avatar'
import { useUser } from '@/hooks/useUser'

interface MobileNavProps {
  open: boolean
  onClose: () => void
}

export const MobileNav: React.FC<MobileNavProps> = ({ open, onClose }) => {
  const { user } = useUser()
  if (!open) return null

  const navItems = [
    { label: 'Dashboard', to: '/dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { label: 'Repositories', to: '/repositories', icon: <GitBranch className="w-4 h-4" /> },
    { label: 'Pull Requests', to: '/pull-requests', icon: <GitPullRequest className="w-4 h-4" /> },
    { label: 'Security Center', to: '/security', icon: <Shield className="w-4 h-4" /> },
    { label: 'Analytics', to: '/analytics', icon: <BarChart3 className="w-4 h-4" /> },
    { label: 'Review History', to: '/reviews', icon: <History className="w-4 h-4" /> },
    { label: 'AI Settings', to: '/settings/ai', icon: <Cpu className="w-4 h-4" /> },
    { label: 'Settings', to: '/settings', icon: <Settings className="w-4 h-4" /> },
  ]

  return (
    <div className="fixed inset-0 z-50 md:hidden flex">
      <div className="fixed inset-0 bg-black/70 backdrop-blur-xs" onClick={onClose} />
      <div className="relative z-10 w-64 bg-deep-navy h-full border-r border-border p-4 flex flex-col justify-between animate-in slide-in-from-left duration-200">
        <div>
          <div className="flex items-center justify-between pb-4 border-b border-border">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-electric-violet flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-white" />
              </div>
              <span className="font-bold text-white text-base">REVORA</span>
            </div>
            <button onClick={onClose} className="p-1 text-muted hover:text-white">
              <X className="w-5 h-5" />
            </button>
          </div>

          <nav className="mt-4 space-y-1">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onClose}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-electric-violet/15 text-white border border-electric-violet/30'
                      : 'text-muted hover:text-white hover:bg-surface'
                  )
                }
              >
                <span className="text-purple-highlight">{item.icon}</span>
                <span>{item.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="pt-4 border-t border-border flex items-center gap-3">
          <Avatar src={user.avatar_url} fallback={user.display_name} size="sm" />
          <div className="flex flex-col min-w-0">
            <span className="text-xs font-semibold text-white truncate">{user.display_name}</span>
            <span className="text-[11px] text-muted truncate">@{user.username}</span>
          </div>
        </div>
      </div>
    </div>
  )
}

