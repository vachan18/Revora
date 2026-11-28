import React from 'react'
import { useNavigate } from 'react-router-dom'
import {
  User as UserIcon,
  Bell,
  Palette,
  ShieldCheck,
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
import { Skeleton } from '@/components/ui/skeleton'
import { useUser } from '@/hooks/useUser'
import { useTheme } from '@/hooks/useTheme'
import { useToast } from '@/hooks/useToast'
import { apiClient, authApi, notificationApi } from '@/services/api'
import type { Theme } from '@/context/theme-context-def'
import type { NotificationPreference } from '@/types/toast'
import { getUserDisplayName, getUserHandle } from '@/types'

export const SettingsPage: React.FC = () => {
  const { user, clearUser } = useUser()
  const { theme, resolvedTheme, setTheme } = useTheme()
  const { success, error: toastError } = useToast()
  const navigate = useNavigate()
  const [saved, setSaved] = React.useState(false)
  const [loadingPrefs, setLoadingPrefs] = React.useState(true)
  const [savingPrefs, setSavingPrefs] = React.useState(false)
  const [prefs, setPrefs] = React.useState<NotificationPreference>({
    id: '',
    user_id: user?.id ?? '',
    notify_critical_findings: true,
    notify_high_findings: true,
    notify_review_completed: true,
    notify_review_failed: true,
    notify_repo_sync: false,
    notify_webhook_failures: true,
    notify_ai_failures: true,
    email_notifications_enabled: false,
    email_daily_digest: false,
    digest_frequency: 'daily',
  })

  React.useEffect(() => {
    let mounted = true
    const fetchPrefs = async () => {
      try {
        const data = await notificationApi.getPreferences()
        if (mounted && data) {
          setPrefs(data)
        }
      } catch {
        // Fallback to defaults on error
      } finally {
        if (mounted) setLoadingPrefs(false)
      }
    }
    fetchPrefs()
    return () => {
      mounted = false
    }
  }, [])

  const handleTogglePref = (key: keyof NotificationPreference) => {
    // Critical findings cannot be suppressed per compliance rule
    if (key === 'notify_critical_findings') return

    setPrefs((prev) => ({
      ...prev,
      [key]: !prev[key],
    }))
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setSavingPrefs(true)
    try {
      const updated = await notificationApi.updatePreferences({
        notify_critical_findings: true, // Always enforce compliance
        notify_high_findings: prefs.notify_high_findings,
        notify_review_completed: prefs.notify_review_completed,
        notify_review_failed: prefs.notify_review_failed,
        notify_repo_sync: prefs.notify_repo_sync,
        notify_webhook_failures: prefs.notify_webhook_failures,
        notify_ai_failures: prefs.notify_ai_failures,
        email_notifications_enabled: prefs.email_notifications_enabled,
        email_daily_digest: prefs.email_daily_digest,
        digest_frequency: prefs.digest_frequency,
      })
      setPrefs(updated)
      setSaved(true)
      success('Preferences Saved', 'Notification rules and delivery thresholds updated successfully.')
      setTimeout(() => setSaved(false), 2500)
    } catch {
      toastError('Save Failed', 'Could not save notification preferences. Please try again.')
    } finally {
      setSavingPrefs(false)
    }
  }

  const handleLogout = async () => {
    try {
      await authApi.logout()
    } finally {
      apiClient.clearToken()
      // Forget the profile so the next sign-in in this tab never sees this user (Issue #228).
      clearUser()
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
            <CardDescription>Your account details.</CardDescription>
          </CardHeader>

          {user ? (
            <React.Fragment key={user.id}>
              <div className="flex items-center gap-4 pt-2">
                <Avatar fallback={getUserDisplayName(user)} alt={getUserDisplayName(user)} size="lg" />
                <div>
                  <h3 className="text-sm font-bold text-ink">{getUserDisplayName(user)}</h3>
                  <p className="text-xs text-ink-secondary">@{getUserHandle(user)}</p>
                  <div className="flex items-center gap-1.5 mt-1 text-[11px] text-ink-secondary font-semibold capitalize">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    <span>{user.role}</span>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-wider">Display Name</label>
                  <Input defaultValue={user.full_name ?? ''} />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-wider">Email Address</label>
                  <Input defaultValue={user.email} />
                </div>
              </div>
            </React.Fragment>
          ) : (
            <div className="flex items-center gap-4 pt-2" aria-busy="true">
              <Skeleton className="w-12 h-12 rounded-full" />
              <div className="space-y-2">
                <Skeleton className="h-3.5 w-32" />
                <Skeleton className="h-3 w-20" />
              </div>
              <span className="sr-only">Loading profile</span>
            </div>
          )}
        </Card>

        {/* Notifications & User Preferences Engine (Issue #95) */}
        <Card id="notifications" className="p-6 border-border bg-surface shadow-card space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base font-bold text-ink flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Bell className="w-4 h-4 text-violet-deep" />
                <span>Notification Preferences & Live Delivery</span>
              </div>
              {loadingPrefs && (
                <span className="text-xs text-ink-secondary animate-pulse">Loading preferences...</span>
              )}
            </CardTitle>
            <CardDescription>
              Configure real-time event filtering, toast alerts, and email summary digests.
            </CardDescription>
          </CardHeader>

          <div className="space-y-3 pt-2">
            {/* Critical Security (Non-suppressible) */}
            <div className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border/80">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={true}
                  disabled
                  className="accent-violet-deep w-4 h-4 mt-0.5 opacity-80 cursor-not-allowed"
                />
                <div className="text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-ink">Critical Security Alerts</span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20">
                      Compliance Required
                    </span>
                  </div>
                  <span className="text-ink-secondary block mt-0.5">
                    Critical security vulnerabilities and blocked gates are permanently retained and dispatched.
                  </span>
                </div>
              </div>
            </div>

            {/* High Security Findings */}
            <label className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={prefs.notify_high_findings}
                  onChange={() => handleTogglePref('notify_high_findings')}
                  className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                />
                <div className="text-xs">
                  <span className="font-bold text-ink block">High Severity Security Findings</span>
                  <span className="text-ink-secondary">Receive immediate alerts when high-risk vulnerabilities or secrets are detected.</span>
                </div>
              </div>
            </label>

            {/* Review Completed */}
            <label className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={prefs.notify_review_completed}
                  onChange={() => handleTogglePref('notify_review_completed')}
                  className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                />
                <div className="text-xs">
                  <span className="font-bold text-ink block">Pull Request Review Completed</span>
                  <span className="text-ink-secondary">Instant notification when static analysis and AI automated reviews finish.</span>
                </div>
              </div>
            </label>

            {/* Review Failed */}
            <label className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={prefs.notify_review_failed}
                  onChange={() => handleTogglePref('notify_review_failed')}
                  className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                />
                <div className="text-xs">
                  <span className="font-bold text-ink block">Review Pipeline Execution Failures</span>
                  <span className="text-ink-secondary">Alert when review worker jobs fail or encounter unrecoverable errors.</span>
                </div>
              </div>
            </label>

            {/* Repo Sync */}
            <label className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={prefs.notify_repo_sync}
                  onChange={() => handleTogglePref('notify_repo_sync')}
                  className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                />
                <div className="text-xs">
                  <span className="font-bold text-ink block">Repository Synchronization</span>
                  <span className="text-ink-secondary">Notify when background repository scanning and webhook syncing complete.</span>
                </div>
              </div>
            </label>

            {/* Webhook Failures */}
            <label className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={prefs.notify_webhook_failures}
                  onChange={() => handleTogglePref('notify_webhook_failures')}
                  className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                />
                <div className="text-xs">
                  <span className="font-bold text-ink block">Webhook Delivery & Signature Failures</span>
                  <span className="text-ink-secondary">Alert on HMAC signature mismatches or dropped GitHub webhook events.</span>
                </div>
              </div>
            </label>

            {/* AI Failures */}
            <label className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
              <div className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={prefs.notify_ai_failures}
                  onChange={() => handleTogglePref('notify_ai_failures')}
                  className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                />
                <div className="text-xs">
                  <span className="font-bold text-ink block">AI Provider Downtime & Quota Warnings</span>
                  <span className="text-ink-secondary">Alert on model failovers, quota depletion, or token rate limits.</span>
                </div>
              </div>
            </label>

            {/* Email Preferences Divider */}
            <div className="pt-3 border-t border-border/80">
              <h4 className="text-xs font-bold text-ink mb-2">Email Delivery & Digest Channels</h4>

              <div className="space-y-3">
                <label className="flex items-start justify-between p-3.5 rounded-xl bg-canvas border border-border cursor-pointer hover:bg-violet-soft/30 transition-colors">
                  <div className="flex items-start gap-3">
                    <input
                      type="checkbox"
                      checked={prefs.email_notifications_enabled}
                      onChange={() => handleTogglePref('email_notifications_enabled')}
                      className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                    />
                    <div className="text-xs">
                      <span className="font-bold text-ink block">Enable Email Delivery</span>
                      <span className="text-ink-secondary">Receive important review alerts and digests directly to your verified address.</span>
                    </div>
                  </div>
                </label>

                {prefs.email_notifications_enabled && (
                  <div className="p-3.5 rounded-xl bg-canvas border border-border space-y-3 animate-in fade-in">
                    <label className="flex items-start gap-3 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={prefs.email_daily_digest}
                        onChange={() => handleTogglePref('email_daily_digest')}
                        className="accent-violet-deep w-4 h-4 mt-0.5 cursor-pointer"
                      />
                      <div className="text-xs">
                        <span className="font-bold text-ink block">Scheduled Review Summary Digest</span>
                        <span className="text-ink-secondary">Aggregated roll-up of pull request reviews, findings, and gate velocities.</span>
                      </div>
                    </label>

                    {prefs.email_daily_digest && (
                      <div className="pl-7 pt-1 flex items-center gap-3">
                        <label className="text-xs text-ink-secondary font-medium">Frequency:</label>
                        <select
                          value={prefs.digest_frequency}
                          onChange={(e) =>
                            setPrefs((prev) => ({
                              ...prev,
                              digest_frequency: e.target.value as 'daily' | 'weekly' | 'off',
                            }))
                          }
                          className="text-xs bg-surface border border-border rounded-lg px-2.5 py-1 text-ink focus:border-violet-deep focus:ring-1 focus:ring-violet-deep cursor-pointer"
                        >
                          <option value="daily">Daily Digest (Every Morning)</option>
                          <option value="weekly">Weekly Digest (Mondays)</option>
                        </select>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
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
          <Button type="submit" variant="primary" size="md" disabled={savingPrefs}>
            {savingPrefs ? 'Saving...' : saved ? 'Changes Saved!' : 'Save Preferences'}
          </Button>
        </div>
      </form>
    </div>
  )
}
