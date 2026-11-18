import React from 'react'
import { useNavigate } from 'react-router-dom'
import {
  User as UserIcon,
  Bell,
  Palette,
  CheckCircle2,
  LogOut,
  Sun,
  Moon,
  Laptop,
  Check,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Avatar } from '@/components/ui/avatar'
import { useUser } from '@/hooks/useUser'
import { useTheme } from '@/hooks/useTheme'
import { apiClient, authApi } from '@/services/api'
import type { Theme } from '@/context/theme-context-def'

export const SettingsPage: React.FC = () => {
  const { user } = useUser()
  const { theme, resolvedTheme, setTheme } = useTheme()
  const navigate = useNavigate()
  const [saved, setSaved] = React.useState(false)

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault()
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  const handleLogout = async () => {
    try {
      await authApi.logout()
    } finally {
      apiClient.clearToken()
    }
    navigate('/login')
  }

  const themeOptions: { value: Theme; label: string; description: string; icon: React.ReactNode }[] = [
    {
      value: 'light',
      label: 'Light Mode',
      description: 'Airy, high-contrast Mixpanel aesthetic with #FAFAFA canvas and deep ink typography.',
      icon: <Sun className="w-5 h-5 text-amber-500" />,
    },
    {
      value: 'dark',
      label: 'Dark Mode',
      description: 'Refined, distraction-free #111116 canvas with #191920 surfaces and violet accents.',
      icon: <Moon className="w-5 h-5 text-violet" />,
    },
    {
      value: 'system',
      label: 'System Preference',
      description: 'Automatically synchronizes with your operating system appearance preferences.',
      icon: <Laptop className="w-5 h-5 text-ink-secondary" />,
    },
  ]

  return (
    <div className="space-y-6 animate-in fade-in duration-200 max-w-4xl">
      <PageHeader
        title="Account & Notification Preferences"
        description="Manage your profile information, GitHub installation links, and notification thresholds."
      >
        <Button
          onClick={handleLogout}
          variant="secondary"
          size="sm"
          className="text-rose-600 hover:bg-rose-50 hover:border-rose-200"
          leftIcon={<LogOut className="w-3.5 h-3.5" />}
          aria-label="Logout"
        >
          Sign Out
        </Button>
      </PageHeader>

      <form onSubmit={handleSave} className="space-y-6">
        {/* Profile Card */}
        <Card className="p-6 border-border bg-surface shadow-card space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base font-bold text-ink flex items-center gap-2">
              <UserIcon className="w-4 h-4 text-violet-deep" />
              <span>Developer Profile</span>
            </CardTitle>
            <CardDescription>Synchronized from your GitHub identity.</CardDescription>
          </CardHeader>

          <div className="flex items-center gap-4 pt-2">
            <Avatar src={user.avatar_url} fallback={user.display_name} size="lg" />
            <div>
              <h3 className="text-sm font-bold text-ink">{user.display_name}</h3>
              <p className="text-xs text-ink-secondary">@{user.username}</p>
              <div className="flex items-center gap-1.5 mt-1 text-[11px] text-emerald-700 font-semibold">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>GitHub OAuth Linked</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
            <div>
              <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-wider">Display Name</label>
              <Input defaultValue={user.display_name} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-wider">Email Address</label>
              <Input defaultValue={user.email} />
            </div>
          </div>
        </Card>

        {/* Notifications & Triage */}
        <Card className="p-6 border-border bg-surface shadow-card space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base font-bold text-ink flex items-center gap-2">
              <Bell className="w-4 h-4 text-violet-deep" />
              <span>Review Notifications</span>
            </CardTitle>
            <CardDescription>Determine when REVORA alerts you about pull request outcomes.</CardDescription>
          </CardHeader>

          <div className="space-y-3 pt-2">
            <label className="flex items-center gap-3 p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <input type="checkbox" defaultChecked className="accent-violet-deep w-4 h-4 cursor-pointer" />
              <div className="text-xs">
                <span className="font-bold text-ink block">Notify on Critical Security Findings</span>
                <span className="text-ink-secondary">Receive immediate alerts when review gates are blocked.</span>
              </div>
            </label>

            <label className="flex items-center gap-3 p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <input type="checkbox" defaultChecked className="accent-violet-deep w-4 h-4 cursor-pointer" />
              <div className="text-xs">
                <span className="font-bold text-ink block">Email Summary Reports</span>
                <span className="text-ink-secondary">Daily roll-up of review turnaround velocity and prevented bugs.</span>
              </div>
            </label>
          </div>
        </Card>

        {/* Theme Preference Switcher */}
        <Card className="p-6 border-border bg-surface shadow-card space-y-5">
          <CardHeader className="p-0 pb-1">
            <CardTitle className="text-base font-bold text-ink flex items-center gap-2">
              <Palette className="w-4 h-4 text-violet-deep" />
              <span>Theme & Visual Appearance</span>
            </CardTitle>
            <CardDescription>
              Select your preferred appearance for REVORA or synchronize automatically with your operating system.
            </CardDescription>
          </CardHeader>

          {/* Theme Switcher Options */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {themeOptions.map((opt) => {
              const isSelected = theme === opt.value
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setTheme(opt.value)}
                  className={`flex flex-col text-left p-4 rounded-xl border transition-all cursor-pointer relative ${
                    isSelected
                      ? 'border-violet-deep bg-violet-soft/30 shadow-xs ring-1 ring-violet-deep'
                      : 'border-border bg-canvas/60 hover:bg-surface-hover hover:border-border-hover'
                  }`}
                >
                  <div className="flex items-center justify-between w-full mb-2">
                    <div className="flex items-center gap-2">
                      <div className="p-1.5 rounded-lg bg-surface border border-border shadow-xs">
                        {opt.icon}
                      </div>
                      <span className="font-bold text-xs text-ink">{opt.label}</span>
                    </div>
                    {isSelected && (
                      <span className="w-5 h-5 rounded-full bg-violet-deep text-white flex items-center justify-center">
                        <Check className="w-3 h-3" />
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-ink-secondary leading-relaxed">{opt.description}</p>
                </button>
              )
            })}
          </div>

          {/* Active Palette Preview */}
          <div className="pt-2 border-t border-border/80">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold text-ink">Active Theme Palette</span>
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-violet-soft text-violet-deep border border-violet/30 capitalize">
                {resolvedTheme} Mode {theme === 'system' ? '(System)' : ''}
              </span>
            </div>
            <div className="flex items-center gap-2.5 flex-wrap">
              {resolvedTheme === 'dark' ? (
                <>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#111116] border border-[#34313F]" />
                    <span className="text-xs font-mono font-semibold text-ink">Canvas #111116</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#191920] border border-[#34313F]" />
                    <span className="text-xs font-mono font-semibold text-ink">Surface #191920</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#22222B] border border-[#34313F]" />
                    <span className="text-xs font-mono font-semibold text-ink">Elevated #22222B</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#F4F2F8]" />
                    <span className="text-xs font-mono font-semibold text-ink">Ink #F4F2F8</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#8FE5D9]" />
                    <span className="text-xs font-mono font-semibold text-ink">Accent #8FE5D9</span>
                  </div>
                </>
              ) : (
                <>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#FAFAFA] border border-[#E7E5EE]" />
                    <span className="text-xs font-mono font-semibold text-ink">Canvas #FAFAFA</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#FFFFFF] border border-[#E7E5EE]" />
                    <span className="text-xs font-mono font-semibold text-ink">Surface #FFFFFF</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#1F2023]" />
                    <span className="text-xs font-mono font-semibold text-ink">Ink #1F2023</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#A78BFA]" />
                    <span className="text-xs font-mono font-semibold text-ink">Violet #A78BFA</span>
                  </div>
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
                    <div className="w-4 h-4 rounded-full bg-[#C4F1ED] border border-[#E7E5EE]" />
                    <span className="text-xs font-mono font-semibold text-ink">Accent #C4F1ED</span>
                  </div>
                </>
              )}
            </div>
          </div>
        </Card>

        <div className="flex items-center justify-between pt-2">
          <Button
            type="button"
            onClick={handleLogout}
            variant="ghost"
            size="sm"
            className="text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
          >
            Logout of Session
          </Button>
          <Button type="submit" variant="primary" size="md">
            {saved ? 'Changes Saved!' : 'Save Preferences'}
          </Button>
        </div>
      </form>
    </div>
  )
}
