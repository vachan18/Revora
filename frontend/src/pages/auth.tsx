import React, { useState, useEffect } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { motion, useReducedMotion } from 'motion/react'
import {
  ExternalLink,
  ShieldCheck,
  ShieldAlert,
  Lock,
  Mail,
  Eye,
  EyeOff,
  GitBranch,
  Sparkles,
  Zap,
  CheckCircle2,
  Wand2,
} from 'lucide-react'
import { GithubFilledIcon, RevoraLogoMark } from '@/components/ui/icons'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/dialog'
import { apiClient, ApiClientError, authApi } from '@/services/api'
import { useUser } from '@/hooks/useUser'
import { MARKETING_URL } from '@/lib/utils'
import { getPostAuthDestination } from '@/lib/onboarding'
import {
  PR_CARDS,
  SECURITY_FINDING,
  FEATURE_PILLARS,
} from './auth-data'

function getSafeDestination(stateFrom?: string | null, queryFrom?: string | null): string {
  const candidate = stateFrom || queryFrom
  if (candidate && candidate.startsWith('/') && !candidate.startsWith('//')) {
    return candidate
  }
  return '/dashboard'
}

export const AuthPage: React.FC = () => {
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const prefersReducedMotion = useReducedMotion()
  const { refreshUser } = useUser()

  const [loading, setLoading] = useState(false)
  const [authSuccess, setAuthSuccess] = useState(false)
  const [isConfigModalOpen, setIsConfigModalOpen] = useState(false)
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false)
  const [authMode, setAuthMode] = useState<'signin' | 'signup'>('signin')

  // Form states
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [organizationName, setOrganizationName] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  // Interactive Fix State for the Universe preview card
  const [fixApplied, setFixApplied] = useState(false)

  // Handle OAuth callback: exchange secure handoff code for tokens (Issue #101)
  useEffect(() => {
    const oauthCode = searchParams.get('code') || searchParams.get('oauth_code')

    if (oauthCode) {
      setLoading(true)
      setFormError(null)
      apiClient
        .post<{ access_token: string; refresh_token?: string }>('/auth/github/exchange', {
          code: oauthCode,
        })
        .then(async (res) => {
          if (res?.access_token) {
            apiClient.setToken(res.access_token)
            // Load the real profile before the app shell renders (Issue #228).
            const profile = await refreshUser()
            setAuthSuccess(true)
            if (window.history.replaceState) {
              window.history.replaceState({}, document.title, window.location.pathname)
            }
            setTimeout(() => {
              const destination = getPostAuthDestination(
                profile,
                getSafeDestination((location.state as { from?: string } | null)?.from, searchParams.get('from')),
              )
              navigate(destination, { replace: true })
            }, 500)
          }
        })
        .catch((err) => {
          setFormError(
            err instanceof Error
              ? err.message
              : 'Failed to complete GitHub authentication.',
          )
        })
        .finally(() => {
          setLoading(false)
        })
    } else if (searchParams.has('token') && window.history.replaceState) {
      // Tokens in URLs leak via history, logs and Referer, so a `?token=` is never accepted
      // (Issue #218); just scrub it from the address bar.
      window.history.replaceState({}, document.title, window.location.pathname)
    }
  }, [searchParams, navigate, location.state, refreshUser])

  const handleGitHubLogin = async () => {
    setLoading(true)
    setFormError(null)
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

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setFormError(null)

    if (!email || !password) {
      setFormError('Please enter both email and password.')
      return
    }

    setLoading(true)
    try {
      const result =
        authMode === 'signin'
          ? await authApi.login(email, password)
          : await authApi.register(email, password, fullName, organizationName)

      apiClient.setToken(result.access_token)
      // Load the real profile before the app shell renders (Issue #228).
      const profile = await refreshUser()
      setAuthSuccess(true)
      // Unfinished onboarding takes precedence over the requested page (Issue #145).
      const destination = getPostAuthDestination(
        profile,
        getSafeDestination((location.state as { from?: string } | null)?.from, searchParams.get('from')),
      )
      setTimeout(() => {
        navigate(destination, { replace: true })
      }, 400)
    } catch (error) {
      setFormError(
        error instanceof ApiClientError
          ? error.message
          : 'Unable to sign in. Please try again.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen w-full bg-[#08070F] text-slate-100 flex flex-col lg:grid lg:grid-cols-2 overflow-x-hidden selection:bg-violet-600/30 selection:text-white">
      {/* ─── LEFT PANEL: THE INTELLIGENT CODE UNIVERSE ──────────────────────────────── */}
      <div className="relative hidden lg:flex flex-col justify-between p-8 xl:p-12 overflow-hidden bg-gradient-to-br from-[#0B0626] via-[#140A3C] to-[#270E68] border-r border-[#1F1742]">
        {/* Layered Cosmic Nebula Glows & Silk Ribbon Auras */}
        <div
          className="absolute -top-24 -left-24 w-[540px] h-[540px] bg-violet-600/30 rounded-full blur-[130px] pointer-events-none"
          aria-hidden="true"
        />
        <div
          className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] bg-purple-600/25 rounded-full blur-[140px] pointer-events-none"
          aria-hidden="true"
        />
        <div
          className="absolute -bottom-24 right-0 w-[500px] h-[500px] bg-indigo-600/35 rounded-full blur-[130px] pointer-events-none"
          aria-hidden="true"
        />

        {/* Ambient Silk Ribbons in Background */}
        <svg
          className="absolute inset-0 w-full h-full pointer-events-none opacity-50"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="silk-ribbon-1" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#8B5CF6" stopOpacity="0.05" />
              <stop offset="40%" stopColor="#A78BFA" stopOpacity="0.4" />
              <stop offset="70%" stopColor="#C084FC" stopOpacity="0.25" />
              <stop offset="100%" stopColor="#38BDF8" stopOpacity="0" />
            </linearGradient>
            <linearGradient id="silk-ribbon-2" x1="100%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="#C084FC" stopOpacity="0.3" />
              <stop offset="60%" stopColor="#7C3AED" stopOpacity="0.15" />
              <stop offset="100%" stopColor="#6366F1" stopOpacity="0" />
            </linearGradient>
          </defs>
          <path
            d="M -100 240 C 150 160, 240 400, 480 320 S 720 460, 950 360"
            fill="none"
            stroke="url(#silk-ribbon-1)"
            strokeWidth="3.5"
            className="blur-[2px]"
          />
          <path
            d="M -60 120 C 180 200, 200 520, 460 520 S 700 480, 920 620"
            fill="none"
            stroke="url(#silk-ribbon-2)"
            strokeWidth="2"
            className="blur-xs"
          />
        </svg>

        {/* Top Header: Brand Wordmark (Clean, without Back to site pill) */}
        <div className="relative z-10 flex items-center justify-between max-w-[580px] w-full mx-auto">
          <a
            href={MARKETING_URL}
            className="group inline-flex items-center gap-3.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-violet-400 rounded-xl"
            aria-label="REVORA Home"
          >
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-violet-600 via-violet-500 to-indigo-500 flex items-center justify-center text-white shadow-[0_0_24px_rgba(139,92,246,0.65)] group-hover:scale-105 transition-transform duration-200">
              <RevoraLogoMark className="w-6 h-6" />
            </div>
            <span className="font-extrabold tracking-wider text-xl text-white">
              REVORA
            </span>
          </a>
        </div>

        {/* Center: Cohesive Hero Universe Graphic Cluster */}
        <div className="relative z-10 my-auto py-4 max-w-[580px] w-full mx-auto">
          <div className="relative w-full">
            {/* ── Illuminated Energy Circuit Pipeline with Glowing Nodes ── */}
            <svg
              className="absolute inset-0 w-full h-full pointer-events-none overflow-visible z-10"
              viewBox="0 0 580 480"
              fill="none"
            >
              <defs>
                <filter id="circuit-neon" x="-50%" y="-50%" width="200%" height="200%">
                  <feGaussianBlur stdDeviation="3" result="glow1" />
                  <feGaussianBlur stdDeviation="6" result="glow2" />
                  <feMerge>
                    <feMergeNode in="glow2" />
                    <feMergeNode in="glow1" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
                <linearGradient id="circuit-core" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#C4B5FD" />
                  <stop offset="50%" stopColor="#FFFFFF" />
                  <stop offset="100%" stopColor="#A78BFA" />
                </linearGradient>
              </defs>

              {/* Main Glowing Circuit Path: Left to Security Card */}
              <path
                d="M -30 110 C 20 110, 40 140, 80 140 S 140 180, 180 200"
                stroke="#A78BFA"
                strokeWidth="4"
                strokeOpacity="0.45"
                strokeLinecap="round"
                className="blur-[2px]"
              />
              <path
                d="M -30 110 C 20 110, 40 140, 80 140 S 140 180, 180 200"
                stroke="url(#circuit-core)"
                strokeWidth="2"
                strokeLinecap="round"
              />

              {/* Branch to Resolved Card */}
              <path
                d="M 460 210 C 480 200, 500 200, 520 210"
                stroke="#34D399"
                strokeWidth="3.5"
                strokeOpacity="0.5"
                strokeLinecap="round"
                className="blur-[2px]"
              />
              <path
                d="M 460 210 C 480 200, 500 200, 520 210"
                stroke="#A7F3D0"
                strokeWidth="1.8"
                strokeLinecap="round"
              />

              {/* Flow Path: Security Card to Central REVORA Node to PR #135 */}
              <path
                d="M 290 330 C 290 370, 240 400, 200 410 S 150 415, 170 415"
                stroke="#A78BFA"
                strokeWidth="3.5"
                strokeOpacity="0.4"
                strokeLinecap="round"
                className="blur-[2px]"
              />
              <path
                d="M 230 415 C 290 415, 330 415, 370 415"
                stroke="#A78BFA"
                strokeWidth="3.5"
                strokeOpacity="0.4"
                strokeLinecap="round"
                className="blur-[2px]"
              />
              <path
                d="M 230 415 C 290 415, 330 415, 370 415"
                stroke="url(#circuit-core)"
                strokeWidth="2"
                strokeLinecap="round"
              />

              {/* Glowing Energy Node Dots along the pipeline */}
              <circle cx="10" cy="115" r="5" fill="#FFFFFF" filter="url(#circuit-neon)" />
              <circle cx="10" cy="115" r="8" fill="#A78BFA" fillOpacity="0.3" />
              <circle cx="50" cy="135" r="4.5" fill="#FFFFFF" filter="url(#circuit-neon)" />
              <circle cx="80" cy="140" r="4.5" fill="#FFFFFF" filter="url(#circuit-neon)" />
              <circle cx="180" cy="200" r="4" fill="#FFFFFF" filter="url(#circuit-neon)" />
              <circle cx="460" cy="210" r="4.5" fill="#FFFFFF" filter="url(#circuit-neon)" />
              <circle cx="520" cy="210" r="5" fill="#34D399" filter="url(#circuit-neon)" />
              <circle cx="160" cy="415" r="4" fill="#A78BFA" filter="url(#circuit-neon)" />
              <circle cx="240" cy="415" r="4" fill="#A78BFA" filter="url(#circuit-neon)" />
              <circle cx="370" cy="415" r="4.5" fill="#FFFFFF" filter="url(#circuit-neon)" />
            </svg>

            {/* Row 1: Top Floating PR Cards */}
            <div className="flex items-start justify-between gap-4 mb-3 relative z-20">
              {/* Card 1: PR #128 Reviewing Card */}
              <motion.div
                animate={prefersReducedMotion ? {} : { y: [-4, 4, -4] }}
                transition={{ duration: 5, repeat: Infinity, ease: 'easeInOut' }}
                className="bg-white/[0.08] backdrop-blur-2xl border border-white/20 rounded-2xl p-3.5 shadow-[0_16px_36px_rgba(0,0,0,0.45)] w-56"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-violet-500/25 border border-violet-400/35 flex items-center justify-center text-violet-300">
                    <GitBranch className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-white tracking-wide">
                      PR #{PR_CARDS[0].prNumber}
                    </div>
                    <div className="text-[11px] font-mono text-violet-200/80 truncate max-w-[130px]">
                      {PR_CARDS[0].branch}
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex items-center gap-2 bg-violet-950/70 border border-violet-500/40 px-2.5 py-1 rounded-full w-fit">
                  <span className="w-2 h-2 rounded-full bg-violet-400 animate-pulse" />
                  <span className="text-[11px] font-semibold text-violet-200">
                    {PR_CARDS[0].label}
                  </span>
                </div>
              </motion.div>

              {/* Card 2: PR #132 Approved Card */}
              <motion.div
                animate={prefersReducedMotion ? {} : { y: [4, -4, 4] }}
                transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
                className="bg-white/[0.08] backdrop-blur-2xl border border-white/20 rounded-2xl p-3.5 shadow-[0_16px_36px_rgba(0,0,0,0.45)] w-52"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-emerald-500/20 border border-emerald-400/35 flex items-center justify-center text-emerald-300">
                    <GitBranch className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-white tracking-wide">
                      PR #{PR_CARDS[1].prNumber}
                    </div>
                    <div className="text-[11px] font-mono text-violet-200/80 truncate max-w-[115px]">
                      {PR_CARDS[1].branch}
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex items-center gap-1.5 bg-emerald-950/70 border border-emerald-500/40 px-2.5 py-1 rounded-full w-fit">
                  <span className="text-[11px] font-bold text-emerald-300">
                    {PR_CARDS[1].label}
                  </span>
                </div>
              </motion.div>
            </div>

            {/* Row 2: Centerpiece - Interactive Security Finding Card */}
            <div className="relative z-20 my-2 max-w-[480px] mx-auto">
              <motion.div
                whileHover={{ scale: 1.01 }}
                transition={{ duration: 0.2 }}
                className="bg-[#120B2F]/95 backdrop-blur-3xl border border-violet-500/40 rounded-2xl p-5 shadow-[0_24px_60px_rgba(6,3,20,0.85),0_0_40px_rgba(139,92,246,0.3)] w-full"
              >
                {/* Finding Header */}
                <div className="flex items-center justify-between gap-3 mb-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-7 h-7 rounded-lg bg-red-500/20 border border-red-500/35 flex items-center justify-center text-red-400">
                      <ShieldAlert className="w-4 h-4" />
                    </div>
                    <span className="text-sm font-bold text-white">
                      {SECURITY_FINDING.title}
                    </span>
                  </div>
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider bg-red-500/25 text-red-300 border border-red-500/35">
                    {SECURITY_FINDING.severity}
                  </span>
                </div>

                <p className="text-xs text-violet-200/80 mb-3 pl-1">
                  {SECURITY_FINDING.subtitle}
                </p>

                {/* Code Snippet */}
                <div className="rounded-xl overflow-x-auto bg-[#090618] border border-white/10 font-mono text-[11px]">
                  {!fixApplied ? (
                    <div className="py-2">
                      {SECURITY_FINDING.diffLines.map((line, idx) => (
                        <div
                          key={idx}
                          className={`px-3 py-1 flex items-start gap-2 ${
                            line.type === 'removed'
                              ? 'bg-red-950/45 text-red-200 border-l-2 border-red-500'
                              : 'bg-emerald-950/45 text-emerald-200 border-l-2 border-emerald-500'
                          }`}
                        >
                          <span className="select-none font-bold opacity-70 shrink-0">
                            {line.type === 'removed' ? '-' : '+'}
                          </span>
                          <code className="whitespace-pre">
                            {line.code.replace(/^[+-]\s*/, '')}
                          </code>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="py-2.5 bg-emerald-950/20">
                      {SECURITY_FINDING.resolvedCode.map((line, idx) => (
                        <div
                          key={idx}
                          className="px-3 py-0.5 text-emerald-200 border-l-2 border-emerald-400 font-mono flex items-start gap-2"
                        >
                          <span className="text-emerald-400 select-none shrink-0">✓</span>
                          <code className="whitespace-pre">{line}</code>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Finding Footer */}
                <div className="mt-3.5 flex items-center justify-between gap-3 pt-1">
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-violet-500/20 border border-violet-400/30 text-violet-200 text-xs font-medium">
                    <Sparkles className="w-3.5 h-3.5 text-violet-300" />
                    <span>{SECURITY_FINDING.suggestionLabel}</span>
                  </div>

                  <button
                    type="button"
                    onClick={() => setFixApplied(!fixApplied)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-semibold shadow-[0_2px_12px_rgba(124,58,237,0.45)] transition-all cursor-pointer active:scale-95"
                  >
                    <Wand2 className="w-3.5 h-3.5" />
                    <span>{fixApplied ? 'Revert Diff' : 'Apply Fix'}</span>
                  </button>
                </div>
              </motion.div>

              {/* Card 4: Resolved Status Badge (Pinned to the right edge) */}
              <motion.div
                animate={prefersReducedMotion ? {} : { scale: fixApplied ? [1, 1.05, 1] : 1 }}
                transition={{ duration: 0.4 }}
                className={`absolute -right-6 top-20 xl:-right-10 z-30 bg-[#072418]/95 backdrop-blur-xl border border-emerald-500/40 rounded-2xl p-3 shadow-[0_12px_32px_rgba(6,78,59,0.45)] flex items-center gap-2.5 transition-all ${
                  fixApplied ? 'ring-2 ring-emerald-400' : ''
                }`}
              >
                <div className="w-7 h-7 rounded-lg bg-emerald-500/20 border border-emerald-400/40 flex items-center justify-center text-emerald-300">
                  <CheckCircle2 className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-emerald-300">
                    {SECURITY_FINDING.resolvedTitle}
                  </div>
                  <div className="text-[10px] text-slate-300">
                    {SECURITY_FINDING.resolvedSubtitle}
                  </div>
                </div>
              </motion.div>
            </div>

            {/* Row 3: Central Node & PR #135 Card */}
            <div className="flex items-center justify-between pt-2 px-2 relative z-20">
              {/* Central Glowing Circuit Branch Node Indicator */}
              <div className="w-11 h-11 rounded-2xl bg-gradient-to-tr from-violet-600 to-indigo-600 border border-violet-300/60 shadow-[0_0_28px_rgba(139,92,246,0.8)] flex items-center justify-center text-white ml-24">
                <RevoraLogoMark className="w-6 h-6" />
              </div>

              {/* Card 5: Bottom Floating PR #135 Card */}
              <motion.div
                animate={prefersReducedMotion ? {} : { y: [-3, 3, -3] }}
                transition={{ duration: 5.5, repeat: Infinity, ease: 'easeInOut' }}
                className="bg-white/[0.08] backdrop-blur-2xl border border-white/20 rounded-2xl p-3.5 shadow-[0_16px_36px_rgba(0,0,0,0.45)] w-54"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-violet-500/20 border border-violet-400/35 flex items-center justify-center text-violet-300">
                    <GitBranch className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-white tracking-wide">
                      PR #{PR_CARDS[2].prNumber}
                    </div>
                    <div className="text-[11px] font-mono text-violet-200/80 truncate max-w-[125px]">
                      {PR_CARDS[2].branch}
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex items-center gap-2 bg-violet-950/70 border border-violet-500/40 px-2.5 py-1 rounded-full w-fit">
                  <span className="w-2 h-2 rounded-full bg-violet-400 animate-pulse" />
                  <span className="text-[11px] font-semibold text-violet-200">
                    {PR_CARDS[2].label}
                  </span>
                </div>
              </motion.div>
            </div>
          </div>
        </div>

        {/* Bottom Left Copy: Brand Value Proposition & Pillars */}
        <div className="relative z-10 pt-4 max-w-[580px] w-full mx-auto">
          <h2 className="text-3xl xl:text-4xl font-extrabold tracking-tight text-white leading-tight">
            Ship better code.
            <span className="block text-[#C4B5FD] mt-0.5">
              Build with confidence.
            </span>
          </h2>
          <p className="text-sm text-slate-300 leading-relaxed mt-2.5">
            Intelligent pull request reviews that help engineering teams detect vulnerabilities, catch bugs and ship safer software.
          </p>

          {/* 3 Value Pillars */}
          <div className="grid grid-cols-3 gap-3 mt-6 pt-4 border-t border-white/10">
            {FEATURE_PILLARS.map((pillar) => (
              <div key={pillar.id} className="flex items-start gap-2">
                <div className="w-5 h-5 rounded-md bg-violet-500/20 text-violet-300 flex items-center justify-center shrink-0 mt-0.5">
                  {pillar.icon === 'shield' && <ShieldCheck className="w-3.5 h-3.5" />}
                  {pillar.icon === 'zap' && <Zap className="w-3.5 h-3.5" />}
                  {pillar.icon === 'branch' && <GitBranch className="w-3.5 h-3.5" />}
                </div>
                <span className="text-[11px] font-medium text-slate-200 leading-tight">
                  {pillar.title}
                </span>
              </div>
            ))}
          </div>

          <div className="mt-6 pt-3 border-t border-white/10 flex items-center gap-3">
            <span className="w-6 h-[2px] bg-violet-400 rounded-full" />
            <p className="text-[11px] tracking-wide text-violet-200/80 uppercase font-semibold">
              AI that reviews. Intelligence that protects.
            </p>
          </div>
        </div>
      </div>

      {/* ─── RIGHT PANEL: CLEAN, PRODUCTION AUTHENTICATION ──────────────────────── */}
      <div className="relative flex flex-col justify-center items-center p-6 sm:p-10 xl:p-14 bg-gradient-to-b from-[#0C0A17] via-[#090812] to-[#07060E] text-slate-100 min-h-screen">
        {/* Soft Radial Violet Aura behind form */}
        <div
          className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,_rgba(139,92,246,0.12)_0%,_transparent_70%)] pointer-events-none"
          aria-hidden="true"
        />

        {/* Center: Auth Form Card */}
        <div className="w-full max-w-[420px] mx-auto z-10">
          {/* Logo & Heading */}
          <div className="text-center mb-8">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-violet-600 to-indigo-600 flex items-center justify-center mx-auto mb-3 shadow-[0_0_24px_rgba(139,92,246,0.5)] text-white">
              <RevoraLogoMark className="w-7 h-7" />
            </div>
            <div className="text-xs font-extrabold uppercase tracking-widest text-violet-400 mb-1">
              REVORA
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              {authMode === 'signin' ? 'Welcome back' : 'Create an account'}
            </h1>
            <p className="text-xs sm:text-sm text-slate-400 mt-1.5">
              {authMode === 'signin'
                ? 'Sign in to continue to your developer workspace.'
                : 'Get started with intelligent AI code reviews.'}
            </p>
          </div>

          {authSuccess ? (
            <div className="p-6 rounded-2xl bg-emerald-950/40 border border-emerald-500/40 text-center space-y-3">
              <CheckCircle2 className="w-10 h-10 text-emerald-400 mx-auto animate-bounce" />
              <h2 className="text-base font-bold text-white">Authentication Successful!</h2>
              <p className="text-xs text-emerald-300">
                Redirecting to your developer review workspace...
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Primary GitHub CTA */}
              <button
                type="button"
                onClick={handleGitHubLogin}
                disabled={loading}
                className="w-full h-12 rounded-xl bg-white hover:bg-slate-100 text-slate-950 font-semibold text-sm flex items-center justify-center gap-3 transition-all shadow-[0_4px_16px_rgba(255,255,255,0.1)] active:scale-[0.99] cursor-pointer disabled:opacity-50"
              >
                <GithubFilledIcon className="w-5 h-5" />
                <span>Sign in with GitHub</span>
              </button>

              {/* Divider */}
              <div className="relative flex items-center justify-center my-4">
                <div className="border-t border-[#262335] w-full" />
                <span className="bg-[#090812] px-3 text-[11px] font-medium text-slate-400 absolute">
                  or continue with
                </span>
              </div>

              {/* Form Error Banner */}
              {formError && (
                <div className="p-3 rounded-xl bg-red-950/50 border border-red-500/40 text-xs text-red-300 flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 shrink-0 text-red-400" />
                  <span>{formError}</span>
                </div>
              )}

              {/* Email & Password Form */}
              <form onSubmit={handleFormSubmit} className="space-y-3.5">
                {authMode === 'signup' && (
                  <div>
                    <label
                      htmlFor="auth-fullname"
                      className="block text-xs font-semibold text-slate-300 mb-1.5"
                    >
                      Full Name
                    </label>
                    <div className="relative flex items-center">
                      <input
                        id="auth-fullname"
                        type="text"
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        autoComplete="name"
                        placeholder="Your full name"
                        className="w-full h-11 rounded-xl bg-[#14121E] border border-[#2A263D] px-3.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-violet-500 focus:ring-1 focus:ring-violet-500 transition-colors"
                      />
                    </div>
                  </div>
                )}

                {authMode === 'signup' && (
                  <div>
                    <label
                      htmlFor="auth-organization"
                      className="block text-xs font-semibold text-slate-300 mb-1.5"
                    >
                      Organization <span className="font-normal text-slate-500">(optional)</span>
                    </label>
                    <input
                      id="auth-organization"
                      type="text"
                      value={organizationName}
                      onChange={(e) => setOrganizationName(e.target.value)}
                      autoComplete="organization"
                      maxLength={100}
                      aria-describedby="auth-organization-hint"
                      placeholder="Your team or company"
                      className="w-full h-11 rounded-xl bg-[#14121E] border border-[#2A263D] px-3.5 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-violet-500 focus:ring-1 focus:ring-violet-500 transition-colors"
                    />
                    <p id="auth-organization-hint" className="mt-1.5 text-xs text-slate-500">
                      Creates a new workspace you administer. Leave blank if a teammate is inviting you.
                    </p>
                  </div>
                )}

                <div>
                  <label
                    htmlFor="auth-email"
                    className="block text-xs font-semibold text-slate-300 mb-1.5"
                  >
                    Email
                  </label>
                  <div className="relative flex items-center">
                    <Mail className="w-4 h-4 text-slate-500 absolute left-3.5 pointer-events-none" />
                    <input
                      id="auth-email"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      required
                      placeholder="you@company.com"
                      className="w-full h-11 pl-10 pr-3.5 rounded-xl bg-[#14121E] border border-[#2A263D] text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-violet-500 focus:ring-1 focus:ring-violet-500 transition-colors"
                    />
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label
                      htmlFor="auth-password"
                      className="text-xs font-semibold text-slate-300"
                    >
                      Password
                    </label>
                    {authMode === 'signin' && (
                      <button
                        type="button"
                        onClick={() => setIsForgotPasswordOpen(true)}
                        className="text-xs font-medium text-violet-400 hover:text-violet-300 transition-colors cursor-pointer"
                      >
                        Forgot password?
                      </button>
                    )}
                  </div>
                  <div className="relative flex items-center">
                    <Lock className="w-4 h-4 text-slate-500 absolute left-3.5 pointer-events-none" />
                    <input
                      id="auth-password"
                      type={showPassword ? 'text' : 'password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      placeholder="Enter your password"
                      className="w-full h-11 pl-10 pr-10 rounded-xl bg-[#14121E] border border-[#2A263D] text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-violet-500 focus:ring-1 focus:ring-violet-500 transition-colors"
                    />
                    <button
                      type="button"
                      aria-label="Toggle password visibility"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3.5 text-slate-400 hover:text-white transition-colors cursor-pointer"
                    >
                      {showPassword ? (
                        <EyeOff className="w-4 h-4" />
                      ) : (
                        <Eye className="w-4 h-4" />
                      )}
                    </button>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full h-12 rounded-xl bg-[#8B5CF6] hover:bg-[#7C3AED] text-white font-semibold text-sm transition-all shadow-[0_4px_20px_rgba(139,92,246,0.4)] flex items-center justify-center gap-2 cursor-pointer active:scale-[0.99] disabled:opacity-50 mt-2"
                >
                  {loading ? (
                    <span className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  ) : (
                    <span>{authMode === 'signin' ? 'Sign in' : 'Create Account'}</span>
                  )}
                </button>
              </form>

              {/* Mode Toggle Link */}
              <div className="text-center text-xs text-slate-400 pt-2">
                {authMode === 'signin' ? (
                  <>
                    Don't have an account?{' '}
                    <button
                      type="button"
                      onClick={() => setAuthMode('signup')}
                      className="font-semibold text-violet-400 hover:text-violet-300 transition-colors cursor-pointer"
                    >
                      Sign up
                    </button>
                  </>
                ) : (
                  <>
                    Already have an account?{' '}
                    <button
                      type="button"
                      onClick={() => setAuthMode('signin')}
                      className="font-semibold text-violet-400 hover:text-violet-300 transition-colors cursor-pointer"
                    >
                      Sign in
                    </button>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* GitHub Configuration & Mode Selection Modal */}
      <Dialog
        open={isConfigModalOpen}
        onClose={() => setIsConfigModalOpen(false)}
        title="GitHub App Connection Mode"
        description="Choose how you want to access the REVORA platform."
        theme="dark"
      >
        <div className="space-y-4 py-2">
          <div className="p-3.5 rounded-xl bg-amber-950/40 border border-amber-800/60 text-xs space-y-2">
            <div className="flex items-center gap-2 text-amber-300 font-bold">
              <ShieldAlert className="w-4 h-4 shrink-0 text-amber-400" />
              <span>GitHub OAuth Client ID Not Yet Configured in .env</span>
            </div>
            <p className="text-amber-200/90 leading-relaxed">
              To perform live GitHub OAuth redirection, configure <code className="bg-amber-900/60 px-1 py-0.5 rounded text-amber-200 font-mono">GITHUB_CLIENT_ID</code> and <code className="bg-amber-900/60 px-1 py-0.5 rounded text-amber-200 font-mono">GITHUB_CLIENT_SECRET</code> in your backend <code className="text-amber-200 font-mono">.env</code>.
            </p>
          </div>

          <div className="space-y-2.5 pt-2">
            <Button
              onClick={() => setIsConfigModalOpen(false)}
              variant="primary"
              size="md"
              className="w-full justify-between bg-violet-600 hover:bg-violet-500 text-white border-violet-600 shadow-md"
            >
              <span>Return to Email Sign-In</span>
            </Button>

            <a
              href="https://github.com/settings/apps/new"
              target="_blank"
              rel="noreferrer"
              className="w-full flex items-center justify-between p-2.5 rounded-full text-xs font-semibold text-slate-300 hover:text-white bg-[#14121E] border border-[#2A263D] hover:border-violet-500/50 transition-colors"
            >
              <span>Create GitHub App / OAuth Keys</span>
              <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
            </a>
          </div>
        </div>
      </Dialog>

      {/* Forgot Password Modal */}
      <Dialog
        open={isForgotPasswordOpen}
        onClose={() => setIsForgotPasswordOpen(false)}
        title="Password Recovery"
        description="Reset your developer credentials."
        theme="dark"
      >
        <div className="space-y-4 py-2 text-xs">
          <p className="text-slate-300 leading-relaxed">
            For local development and testing, you can sign in directly using the preloaded developer credentials:
          </p>
          <div className="p-3 rounded-xl bg-[#14121E] border border-[#2A263D] font-mono space-y-1 text-slate-300">
            <div><span className="text-slate-500">Email:</span> developer@revora.ai</div>
            <div><span className="text-slate-500">Password:</span> SecurePassword123!</div>
          </div>
          <Button
            type="button"
            variant="primary"
            size="md"
            className="w-full bg-violet-600 hover:bg-violet-500 text-white border-violet-600"
            onClick={() => setIsForgotPasswordOpen(false)}
          >
            Got it
          </Button>
        </div>
      </Dialog>
    </div>
  )
}
