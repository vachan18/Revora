import React from 'react'
import { NavLink } from 'react-router-dom'
import { Bell, Search, ShieldAlert } from 'lucide-react'
import { GithubIcon } from '@/components/ui/icons'
import { Input } from '@/components/ui/input'
import { Avatar } from '@/components/ui/avatar'
import { useUser } from '@/hooks/useUser'

interface HeaderProps {
  onOpenMobileNav?: () => void
}

export const Header: React.FC<HeaderProps> = ({ onOpenMobileNav }) => {
  const { user } = useUser()
  return (
    <header className="h-16 border-b border-border bg-midnight/70 backdrop-blur-md sticky top-0 z-20 flex items-center justify-between px-4 md:px-8">
      <div className="flex items-center gap-3 flex-1 max-w-md">
        <button
          onClick={onOpenMobileNav}
          className="md:hidden p-2 rounded-lg border border-border bg-surface text-muted hover:text-white"
          aria-label="Toggle navigation"
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>

        <div className="relative w-full hidden sm:block">
          <Input
            placeholder="Search PRs, repositories, or findings..."
            leftIcon={<Search className="w-4 h-4 text-muted" />}
            className="h-9 text-xs bg-surface border-border/80 focus:border-electric-violet"
          />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <NavLink
          to="/security"
          className="hidden lg:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-error/10 border border-error/25 text-error text-xs font-medium hover:bg-error/20 transition-colors"
        >
          <ShieldAlert className="w-3.5 h-3.5" />
          <span>2 Critical Findings</span>
        </NavLink>

        <button
          className="relative p-2 rounded-lg text-muted hover:text-white hover:bg-surface border border-transparent hover:border-border transition-colors"
          aria-label="Notifications"
        >
          <Bell className="w-4 h-4" />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-electric-violet" />
        </button>

        <a
          href="https://github.com/vachan18/revora"
          target="_blank"
          rel="noreferrer"
          className="p-2 rounded-lg text-muted hover:text-white hover:bg-surface border border-transparent hover:border-border transition-colors"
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
