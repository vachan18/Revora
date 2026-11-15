import React from 'react'
import { useNavigate } from 'react-router-dom'
import {
  User as UserIcon,
  Bell,
  Palette,
  CheckCircle2,
  LogOut,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Avatar } from '@/components/ui/avatar'
import { useUser } from '@/hooks/useUser'

export const SettingsPage: React.FC = () => {
  const { user } = useUser()
  const navigate = useNavigate()
  const [saved, setSaved] = React.useState(false)

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault()
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  const handleLogout = () => {
    localStorage.removeItem('revora_token')
    navigate('/login')
  }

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

        {/* Theme Information */}
        <Card className="p-6 border-border bg-surface shadow-card space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base font-bold text-ink flex items-center gap-2">
              <Palette className="w-4 h-4 text-violet-deep" />
              <span>Appearance & Mixpanel Modern System</span>
            </CardTitle>
            <CardDescription>REVORA visual design system tokens and color hierarchy.</CardDescription>
          </CardHeader>

          <div className="flex items-center gap-3 pt-2 flex-wrap">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
              <div className="w-5 h-5 rounded-full bg-[#1F2023] border border-border shadow-xs" />
              <span className="text-xs font-mono font-semibold text-ink">Ink #1F2023</span>
            </div>
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
              <div className="w-5 h-5 rounded-full bg-[#7C3AED] shadow-xs" />
              <span className="text-xs font-mono font-semibold text-ink">Violet Deep #7C3AED</span>
            </div>
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
              <div className="w-5 h-5 rounded-full bg-[#A78BFA] shadow-xs" />
              <span className="text-xs font-mono font-semibold text-ink">Lavender #A78BFA</span>
            </div>
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-canvas border border-border">
              <div className="w-5 h-5 rounded-full bg-[#C4F1ED] border border-border shadow-xs" />
              <span className="text-xs font-mono font-semibold text-ink">Mint Accent #C4F1ED</span>
            </div>
            <span className="text-xs text-ink-secondary font-semibold ml-2">Light Mode SaaS (Active)</span>
          </div>
        </Card>

        <div className="flex items-center justify-between pt-2">
          <Button
            type="button"
            onClick={handleLogout}
            variant="ghost"
            size="sm"
            className="text-rose-600 hover:bg-rose-50"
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
