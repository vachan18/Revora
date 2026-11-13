import React from 'react'
import { useNavigate, useSearchParams, Link } from 'react-router-dom'
import { Sparkles, ArrowLeft, ExternalLink, Key, Play, ShieldAlert, CheckCircle2 } from 'lucide-react'
import { GithubIcon } from '@/components/ui/icons'
import { Button } from '@/components/ui/button'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { apiClient } from '@/services/api'

export const AuthPage: React.FC = () => {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [loading, setLoading] = React.useState(false)
  const [isConfigModalOpen, setIsConfigModalOpen] = React.useState(false)
  const [authSuccess, setAuthSuccess] = React.useState(false)

  // Handle OAuth callback token if redirected from backend
  React.useEffect(() => {
    const token = searchParams.get('token')
    if (token) {
      apiClient.setToken(token)
      localStorage.setItem('revora_token', token)
      setAuthSuccess(true)
      setTimeout(() => {
        navigate('/dashboard')
      }, 1000)
    }
  }, [searchParams, navigate])

  const handleGitHubLogin = async () => {
    setLoading(true)
    try {
      const res = await apiClient.get<{ configured: boolean; url: string | null; message: string }>('/auth/github/url')
      if (res && res.configured && res.url) {
        // Real GitHub OAuth redirect
        window.location.href = res.url
      } else {
        // GitHub OAuth credentials not configured in backend .env
        setLoading(false)
        setIsConfigModalOpen(true)
      }
    } catch (e) {
      // Backend offline or running in mock mode
      setLoading(false)
      setIsConfigModalOpen(true)
    }
  }

  const handleContinueAsDemo = () => {
    setIsConfigModalOpen(false)
    navigate('/dashboard')
  }

  return (
    <div className="min-h-screen bg-midnight text-white flex flex-col justify-center items-center px-4 relative selection:bg-electric-violet/30">
      <Link
        to="/"
        className="absolute top-8 left-8 inline-flex items-center gap-2 text-xs font-medium text-muted hover:text-white transition-colors"
      >
        <ArrowLeft className="w-4 h-4" />
        Back to Home
      </Link>

      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="w-12 h-12 rounded-2xl bg-electric-violet flex items-center justify-center mx-auto mb-4 shadow-[0_0_20px_rgba(139,92,246,0.5)]">
            <Sparkles className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Sign in to REVORA</h1>
          <p className="text-xs text-muted mt-1.5">Connect your GitHub account to start reviewing pull requests</p>
        </div>

        <Card className="border-border/90 bg-surface/90 shadow-2xl p-2">
          <CardHeader className="text-center pb-4">
            <CardTitle className="text-lg">Authorize Access</CardTitle>
            <CardDescription>
              We request read access to code and pull requests, and write access to review comments.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {authSuccess ? (
              <div className="p-4 rounded-xl bg-emerald-950/60 border border-emerald-800 text-center space-y-2">
                <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto" />
                <p className="text-sm font-semibold text-emerald-200">GitHub Authentication Successful!</p>
                <p className="text-xs text-emerald-400">Redirecting to your dashboard...</p>
              </div>
            ) : (
              <Button
                onClick={handleGitHubLogin}
                isLoading={loading}
                variant="primary"
                size="lg"
                className="w-full gap-3 shadow-[0_0_20px_rgba(139,92,246,0.35)]"
                leftIcon={<GithubIcon className="w-5 h-5" />}
              >
                Continue with GitHub
              </Button>
            )}

            <div className="p-3.5 rounded-lg bg-deep-navy border border-border/80 space-y-2 mt-4 text-xs text-muted">
              <div className="flex items-center gap-2 text-white font-medium">
                <Key className="w-3.5 h-3.5 text-purple-highlight" />
                <span>Zero Execution Sandbox</span>
              </div>
              <p className="text-[11px] leading-relaxed">
                Untrusted PR code is analyzed strictly as text data and is never executed on the host runtime.
              </p>
            </div>
          </CardContent>
        </Card>

        <p className="text-center text-xs text-muted mt-6">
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
          <div className="p-3.5 rounded-lg bg-amber-950/40 border border-amber-800/80 text-xs space-y-2">
            <div className="flex items-center gap-2 text-amber-300 font-medium">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>GitHub OAuth Client ID Not Yet Configured in .env</span>
            </div>
            <p className="text-amber-200/80 leading-relaxed">
              To perform live GitHub OAuth redirection, set <code className="bg-black/40 px-1 py-0.5 rounded text-white font-mono">GITHUB_CLIENT_ID</code> and <code className="bg-black/40 px-1 py-0.5 rounded text-white font-mono">GITHUB_CLIENT_SECRET</code> in your backend <code className="text-white font-mono">.env</code>.
            </p>
          </div>

          <div className="space-y-2 pt-2">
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
              className="w-full flex items-center justify-between p-2.5 rounded-lg text-xs font-medium text-muted hover:text-white bg-deep-navy border border-border hover:border-purple-highlight/40 transition-colors"
            >
              <span>Create GitHub App / OAuth Keys</span>
              <ExternalLink className="w-3.5 h-3.5 text-muted" />
            </a>
          </div>
        </div>
      </Dialog>
    </div>
  )
}
