import React from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { Sparkles, Shield, Lock, ArrowLeft } from 'lucide-react'
import { GithubIcon } from '@/components/ui/icons'
import { Button } from '@/components/ui/button'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card'

export const AuthPage: React.FC = () => {
  const navigate = useNavigate()
  const [loading, setLoading] = React.useState(false)

  const handleGitHubLogin = () => {
    setLoading(true)
    setTimeout(() => {
      setLoading(false)
      navigate('/dashboard')
    }, 800)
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

            <div className="p-3.5 rounded-lg bg-deep-navy border border-border/80 space-y-2 mt-4 text-xs text-muted">
              <div className="flex items-center gap-2 text-white font-medium">
                <Lock className="w-3.5 h-3.5 text-purple-highlight" />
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
    </div>
  )
}
