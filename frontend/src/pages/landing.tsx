import React from 'react'
import { Link } from 'react-router-dom'
import { Shield, Sparkles, GitPullRequest, ArrowRight, Zap, Terminal } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { ThemeToggle } from '@/components/ui/theme-toggle'

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col selection:bg-violet/25 relative overflow-x-hidden">
      {/* Ambient background glows */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[1000px] h-[550px] bg-gradient-to-b from-violet-soft/80 via-mint/15 to-transparent rounded-full blur-3xl pointer-events-none -z-10" />

      {/* Navigation */}
      <header className="h-20 border-b border-border/80 px-6 md:px-12 flex items-center justify-between max-w-7xl w-full mx-auto backdrop-blur-xs">
        <Link to="/" className="flex items-center gap-3 group cursor-pointer" title="REVORA">
          <div className="w-9 h-9 rounded-xl bg-violet-deep flex items-center justify-center shadow-[0_2px_12px_rgba(124,58,237,0.35)] transition-transform group-hover:scale-105">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <span className="font-bold text-xl tracking-tight text-ink group-hover:text-violet-deep transition-colors">REVORA</span>
        </Link>
        <div className="flex items-center gap-3">
          <ThemeToggle />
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
      <section className="flex-1 flex flex-col items-center justify-center text-center px-6 pt-16 pb-24 max-w-5xl mx-auto">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-violet-soft border border-violet/30 text-violet-deep text-xs font-semibold uppercase tracking-wider mb-8 shadow-xs">
          <Sparkles className="w-3.5 h-3.5 text-violet-deep" />
          <span>Next-Gen AI Code Review Platform</span>
        </div>

        <h1 className="text-4xl sm:text-6xl md:text-7xl font-extrabold tracking-tight leading-[1.08] mb-6 text-ink max-w-4xl">
          Code reviews that think.{' '}
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-violet-deep via-violet-tint to-violet">
            Intelligence that protects.
          </span>
        </h1>

        <p className="text-base sm:text-lg text-ink-secondary max-w-2xl mb-10 leading-relaxed font-normal">
          REVORA inspects Pull Requests in real-time, catching critical security vulnerabilities, subtle logic defects, and architecture regressions with evidence-backed suggestions before merging.
        </p>

        <div className="flex flex-col sm:flex-row items-center gap-3.5 w-full sm:w-auto">
          <Link to="/auth" className="w-full sm:w-auto">
            <Button variant="primary" size="lg" className="w-full sm:w-auto shadow-[0_4px_16px_rgba(31,32,35,0.12)]">
              Connect with GitHub
            </Button>
          </Link>
          <Link to="/dashboard" className="w-full sm:w-auto">
            <Button variant="secondary" size="lg" className="w-full sm:w-auto" leftIcon={<Terminal className="w-4 h-4 text-violet-deep" />}>
              Explore Demo Workspace
            </Button>
          </Link>
        </div>

        {/* Live Product Preview Mockup Container */}
        <div className="w-full max-w-4xl mt-16 rounded-2xl border border-border bg-surface p-4 sm:p-6 shadow-[0_20px_50px_rgba(31,32,35,0.08)] text-left relative overflow-hidden">
          <div className="flex items-center justify-between pb-4 border-b border-border/80">
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-rose-400" />
              <div className="w-3 h-3 rounded-full bg-amber-400" />
              <div className="w-3 h-3 rounded-full bg-emerald-400" />
              <span className="ml-2 font-mono text-xs text-ink-secondary font-medium">auth/jwt_handler.py — PR #42</span>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="mint" size="sm">96.4% Accuracy</Badge>
              <Badge variant="violet" size="sm">Gemini 2.5 Pro</Badge>
            </div>
          </div>

          <div className="py-4 font-mono text-xs space-y-1 bg-[#0D1117] text-slate-200 p-4 rounded-xl mt-3 overflow-x-auto">
            <div className="text-slate-500">// Vulnerable token validation signature</div>
            <div className="text-rose-400 bg-rose-950/40 px-2 py-0.5 rounded -mx-2">- payload = jwt.decode(token, verify=False)</div>
            <div className="text-emerald-400 bg-emerald-950/40 px-2 py-0.5 rounded -mx-2">+ payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])</div>
          </div>

          <div className="p-4 mt-3 rounded-xl bg-violet-soft/60 border border-violet/30 flex items-start justify-between gap-3 flex-wrap">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-800 border border-rose-200">
                  Critical Vulnerability
                </span>
                <span className="font-bold text-xs text-ink">CWE-347: Improper Verification of Cryptographic Signature</span>
              </div>
              <p className="text-xs text-ink-secondary">
                Disabling signature verification permits forgery of arbitrary user claims, leading to full authentication bypass.
              </p>
            </div>
            <Link to="/pull-requests">
              <Button variant="primary" size="sm">View Fix Proposal</Button>
            </Link>
          </div>
        </div>

        {/* Feature Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-20 text-left w-full">
          <div className="p-6 rounded-2xl border border-border bg-surface shadow-card hover:border-violet/40 hover:shadow-md transition-all">
            <div className="w-11 h-11 rounded-xl bg-violet-soft border border-violet/25 flex items-center justify-center text-violet-deep mb-4 shadow-xs">
              <Shield className="w-5 h-5" />
            </div>
            <h3 className="text-base font-bold text-ink mb-1.5 tracking-tight">Automated Security Gate</h3>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Detects OWASP Top 10 vulnerabilities, CWE IDs, and secret leaks directly on line-level diffs with verified CVSS scoring.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-border bg-surface shadow-card hover:border-violet/40 hover:shadow-md transition-all">
            <div className="w-11 h-11 rounded-xl bg-violet-soft border border-violet/25 flex items-center justify-center text-violet-deep mb-4 shadow-xs">
              <GitPullRequest className="w-5 h-5" />
            </div>
            <h3 className="text-base font-bold text-ink mb-1.5 tracking-tight">Deep Diff Comprehension</h3>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Synthesizes surrounding repository architecture, AST graphs, and caller hierarchies to eliminate noise and hallucinations.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-border bg-surface shadow-card hover:border-violet/40 hover:shadow-md transition-all">
            <div className="w-11 h-11 rounded-xl bg-violet-soft border border-violet/25 flex items-center justify-center text-violet-deep mb-4 shadow-xs">
              <Zap className="w-5 h-5" />
            </div>
            <h3 className="text-base font-bold text-ink mb-1.5 tracking-tight">Multi-Model Agility</h3>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Harness Google Gemini, Anthropic Claude, or OpenAI models with automated circuit breaker failover and cost tracking.
            </p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-border py-8 px-6 text-center text-xs text-ink-secondary bg-surface/50">
        <p>© 2026 REVORA. Built for high-velocity software engineering teams.</p>
      </footer>
    </div>
  )
}
