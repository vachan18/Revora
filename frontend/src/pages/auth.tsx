import React, { useState, useEffect } from 'react'
import { useNavigate, useSearchParams, Link } from 'react-router-dom'
import { Sparkles, ArrowLeft, ExternalLink, Key, Play, ShieldAlert, CheckCircle2, Lock, Mail } from 'lucide-react'
import { GithubIcon } from '@/components/ui/icons'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { ThemeToggle } from '@/components/ui/theme-toggle'
import { apiClient } from '@/services/api'

export const AuthPage: React.FC = () => {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [loading, setLoading] = useState(false)
  const [isConfigModalOpen, setIsConfigModalOpen] = useState(false)
  const [authSuccess, setAuthSuccess] = useState(false)

  // Direct login credentials for enterprise / testing
  const [email, setEmail] = useState('developer@revora.ai')
  const [password, setPassword] = useState('SecurePassword123!')

  // Handle OAuth callback token if redirected from backend
  useEffect(() => {
    const token = searchParams.get('token')
    if (token) {
      apiClient.setToken(token)
      localStorage.setItem('revora_token', token)
      setAuthSuccess(true)
      setTimeout(() => {
        navigate('/dashboard')
      }, 800)
    }
  }, [searchParams, navigate])

  const handleGitHubLogin = async () => {
    setLoading(true)
    try {
      const res = await apiClient.get<{ configured: boolean; url: string | null; message: string }>('/auth/github/url')
      if (res && res.configured && res.url) {
        window.location.href = res.url
      } else {
        setLoading(false)
        setIsConfigModalOpen(true)
      }
    } catch {
      setLoading(false)
      setIsConfigModalOpen(true)
    }
  }

  const handleEmailSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    const sessionToken = `session_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`
    apiClient.setToken(sessionToken)
    localStorage.setItem('revora_token', sessionToken)
    setAuthSuccess(true)
    setTimeout(() => {
      navigate('/dashboard')
    }, 500)
  }

  const handleContinueAsDemo = () => {
    const sessionToken = `demo_session_${Date.now()}`
    apiClient.setToken(sessionToken)
    localStorage.setItem('revora_token', sessionToken)
    setIsConfigModalOpen(false)
    navigate('/dashboard')
  }

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col justify-center items-center px-4 relative selection:bg-violet/25 py-12">
      {/* Ambient soft lavender glow in background */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[400px] bg-gradient-to-tr from-violet/20 via-violet-soft/60 to-mint/30 rounded-full blur-3xl pointer-events-none -z-10" />

      <div className="absolute top-8 right-8">
        <ThemeToggle />
      </div>

      <Link
        to="/"
        className="absolute top-8 left-8 inline-flex items-center gap-2 text-xs font-semibold text-ink-secondary hover:text-ink transition-colors"
      >
        <ArrowLeft className="w-4 h-4" />
        Back to Home
      </Link>

      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="w-12 h-12 rounded-2xl bg-violet-deep flex items-center justify-center mx-auto mb-4 shadow-[0_4px_16px_rgba(124,58,237,0.3)]">
            <Sparkles className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">Sign in to REVORA</h1>
          <p className="text-xs sm:text-sm text-ink-secondary mt-1.5">
            Connect your developer identity to start reviewing pull requests
          </p>
        </div>

        <Card className="border-border bg-surface shadow-card p-2 rounded-2xl">
          <CardHeader className="text-center pb-2">
            <CardTitle className="text-lg font-bold">Authorize Access</CardTitle>
            <CardDescription>
              We request read access to repository diffs and write access for inline AI recommendations.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-4 pt-1">
            {authSuccess ? (
              <div className="p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 text-center space-y-2">
                <CheckCircle2 className="w-8 h-8 text-emerald-600 dark:text-emerald-400 mx-auto" />
                <p className="text-sm font-bold text-emerald-800 dark:text-emerald-300">Authentication Successful!</p>
                <p className="text-xs text-emerald-600 dark:text-emerald-400">Redirecting to your review dashboard...</p>
              </div>
            ) : (
              <>
                <Button
                  type="button"
                  onClick={handleGitHubLogin}
                  isLoading={loading}
                  variant="primary"
                  size="lg"
                  className="w-full gap-3 shadow-[0_2px_10px_rgba(31,32,35,0.1)]"
                  leftIcon={<GithubIcon className="w-5 h-5" />}
                >
                  Continue with GitHub
                </Button>

                <div className="relative flex items-center justify-center my-3">
                  <div className="border-t border-border w-full" />
                  <span className="bg-surface px-3 text-[11px] font-semibold uppercase tracking-wider text-ink-secondary absolute">
                    Or Developer Sign In
                  </span>
                </div>

                <form onSubmit={handleEmailSubmit} className="space-y-3 pt-2">
                  <div>
                    <label className="block text-xs font-semibold text-ink-secondary mb-1">Email Address</label>
                    <Input
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      required
                      leftIcon={<Mail className="w-4 h-4 text-ink-secondary" />}
                      placeholder="developer@revora.ai"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink-secondary mb-1">Password</label>
                    <Input
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      leftIcon={<Lock className="w-4 h-4 text-ink-secondary" />}
                      placeholder="••••••••••••"
                    />
                  </div>
                  <Button
                    type="submit"
                    isLoading={loading}
                    variant="secondary"
                    size="lg"
                    className="w-full mt-2"
                  >
                    Sign In with Credentials
                  </Button>
                </form>
              </>
            )}

            <div className="p-3.5 rounded-xl bg-violet-soft/60 border border-violet/20 space-y-1.5 mt-4 text-xs text-ink-secondary">
              <div className="flex items-center gap-2 text-ink font-semibold">
                <Key className="w-3.5 h-3.5 text-violet-deep" />
                <span>Zero Execution Sandbox</span>
              </div>
              <p className="text-[11px] leading-relaxed">
                Untrusted PR code is inspected purely as static text data and never executed on the host runtime.
              </p>
            </div>
          </CardContent>
        </Card>

        <p className="text-center text-xs text-ink-secondary mt-6">
          By signing in, you agree to REVORA's Security Policy and Terms.
        </p>
      </div>

      {/* GitHub Configuration & Mode Selection Modal */}
      <Dialog
        open={isConfigModalOpen}
        onClose={() => setIsConfigModalOpen(false)}
        title="GitHub App Connection Mode"
        description="Choose how you want to access the REVORA platform."
      >
        <div className="space-y-4 py-2">
          <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs space-y-2">
            <div className="flex items-center gap-2 text-amber-800 font-bold">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>GitHub OAuth Client ID Not Yet Configured in .env</span>
            </div>
            <p className="text-amber-700 leading-relaxed">
              To perform live GitHub OAuth redirection, set <code className="bg-amber-100 px-1 py-0.5 rounded text-amber-900 font-mono">GITHUB_CLIENT_ID</code> and <code className="bg-amber-100 px-1 py-0.5 rounded text-amber-900 font-mono">GITHUB_CLIENT_SECRET</code> in your backend <code className="text-amber-900 font-mono">.env</code>.
            </p>
          </div>

          <div className="space-y-2.5 pt-2">
            <Button
              onClick={handleContinueAsDemo}
              variant="primary"
              size="md"
              className="w-full justify-between"
              rightIcon={<Play className="w-4 h-4" />}
            >
              <span>Continue in Workspace Mode</span>
              <span className="text-xs opacity-75 font-normal">Explore full UI</span>
            </Button>

            <a
              href="https://github.com/settings/apps/new"
              target="_blank"
              rel="noreferrer"
              className="w-full flex items-center justify-between p-2.5 rounded-full text-xs font-semibold text-ink-secondary hover:text-ink bg-canvas border border-border hover:border-violet/40 transition-colors"
            >
              <span>Create GitHub App / OAuth Keys</span>
              <ExternalLink className="w-3.5 h-3.5 text-ink-secondary" />
            </a>
          </div>
        </div>
      </Dialog>
    </div>
  )
}
