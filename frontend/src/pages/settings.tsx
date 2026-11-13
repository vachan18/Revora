import React from 'react'
import {
  User as UserIcon,
  Bell,
  Shield,
  Palette,
  CheckCircle2,
} from 'lucide-react'
import { GithubIcon } from '@/components/ui/icons'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Avatar } from '@/components/ui/avatar'
import { fixtureUser } from '@/fixtures'

export const SettingsPage: React.FC = () => {
  const [saved, setSaved] = React.useState(false)

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault()
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-200 max-w-4xl">
      <PageHeader
        title="Account & Notification Preferences"
        description="Manage your profile information, GitHub installation links, and notification thresholds."
      />

      <form onSubmit={handleSave} className="space-y-6">
        {/* Profile Card */}
        <Card className="p-6 border-border/80 bg-surface/90 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <UserIcon className="w-4 h-4 text-purple-highlight" />
              <span>Developer Profile</span>
            </CardTitle>
            <CardDescription>Synchronized from your GitHub identity.</CardDescription>
          </CardHeader>

          <div className="flex items-center gap-4 pt-2">
            <Avatar src={fixtureUser.avatar_url} fallback={fixtureUser.display_name} size="lg" />
            <div>
              <h3 className="text-sm font-semibold text-white">{fixtureUser.display_name}</h3>
              <p className="text-xs text-muted">@{fixtureUser.username}</p>
              <div className="flex items-center gap-2 mt-1 text-[11px] text-success">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>GitHub OAuth Linked</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
            <div>
              <label className="block text-xs font-medium text-muted mb-1.5">Display Name</label>
              <Input defaultValue={fixtureUser.display_name} />
            </div>
            <div>
              <label className="block text-xs font-medium text-muted mb-1.5">Email Address</label>
              <Input defaultValue={fixtureUser.email} />
            </div>
          </div>
        </Card>

        {/* Notifications & Triage */}
        <Card className="p-6 border-border/80 bg-surface/90 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <Bell className="w-4 h-4 text-purple-highlight" />
              <span>Review Notifications</span>
            </CardTitle>
            <CardDescription>Determine when REVORA alerts you about pull request outcomes.</CardDescription>
          </CardHeader>

          <div className="space-y-3 pt-2">
            <label className="flex items-center gap-3 p-3 rounded-lg bg-deep-navy border border-border/80 cursor-pointer">
              <input type="checkbox" defaultChecked className="accent-electric-violet w-4 h-4" />
              <div className="text-xs">
                <span className="font-medium text-white block">Notify on Critical Security Findings</span>
                <span className="text-muted">Receive immediate alerts when review gates are blocked.</span>
              </div>
            </label>

            <label className="flex items-center gap-3 p-3 rounded-lg bg-deep-navy border border-border/80 cursor-pointer">
              <input type="checkbox" defaultChecked className="accent-electric-violet w-4 h-4" />
              <div className="text-xs">
                <span className="font-medium text-white block">Email Summary Reports</span>
                <span className="text-muted">Daily roll-up of review turnaround velocity and prevented bugs.</span>
              </div>
            </label>
          </div>
        </Card>

        {/* Theme Information */}
        <Card className="p-6 border-border/80 bg-surface/90 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <Palette className="w-4 h-4 text-purple-highlight" />
              <span>Appearance & Color Palette</span>
            </CardTitle>
            <CardDescription>REVORA visual tokens.</CardDescription>
          </CardHeader>

          <div className="flex items-center gap-3 pt-2">
            <div className="w-8 h-8 rounded-lg bg-midnight border border-border" title="Midnight #080817" />
            <div className="w-8 h-8 rounded-lg bg-deep-navy border border-border" title="Deep Navy #101027" />
            <div className="w-8 h-8 rounded-lg bg-electric-violet" title="Electric Violet #8B5CF6" />
            <div className="w-8 h-8 rounded-lg bg-purple-highlight" title="Purple Highlight #A78BFA" />
            <span className="text-xs text-muted">Dark Mode Default (Active)</span>
          </div>
        </Card>

        <div className="flex justify-end pt-2">
          <Button type="submit" variant="primary" size="md">
            {saved ? 'Changes Saved!' : 'Save Preferences'}
          </Button>
        </div>
      </form>
    </div>
  )
}
