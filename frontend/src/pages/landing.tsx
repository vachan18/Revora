import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'motion/react'
import {
  Sparkles,
  ShieldAlert,
  ShieldCheck,
  GitPullRequest,
  GitBranch,
  ArrowRight,
  CheckCircle2,
  Terminal,
  Cpu,
  FileCode2,
  Check,
  ExternalLink,
  Code2,
  Lock,
  Layers,
  RefreshCw,
} from 'lucide-react'
import { GithubIcon } from '@/components/ui/icons'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { ThemeToggle } from '@/components/ui/theme-toggle'
import {
  type DemoFileKey,
  DEMO_FILES,
  INTELLIGENCE_PILLARS,
} from './landing-data'

export const LandingPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<DemoFileKey>('jwt')
  const [isFixStaged, setIsFixStaged] = useState<boolean>(false)
  const [activePillarIndex, setActivePillarIndex] = useState<number>(0)

  const activeDemo = DEMO_FILES[activeTab]
  const activePillar = INTELLIGENCE_PILLARS[activePillarIndex]

  const handleTabChange = (key: DemoFileKey) => {
    setActiveTab(key)
    setIsFixStaged(false)
  }

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col selection:bg-violet/25 relative overflow-x-hidden">
      {/* ─── Ambient Glow Gradients ────────────────────────────────────────── */}
      <div
        className="absolute top-0 left-1/2 -translate-x-1/2 w-[1100px] h-[580px] bg-gradient-to-b from-violet-soft/90 via-mint/10 to-transparent rounded-full blur-3xl pointer-events-none -z-10"
        aria-hidden="true"
      />
      <div
        className="absolute top-[800px] right-0 w-[500px] h-[500px] bg-gradient-to-bl from-violet-soft/40 via-transparent to-transparent rounded-full blur-3xl pointer-events-none -z-10"
        aria-hidden="true"
      />

      {/* ─── Sticky Navbar ─────────────────────────────────────────────────── */}
      <header className="h-18 border-b border-border/80 px-4 sm:px-8 md:px-12 flex items-center justify-between max-w-7xl w-full mx-auto backdrop-blur-md bg-canvas/80 sticky top-0 z-40 transition-colors">
        <Link to="/" className="flex items-center gap-3 group cursor-pointer" title="REVORA — AI Code Review">
          <div className="w-8 h-8 rounded-xl bg-violet-deep flex items-center justify-center shadow-[0_2px_10px_rgba(124,58,237,0.35)] transition-transform group-hover:scale-105">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div className="flex flex-col">
            <span className="font-bold text-lg tracking-tight text-ink group-hover:text-violet-deep transition-colors leading-none">
              REVORA
            </span>
            <span className="text-[10px] text-ink-secondary tracking-wider uppercase font-semibold mt-0.5">
              AI Code Review
            </span>
          </div>
        </Link>

        {/* Center Desktop Navigation Links */}
        <nav className="hidden lg:flex items-center gap-8 text-xs font-semibold text-ink-secondary">
          <a href="#preview" className="hover:text-ink transition-colors">
            Workspace Preview
          </a>
          <a href="#features" className="hover:text-ink transition-colors">
            Capabilities
          </a>
          <a href="#workflow" className="hover:text-ink transition-colors">
            Workflow
          </a>
          <a href="#intelligence" className="hover:text-ink transition-colors">
            Intelligence
          </a>
          <a href="#trust" className="hover:text-ink transition-colors">
            Architecture & Trust
          </a>
        </nav>

        {/* Right Action Buttons */}
        <div className="flex items-center gap-2 sm:gap-3">
          <ThemeToggle />
          <a
            href="https://github.com/vachan18/revora"
            target="_blank"
            rel="noreferrer"
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-border text-xs font-semibold text-ink-secondary hover:text-ink hover:bg-surface transition-colors"
          >
            <GithubIcon className="w-3.5 h-3.5 fill-current" />
            <span>GitHub</span>
          </a>
          <Link to="/auth">
            <Button variant="ghost" size="sm">
              Sign In
            </Button>
          </Link>
          <Link to="/dashboard">
            <Button variant="primary" size="sm" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
              Open Workspace
            </Button>
          </Link>
        </div>
      </header>

      {/* ─── Hero Section ──────────────────────────────────────────────────── */}
      <section className="flex flex-col items-center justify-center text-center px-4 sm:px-6 pt-16 sm:pt-20 pb-16 max-w-5xl mx-auto w-full">
        {/* Subtle Product Positioning Badge */}
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-violet-soft border border-violet/30 text-violet-deep dark:text-violet text-xs font-semibold uppercase tracking-wider mb-6 shadow-xs"
        >
          <Sparkles className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
          <span>Next-Gen AI Code Review Platform · Context-Aware PR Analysis</span>
        </motion.div>

        {/* Headline */}
        <motion.h1
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
          className="text-4xl sm:text-6xl md:text-7xl font-extrabold tracking-tight leading-[1.08] mb-6 text-ink max-w-4xl"
        >
          Code reviews that think.{' '}
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-violet-deep via-violet-tint to-violet">
            Intelligence that protects.
          </span>
        </motion.h1>

        {/* Supporting Description */}
        <motion.p
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.2 }}
          className="text-base sm:text-lg text-ink-secondary max-w-2xl mb-8 leading-relaxed font-normal"
        >
          REVORA automatically inspects GitHub pull requests in real time — understanding repository structure, AST
          graphs, and cross-file caller dependencies to identify security vulnerabilities, logical flaws, and
          architectural risks with developer-controlled, verified fix proposals before merge.
        </motion.p>

        {/* Action CTAs */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.3 }}
          className="flex flex-col sm:flex-row items-center gap-3.5 w-full sm:w-auto"
        >
          <Link to="/auth" className="w-full sm:w-auto">
            <Button
              variant="primary"
              size="lg"
              className="w-full sm:w-auto shadow-[0_4px_16px_rgba(31,32,35,0.12)]"
              leftIcon={<GithubIcon className="w-4 h-4 fill-current" />}
            >
              Connect with GitHub
            </Button>
          </Link>
          <Link to="/dashboard" className="w-full sm:w-auto">
            <Button
              variant="secondary"
              size="lg"
              className="w-full sm:w-auto"
              leftIcon={<Terminal className="w-4 h-4 text-violet-deep dark:text-violet" />}
            >
              Explore Demo Workspace
            </Button>
          </Link>
        </motion.div>

        {/* Trust / Capability Line below CTAs */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.6, delay: 0.4 }}
          className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 mt-8 text-xs text-ink-secondary font-medium"
        >
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
            <span>Zero training on private code</span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
            <span>Non-blocking CI/CD webhooks</span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
            <span>100% developer-controlled fixes</span>
          </div>
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
            <span>Multi-provider AI orchestration</span>
          </div>
        </motion.div>
      </section>

      {/* ─── Interactive PR Review Preview ─────────────────────────────────── */}
      <section id="preview" className="px-4 sm:px-6 py-8 max-w-5xl mx-auto w-full">
        <div className="w-full rounded-2xl border border-border bg-surface shadow-2xl relative overflow-hidden transition-all">
          {/* PR Header Bar */}
          <div className="p-4 sm:p-5 border-b border-border bg-surface-elevated flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex items-start sm:items-center gap-3">
              <div className="flex items-center gap-1.5 pt-1 sm:pt-0 shrink-0">
                <div className="w-3 h-3 rounded-full bg-rose-400" />
                <div className="w-3 h-3 rounded-full bg-amber-400" />
                <div className="w-3 h-3 rounded-full bg-emerald-400" />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-bold text-violet-deep dark:text-violet bg-violet-soft px-2 py-0.5 rounded-md border border-violet/20">
                  PR #42
                </span>
                <span className="font-semibold text-xs sm:text-sm text-ink tracking-tight">
                  feat(auth): harden cryptographic token validation and claim verification
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2 self-end sm:self-auto shrink-0">
              <Badge variant="success" size="sm">
                Review Completed (1.2s)
              </Badge>
              <Badge variant="violet" size="sm">
                Gemini 2.5 Pro
              </Badge>
            </div>
          </div>

          {/* Subheader: Metadata & Interactive File Tabs */}
          <div className="px-4 sm:px-6 pt-3 pb-2 border-b border-border bg-canvas/60 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs text-ink-secondary">
              <GitPullRequest className="w-3.5 h-3.5 text-violet-deep dark:text-violet" />
              <span className="font-mono text-[11px]">feat/token-hardening → main</span>
              <span className="text-border">·</span>
              <span>3 files changed</span>
              <span className="text-border">·</span>
              <span className="text-emerald-600 dark:text-emerald-400 font-mono font-medium">+48</span>
              <span className="text-rose-600 dark:text-rose-400 font-mono font-medium">-12</span>
            </div>

            {/* Interactive Tab Controls */}
            <div className="flex items-center gap-1.5 overflow-x-auto py-1">
              {(Object.keys(DEMO_FILES) as DemoFileKey[]).map((key) => {
                const item = DEMO_FILES[key]
                const isActive = activeTab === key
                return (
                  <button
                    key={key}
                    onClick={() => handleTabChange(key)}
                    className={`px-2.5 py-1 rounded-md text-xs font-mono font-medium transition-all cursor-pointer flex items-center gap-1.5 ${
                      isActive
                        ? 'bg-surface text-ink border border-border shadow-xs'
                        : 'text-ink-secondary hover:text-ink hover:bg-surface/50 border border-transparent'
                    }`}
                  >
                    <span>{item.path.split('/').pop()}</span>
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        item.severity === 'Critical'
                          ? 'bg-rose-500'
                          : item.severity === 'High'
                          ? 'bg-amber-500'
                          : 'bg-blue-500'
                      }`}
                    />
                  </button>
                )
              })}
            </div>
          </div>

          {/* Code Diff Surface (Syntax Dark Background) */}
          <div className="p-4 sm:p-6 bg-[#0D1117] text-slate-200 relative overflow-hidden font-mono text-xs">
            {/* Animated Scanning Beam Indicator */}
            <div
              className="absolute left-0 right-0 h-[2px] bg-gradient-to-r from-transparent via-violet to-transparent animate-scan-sweep pointer-events-none opacity-60"
              aria-hidden="true"
            />

            <div className="flex items-center justify-between pb-3 mb-3 border-b border-slate-800 text-[11px] text-slate-400">
              <span className="flex items-center gap-2">
                <FileCode2 className="w-3.5 h-3.5 text-violet" />
                <span className="text-slate-200 font-medium">{activeDemo.path}</span>
                <span className="text-slate-500">line {activeDemo.line}</span>
              </span>
              <span className="text-[10px] text-slate-400 uppercase tracking-wider">Unified Differential AST View</span>
            </div>

            <div className="space-y-1.5 overflow-x-auto py-2">
              <div className="text-slate-500 select-none">@@ -{activeDemo.line - 1},4 +{activeDemo.line - 1},4 @@</div>
              <div className="text-slate-400 select-none">
                <span className="inline-block w-8 text-slate-600">{activeDemo.line - 1}</span>
                <span>  def handle_request_security_context(request):</span>
              </div>
              <div className="text-rose-400 bg-rose-950/40 px-2 py-1 rounded -mx-2 flex items-center">
                <span className="inline-block w-8 text-rose-500/70 select-none">{activeDemo.line}</span>
                <span className="select-none text-rose-500 mr-2 font-bold">-</span>
                <span>{activeDemo.vulnerableSnippet}</span>
              </div>
              <div className="text-emerald-400 bg-emerald-950/40 px-2 py-1 rounded -mx-2 flex items-center">
                <span className="inline-block w-8 text-emerald-500/70 select-none">{activeDemo.line}</span>
                <span className="select-none text-emerald-500 mr-2 font-bold">+</span>
                <span>{activeDemo.suggestedFix}</span>
              </div>
              <div className="text-slate-400 select-none">
                <span className="inline-block w-8 text-slate-600">{activeDemo.line + 1}</span>
                <span>  return generate_response(payload)</span>
              </div>
            </div>
          </div>

          {/* Inline AI Review Finding Annotation Card */}
          <div className="p-4 sm:p-6 bg-surface-elevated border-t border-border flex flex-col gap-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="flex items-center gap-2 flex-wrap">
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                    activeDemo.severity === 'Critical'
                      ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800/60'
                      : activeDemo.severity === 'High'
                      ? 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800/60'
                      : 'bg-blue-50 text-blue-800 border-blue-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-blue-800/60'
                  }`}
                >
                  {activeDemo.severity} Severity (CVSS {activeDemo.cvss})
                </span>
                <span className="font-bold text-xs font-mono text-violet-deep dark:text-violet bg-violet-soft px-2 py-0.5 rounded-md border border-violet/20">
                  {activeDemo.cwe}
                </span>
                <span className="font-bold text-xs sm:text-sm text-ink">{activeDemo.cweTitle}</span>
              </div>

              <div className="text-[11px] text-ink-secondary flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                <span>Confidence: High</span>
              </div>
            </div>

            <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed">{activeDemo.description}</p>

            <div className="p-3 rounded-xl bg-canvas border border-border text-xs flex flex-col gap-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-ink text-[11px] uppercase tracking-wider">
                  Caller Impact & AST Context:
                </span>
                <span className="text-[11px] text-ink-secondary font-mono">Blast Radius: 2 Downstream Handlers</span>
              </div>
              <span className="text-ink-secondary font-mono text-[11px]">{activeDemo.callers}</span>
            </div>

            {/* Interactive Fix Staging Controls */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2">
              <div className="text-xs text-ink-secondary">
                <span className="font-semibold text-ink">Suggested Fix: </span>
                {activeDemo.fixExplanation}
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <Button
                  variant={isFixStaged ? 'subtle' : 'violet'}
                  size="sm"
                  onClick={() => setIsFixStaged(!isFixStaged)}
                  leftIcon={
                    isFixStaged ? (
                      <Check className="w-3.5 h-3.5 text-emerald-600" />
                    ) : (
                      <Sparkles className="w-3.5 h-3.5" />
                    )
                  }
                >
                  {isFixStaged ? 'Patch Verified & Staged' : 'Apply Fix Proposal'}
                </Button>
                <Link to="/pull-requests">
                  <Button variant="secondary" size="sm" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                    Open in Workspace
                  </Button>
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── Feature Cards: Three Refined Capabilities ─────────────────────── */}
      <section id="features" className="px-4 sm:px-6 py-20 max-w-7xl mx-auto w-full">
        <div className="text-center max-w-3xl mx-auto mb-16">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-violet-soft border border-violet/30 text-violet-deep dark:text-violet text-xs font-semibold uppercase tracking-wider mb-3">
            <Sparkles className="w-3 h-3 text-violet-deep dark:text-violet" />
            <span>Platform Capabilities</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink mb-4">
            Engineered for uncompromising code review standards.
          </h2>
          <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
            Three foundational architectural capabilities that separate REVORA from surface-level linters and generic
            prompt wrappers.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Card 1: Security Intelligence */}
          <motion.div
            whileHover={{ y: -4 }}
            transition={{ duration: 0.2 }}
            className="p-6 sm:p-8 rounded-2xl border border-border bg-surface shadow-card hover:border-violet/40 hover:shadow-lg transition-all flex flex-col justify-between"
          >
            <div>
              <div className="w-12 h-12 rounded-xl bg-violet-soft border border-violet/25 flex items-center justify-center text-violet-deep dark:text-violet mb-6 shadow-xs">
                <ShieldAlert className="w-6 h-6" />
              </div>
              <div className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold font-mono bg-rose-50 text-rose-800 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800/60 mb-3">
                CWE & OWASP Taxonomy
              </div>
              <h3 className="text-xl font-bold text-ink mb-2 tracking-tight">Security Intelligence</h3>
              <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed mb-6">
                Detects OWASP Top 10 vulnerabilities, insecure cryptographic signatures, injection flaws, and
                hardcoded credentials directly on pull request diffs with CVSS-calibrated severity.
              </p>
            </div>

            <ul className="space-y-2 border-t border-border pt-4 text-xs text-ink-secondary">
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Line-level coordinate pinpointing</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Official CWE taxonomy classification</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Simulated exploit failure scenario modeling</span>
              </li>
            </ul>
          </motion.div>

          {/* Card 2: Deep Code Understanding */}
          <motion.div
            whileHover={{ y: -4 }}
            transition={{ duration: 0.2 }}
            className="p-6 sm:p-8 rounded-2xl border border-border bg-surface shadow-card hover:border-violet/40 hover:shadow-lg transition-all flex flex-col justify-between"
          >
            <div>
              <div className="w-12 h-12 rounded-xl bg-violet-soft border border-violet/25 flex items-center justify-center text-violet-deep dark:text-violet mb-6 shadow-xs">
                <GitBranch className="w-6 h-6" />
              </div>
              <div className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold font-mono bg-violet-soft text-violet-deep dark:text-violet border border-violet/30 mb-3">
                Whole-Repo AST Context
              </div>
              <h3 className="text-xl font-bold text-ink mb-2 tracking-tight">Deep Code Understanding</h3>
              <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed mb-6">
                Builds an in-memory syntax tree and cross-file caller hierarchy of your codebase. Evaluates how modified
                functions impact downstream services without noisy hallucinations.
              </p>
            </div>

            <ul className="space-y-2 border-t border-border pt-4 text-xs text-ink-secondary">
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Differential AST analysis on changed hunks</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Cross-file caller and dependency resolution</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Repository structure semantic caching</span>
              </li>
            </ul>
          </motion.div>

          {/* Card 3: Multi-Model Intelligence */}
          <motion.div
            whileHover={{ y: -4 }}
            transition={{ duration: 0.2 }}
            className="p-6 sm:p-8 rounded-2xl border border-border bg-surface shadow-card hover:border-violet/40 hover:shadow-lg transition-all flex flex-col justify-between"
          >
            <div>
              <div className="w-12 h-12 rounded-xl bg-violet-soft border border-violet/25 flex items-center justify-center text-violet-deep dark:text-violet mb-6 shadow-xs">
                <Cpu className="w-6 h-6" />
              </div>
              <div className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold font-mono bg-teal-50 text-teal-800 border border-teal-200 dark:bg-teal-950/40 dark:text-teal-300 dark:border-teal-800/60 mb-3">
                Dynamic Orchestration
              </div>
              <h3 className="text-xl font-bold text-ink mb-2 tracking-tight">Multi-Model Intelligence</h3>
              <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed mb-6">
                Dynamically routes pull request diffs across Google Gemini, Anthropic Claude, and OpenAI with automated
                circuit-breaker failover and granular per-review latency metrics.
              </p>
            </div>

            <ul className="space-y-2 border-t border-border pt-4 text-xs text-ink-secondary">
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Automatic failover during provider downtime</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Diff complexity routing for throughput & cost</span>
              </li>
              <li className="flex items-center gap-2">
                <Check className="w-3.5 h-3.5 text-violet-deep dark:text-violet shrink-0" />
                <span>Developer-configured custom provider keys</span>
              </li>
            </ul>
          </motion.div>
        </div>
      </section>

      {/* ─── Workflow Section (4 Stages) ───────────────────────────────────── */}
      <section id="workflow" className="px-4 sm:px-6 py-20 max-w-7xl mx-auto w-full border-t border-border/80">
        <div className="text-center max-w-3xl mx-auto mb-16">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-violet-soft border border-violet/30 text-violet-deep dark:text-violet text-xs font-semibold uppercase tracking-wider mb-3">
            <RefreshCw className="w-3 h-3 text-violet-deep dark:text-violet" />
            <span>Automated Review Lifecycle</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink mb-4">
            From pull request to verified fix in seconds.
          </h2>
          <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
            How REVORA seamlessly inspects code changes without interrupting engineering velocity or blocking CI runners.
          </p>
        </div>

        {/* 4-Stage Horizontal Grid */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 relative">
          {/* Stage 1 */}
          <div className="p-6 rounded-2xl border border-border bg-surface relative flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <span className="font-mono text-xs font-bold text-violet-deep dark:text-violet bg-violet-soft px-2 py-0.5 rounded border border-violet/20">
                  01
                </span>
                <GitPullRequest className="w-5 h-5 text-ink-secondary" />
              </div>
              <h4 className="text-base font-bold text-ink mb-2">GitHub Pull Request</h4>
              <p className="text-xs text-ink-secondary leading-relaxed">
                Developer opens or pushes changes to a PR. GitHub webhooks trigger REVORA asynchronously without
                locking builds.
              </p>
            </div>
            <div className="mt-6 pt-3 border-t border-border text-[11px] font-mono text-ink-secondary">
              Trigger: `pull_request.opened`
            </div>
          </div>

          {/* Stage 2 */}
          <div className="p-6 rounded-2xl border border-border bg-surface relative flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <span className="font-mono text-xs font-bold text-violet-deep dark:text-violet bg-violet-soft px-2 py-0.5 rounded border border-violet/20">
                  02
                </span>
                <FileCode2 className="w-5 h-5 text-ink-secondary" />
              </div>
              <h4 className="text-base font-bold text-ink mb-2">Code Analysis</h4>
              <p className="text-xs text-ink-secondary leading-relaxed">
                REVORA extracts modified hunks, builds the affected AST graph, and resolves surrounding module imports
                and callers.
              </p>
            </div>
            <div className="mt-6 pt-3 border-t border-border text-[11px] font-mono text-ink-secondary">
              Process: `AST Dependency Graph`
            </div>
          </div>

          {/* Stage 3 */}
          <div className="p-6 rounded-2xl border border-border bg-surface relative flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <span className="font-mono text-xs font-bold text-violet-deep dark:text-violet bg-violet-soft px-2 py-0.5 rounded border border-violet/20">
                  03
                </span>
                <Sparkles className="w-5 h-5 text-violet-deep dark:text-violet" />
              </div>
              <h4 className="text-base font-bold text-ink mb-2">REVORA AI</h4>
              <p className="text-xs text-ink-secondary leading-relaxed">
                Specialized security and logic models analyze the contextual diff against CWE patterns, edge cases, and
                architecture rules.
              </p>
            </div>
            <div className="mt-6 pt-3 border-t border-border text-[11px] font-mono text-ink-secondary">
              Engine: `Multi-Model Reasoning`
            </div>
          </div>

          {/* Stage 4 */}
          <div className="p-6 rounded-2xl border border-border bg-surface relative flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <span className="font-mono text-xs font-bold text-violet-deep dark:text-violet bg-violet-soft px-2 py-0.5 rounded border border-violet/20">
                  04
                </span>
                <CheckCircle2 className="w-5 h-5 text-emerald-500" />
              </div>
              <h4 className="text-base font-bold text-ink mb-2">Review Findings</h4>
              <p className="text-xs text-ink-secondary leading-relaxed">
                Posts line-level inline comments, security classifications, and developer-verified fix proposals ready
                for staging.
              </p>
            </div>
            <div className="mt-6 pt-3 border-t border-border text-[11px] font-mono text-ink-secondary">
              Outcome: `Actionable Fix Proposal`
            </div>
          </div>
        </div>
      </section>

      {/* ─── Product Intelligence Section ──────────────────────────────────── */}
      <section id="intelligence" className="px-4 sm:px-6 py-20 max-w-7xl mx-auto w-full border-t border-border/80">
        <div className="text-center max-w-3xl mx-auto mb-16">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-violet-soft border border-violet/30 text-violet-deep dark:text-violet text-xs font-semibold uppercase tracking-wider mb-3">
            <Code2 className="w-3 h-3 text-violet-deep dark:text-violet" />
            <span>Developer Actionability</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink mb-4">
            Turning raw code diffs into actionable intelligence.
          </h2>
          <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
            Never settle for vague generic comments. REVORA delivers root cause evidence, exploit mechanics, and
            syntactically valid code.
          </p>
        </div>

        {/* Interactive Split Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Left Column: 4 Pillar Selectors */}
          <div className="lg:col-span-5 space-y-3">
            {INTELLIGENCE_PILLARS.map((pillar, idx) => {
              const isSelected = activePillarIndex === idx
              return (
                <button
                  key={pillar.title}
                  onClick={() => setActivePillarIndex(idx)}
                  className={`w-full p-4 rounded-xl border text-left transition-all cursor-pointer flex flex-col gap-1.5 ${
                    isSelected
                      ? 'border-violet-deep bg-surface shadow-md ring-1 ring-violet-deep/20'
                      : 'border-border bg-surface/50 hover:bg-surface hover:border-border-hover'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-ink">{pillar.title}</span>
                    <Badge variant={isSelected ? 'violet' : 'secondary'} size="sm">
                      {pillar.badge}
                    </Badge>
                  </div>
                  <span className="text-xs text-ink-secondary">{pillar.subtitle}</span>
                </button>
              )
            })}
          </div>

          {/* Right Column: Live Intelligence Card Preview */}
          <div className="lg:col-span-7 rounded-2xl border border-border bg-surface p-6 shadow-xl relative overflow-hidden flex flex-col gap-4">
            <div className="flex items-center justify-between pb-3 border-b border-border">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-violet-deep animate-pulse" />
                <span className="font-bold text-sm text-ink">{activePillar.title}</span>
              </div>
              <span className="font-mono text-xs text-ink-secondary">{activePillar.fileContext}</span>
            </div>

            <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed">{activePillar.description}</p>

            {/* Code Snippet Box */}
            <div className="p-4 rounded-xl bg-[#0D1117] text-slate-200 font-mono text-xs overflow-x-auto leading-relaxed border border-slate-800">
              <pre>{activePillar.codeSnippet}</pre>
            </div>

            {/* Feature List */}
            <div className="pt-2 border-t border-border">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-ink block mb-2">
                Key Verification Properties:
              </span>
              <ul className="space-y-1.5 text-xs text-ink-secondary">
                {activePillar.details.map((detail) => (
                  <li key={detail} className="flex items-center gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                    <span>{detail}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* ─── Trust Section: Verifiable Capabilities ───────────────────────── */}
      <section id="trust" className="px-4 sm:px-6 py-20 max-w-7xl mx-auto w-full border-t border-border/80">
        <div className="text-center max-w-3xl mx-auto mb-16">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-violet-soft border border-violet/30 text-violet-deep dark:text-violet text-xs font-semibold uppercase tracking-wider mb-3">
            <ShieldCheck className="w-3 h-3 text-violet-deep dark:text-violet" />
            <span>Built on Grounded Reality</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink mb-4">
            Built on verifiable capabilities, not marketing claims.
          </h2>
          <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
            Every feature in REVORA is backed by implemented static analysis, AST comprehension, and human developer control.
          </p>
        </div>

        {/* 6 Verifiable Pillars Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs">
            <div className="w-9 h-9 rounded-lg bg-violet-soft border border-violet/20 flex items-center justify-center text-violet-deep dark:text-violet mb-3">
              <ShieldAlert className="w-4 h-4" />
            </div>
            <h4 className="font-bold text-sm text-ink mb-1">Security Analysis</h4>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Real-time vulnerability pattern detection on diffs, targeting injection vectors, cryptography flaws, and secret leaks.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs">
            <div className="w-9 h-9 rounded-lg bg-violet-soft border border-violet/20 flex items-center justify-center text-violet-deep dark:text-violet mb-3">
              <FileCode2 className="w-4 h-4" />
            </div>
            <h4 className="font-bold text-sm text-ink mb-1">CWE-Based Taxonomy</h4>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Standardized security classification citing official Common Weakness Enumeration catalog numbers and CVSS scores.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs">
            <div className="w-9 h-9 rounded-lg bg-violet-soft border border-violet/20 flex items-center justify-center text-violet-deep dark:text-violet mb-3">
              <GitBranch className="w-4 h-4" />
            </div>
            <h4 className="font-bold text-sm text-ink mb-1">Repository Context</h4>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Multi-file dependency graph analysis across imported modules and caller hierarchies rather than isolated snippets.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs">
            <div className="w-9 h-9 rounded-lg bg-violet-soft border border-violet/20 flex items-center justify-center text-violet-deep dark:text-violet mb-3">
              <CheckCircle2 className="w-4 h-4" />
            </div>
            <h4 className="font-bold text-sm text-ink mb-1">Evidence-Backed Recommendations</h4>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Every finding cites concrete code references, caller paths, and reason chains before suggesting modifications.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs">
            <div className="w-9 h-9 rounded-lg bg-violet-soft border border-violet/20 flex items-center justify-center text-violet-deep dark:text-violet mb-3">
              <Lock className="w-4 h-4" />
            </div>
            <h4 className="font-bold text-sm text-ink mb-1">Developer-Controlled Fixes</h4>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Strict human-in-the-loop control: developers inspect, verify, and approve every patch before commit.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-border bg-surface shadow-xs">
            <div className="w-9 h-9 rounded-lg bg-violet-soft border border-violet/20 flex items-center justify-center text-violet-deep dark:text-violet mb-3">
              <Layers className="w-4 h-4" />
            </div>
            <h4 className="font-bold text-sm text-ink mb-1">Supported AI Provider Orchestration</h4>
            <p className="text-xs text-ink-secondary leading-relaxed">
              Resilient multi-provider routing supporting Google Gemini, Anthropic Claude, and OpenAI with automatic failover.
            </p>
          </div>
        </div>
      </section>

      {/* ─── Final CTA Section ─────────────────────────────────────────────── */}
      <section className="px-4 sm:px-6 py-20 max-w-5xl mx-auto w-full">
        <div className="rounded-3xl border border-violet/30 bg-gradient-to-b from-surface via-surface to-violet-soft/30 p-8 sm:p-14 text-center relative overflow-hidden shadow-2xl">
          {/* Subtle Ambient Glow inside banner */}
          <div
            className="absolute -top-24 left-1/2 -translate-x-1/2 w-[500px] h-[300px] bg-gradient-to-b from-violet/20 to-transparent rounded-full blur-3xl pointer-events-none -z-10"
            aria-hidden="true"
          />

          <h2 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-ink mb-4 max-w-2xl mx-auto">
            Elevate your engineering team's code review standard.
          </h2>
          <p className="text-sm sm:text-base text-ink-secondary max-w-xl mx-auto mb-8 leading-relaxed">
            Connect your GitHub repositories in under two minutes. Experience intelligent, context-aware pull request
            reviews that safeguard every release.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-3.5 max-w-md mx-auto">
            <Link to="/auth" className="w-full sm:w-auto">
              <Button
                variant="primary"
                size="lg"
                className="w-full sm:w-auto shadow-md"
                leftIcon={<GithubIcon className="w-4 h-4 fill-current" />}
              >
                Connect with GitHub
              </Button>
            </Link>
            <Link to="/dashboard" className="w-full sm:w-auto">
              <Button
                variant="secondary"
                size="lg"
                className="w-full sm:w-auto"
                leftIcon={<Terminal className="w-4 h-4 text-violet-deep dark:text-violet" />}
              >
                Explore Demo Workspace
              </Button>
            </Link>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-4 mt-8 text-xs text-ink-secondary">
            <span>No credit card required</span>
            <span className="text-border">·</span>
            <span>Zero private code training</span>
            <span className="text-border">·</span>
            <span>Non-blocking GitHub webhooks</span>
          </div>
        </div>
      </section>

      {/* ─── Clean Structured Footer ───────────────────────────────────────── */}
      <footer className="border-t border-border bg-surface/60 pt-16 pb-12 px-4 sm:px-8 md:px-12 transition-colors">
        <div className="max-w-7xl mx-auto grid grid-cols-1 md:grid-cols-12 gap-10 pb-12 border-b border-border">
          {/* Column 1: Brand & Tagline */}
          <div className="md:col-span-5 space-y-4">
            <Link to="/" className="flex items-center gap-3 group" title="REVORA">
              <div className="w-8 h-8 rounded-xl bg-violet-deep flex items-center justify-center shadow-xs">
                <Sparkles className="w-4 h-4 text-white" />
              </div>
              <span className="font-bold text-lg tracking-tight text-ink">REVORA</span>
            </Link>
            <p className="text-xs sm:text-sm text-ink-secondary max-w-sm leading-relaxed">
              AI that reviews. Intelligence that protects. Context-aware code reviews that catch security flaws, logic
              bugs, and architecture regressions before merging.
            </p>
            <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              <span>All Review Systems Operational</span>
            </div>
          </div>

          {/* Column 2: Product */}
          <div className="md:col-span-2 space-y-3">
            <span className="text-xs font-bold uppercase tracking-wider text-ink block">Product</span>
            <ul className="space-y-2 text-xs text-ink-secondary">
              <li>
                <Link to="/dashboard" className="hover:text-ink transition-colors">
                  Dashboard
                </Link>
              </li>
              <li>
                <Link to="/pull-requests" className="hover:text-ink transition-colors">
                  Pull Requests
                </Link>
              </li>
              <li>
                <Link to="/security" className="hover:text-ink transition-colors">
                  Security Center
                </Link>
              </li>
              <li>
                <Link to="/repositories" className="hover:text-ink transition-colors">
                  Repositories
                </Link>
              </li>
              <li>
                <Link to="/reviews" className="hover:text-ink transition-colors">
                  Review History
                </Link>
              </li>
            </ul>
          </div>

          {/* Column 3: Platform & Settings */}
          <div className="md:col-span-2 space-y-3">
            <span className="text-xs font-bold uppercase tracking-wider text-ink block">Platform</span>
            <ul className="space-y-2 text-xs text-ink-secondary">
              <li>
                <Link to="/settings/ai" className="hover:text-ink transition-colors">
                  AI Provider Settings
                </Link>
              </li>
              <li>
                <Link to="/analytics" className="hover:text-ink transition-colors">
                  Quality Analytics
                </Link>
              </li>
              <li>
                <Link to="/settings" className="hover:text-ink transition-colors">
                  Workspace Settings
                </Link>
              </li>
              <li>
                <a href="#trust" className="hover:text-ink transition-colors">
                  Architecture & Trust
                </a>
              </li>
            </ul>
          </div>

          {/* Column 4: Project & Community */}
          <div className="md:col-span-3 space-y-3">
            <span className="text-xs font-bold uppercase tracking-wider text-ink block">Community & Open Source</span>
            <ul className="space-y-2 text-xs text-ink-secondary">
              <li>
                <a
                  href="https://github.com/vachan18/revora"
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-ink transition-colors inline-flex items-center gap-1.5"
                >
                  <GithubIcon className="w-3.5 h-3.5 fill-current" />
                  <span>GitHub Repository</span>
                  <ExternalLink className="w-3 h-3 text-ink-secondary" />
                </a>
              </li>
              <li>
                <a
                  href="https://github.com/vachan18/revora/pulls"
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-ink transition-colors"
                >
                  Pull Requests & Releases
                </a>
              </li>
              <li>
                <a
                  href="https://github.com/vachan18/revora/issues"
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-ink transition-colors"
                >
                  Issue Tracker
                </a>
              </li>
              <li>
                <span className="text-ink-secondary font-mono text-[11px]">MIT / Apache 2.0 Open Architecture</span>
              </li>
            </ul>
          </div>
        </div>

        {/* Bottom Bar: Copyright & Theme Toggle */}
        <div className="max-w-7xl mx-auto pt-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-ink-secondary">
          <p>© 2026 REVORA. Built for high-velocity software engineering teams.</p>
          <div className="flex items-center gap-4">
            <a href="#preview" className="hover:text-ink transition-colors">
              Back to Top ↑
            </a>
            <span className="text-border">·</span>
            <ThemeToggle />
          </div>
        </div>
      </footer>
    </div>
  )
}
