import React from 'react'
import { Link } from 'react-router-dom'
import { Shield, Sparkles, GitPullRequest, ArrowRight, CheckCircle2, Zap, Terminal } from 'lucide-react'
import { Button } from '@/components/ui/button'

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-midnight text-white flex flex-col selection:bg-electric-violet/30">
      {/* Navigation */}
      <header className="h-20 border-b border-border/80 px-6 md:px-12 flex items-center justify-between max-w-7xl w-full mx-auto">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-electric-violet flex items-center justify-center shadow-[0_0_15px_rgba(139,92,246,0.5)]">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <span className="font-bold text-xl tracking-tight">REVORA</span>
        </div>
        <div className="flex items-center gap-4">
          <Link to="/auth">
            <Button variant="ghost" size="sm">Sign In</Button>
          </Link>
          <Link to="/dashboard">
            <Button variant="primary" size="sm" rightIcon={<ArrowRight className="w-4 h-4" />}>
              Open Dashboard
            </Button>
          </Link>
        </div>
      </header>

      {/* Hero Section */}
      <section className="flex-1 flex flex-col items-center justify-center text-center px-6 py-20 max-w-4xl mx-auto">
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-electric-violet/10 border border-electric-violet/30 text-purple-highlight text-xs font-semibold uppercase tracking-wider mb-8">
          <Sparkles className="w-3.5 h-3.5 text-electric-violet" />
          <span>Next-Gen GitHub Review Platform</span>
        </div>

        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight leading-[1.1] mb-6">
          AI that reviews.{' '}
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-electric-violet via-purple-highlight to-white">
            Intelligence that protects.
          </span>
        </h1>

        <p className="text-base sm:text-lg text-muted max-w-2xl mb-10 leading-relaxed">
          REVORA inspects Pull Requests in real-time, catching critical security vulnerabilities, subtle logic bugs, and architecture drift with evidence-backed recommendations before merging.
        </p>

        <div className="flex flex-col sm:flex-row items-center gap-4 w-full sm:w-auto">
          <Link to="/auth" className="w-full sm:w-auto">
            <Button variant="primary" size="lg" className="w-full sm:w-auto shadow-[0_0_25px_rgba(139,92,246,0.4)]">
              Connect with GitHub
            </Button>
          </Link>
          <Link to="/dashboard" className="w-full sm:w-auto">
            <Button variant="secondary" size="lg" className="w-full sm:w-auto" leftIcon={<Terminal className="w-4 h-4" />}>
              Explore Demo Workspace
            </Button>
          </Link>
        </div>

        {/* Feature Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-20 text-left w-full">
          <div className="p-6 rounded-xl border border-border bg-surface/70 hover:border-purple-highlight/40 transition-colors">
            <div className="w-10 h-10 rounded-lg bg-deep-navy border border-border flex items-center justify-center text-purple-highlight mb-4">
              <Shield className="w-5 h-5" />
            </div>
            <h3 className="text-base font-semibold text-white mb-2">Automated Security Gate</h3>
            <p className="text-xs text-muted leading-relaxed">
              Maps OWASP Top 10, CWE IDs, and dependency flaws directly on line-level diffs with CVSS severity scoring.
            </p>
          </div>

          <div className="p-6 rounded-xl border border-border bg-surface/70 hover:border-purple-highlight/40 transition-colors">
            <div className="w-10 h-10 rounded-lg bg-deep-navy border border-border flex items-center justify-center text-purple-highlight mb-4">
              <GitPullRequest className="w-5 h-5" />
            </div>
            <h3 className="text-base font-semibold text-white mb-2">Deep Diff Comprehension</h3>
            <p className="text-xs text-muted leading-relaxed">
              Considers surrounding file context and project dependencies, not just isolated lines, to avoid hallucinated reviews.
            </p>
          </div>

          <div className="p-6 rounded-xl border border-border bg-surface/70 hover:border-purple-highlight/40 transition-colors">
            <div className="w-10 h-10 rounded-lg bg-deep-navy border border-border flex items-center justify-center text-purple-highlight mb-4">
              <Zap className="w-5 h-5" />
            </div>
            <h3 className="text-base font-semibold text-white mb-2">Multi-Model Agility</h3>
            <p className="text-xs text-muted leading-relaxed">
              Plug in Google Gemini, Anthropic Claude, or OpenAI models with custom prompts and strict privacy isolation.
            </p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-border/60 py-8 px-6 text-center text-xs text-muted">
        <p>© 2026 REVORA. Built for high-velocity software engineering teams.</p>
      </footer>
    </div>
  )
}

