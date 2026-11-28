/**
 * REVORA Type Definitions
 * Core entity types matching backend schema from docs/ARCHITECTURE.md
 */

// ─── User & Roles ────────────────────────────────────────────────────────────

export type UserRole = 'admin' | 'member' | 'viewer'

export interface UserSession {
  user_id: string
  email: string
  role: UserRole
  organization_id?: string | null
}

export function hasRequiredRole(userRole: string | undefined, allowedRoles?: (UserRole | string)[]): boolean {
  if (!allowedRoles || allowedRoles.length === 0) return true
  if (!userRole) return false
  if (userRole === 'admin') return true
  return allowedRoles.includes(userRole)
}

export const USER_ROLES: readonly UserRole[] = ['admin', 'member', 'viewer']

export function isUserRole(value: unknown): value is UserRole {
  return typeof value === 'string' && (USER_ROLES as readonly string[]).includes(value)
}

/** The signed-in user exactly as `GET /users/me` returns it (backend `UserRead`). */
export interface User {
  id: string
  email: string
  full_name: string | null
  role: UserRole
  is_active: boolean
  organization_id: string | null
  created_at: string
  updated_at: string
  /** Issue #145: false until the user finishes or skips the role-based onboarding flow. */
  onboarding_completed: boolean
  onboarding_step: number
  github_login: string | null
  /** True only when the login was proven through GitHub sign-in. */
  github_login_verified: boolean
}

// ─── Onboarding (Issue #145) ────────────────────────────────────────────────

export type OnboardingFlow = 'admin' | 'member'
export type ReviewPreset = 'strict_security' | 'standard' | 'high_speed'
export type TechStack =
  | 'python'
  | 'typescript'
  | 'javascript'
  | 'go'
  | 'java'
  | 'rust'
  | 'ruby'
  | 'csharp'
  | 'php'
  | 'kotlin'

export interface OnboardingChecklistItem {
  id: string
  label: string
  done: boolean
  href: string
}

export interface OnboardingStatus {
  flow: OnboardingFlow
  completed: boolean
  current_step: number
  total_steps: number
  needs_workspace: boolean
  checklist: OnboardingChecklistItem[]
  checklist_complete: boolean
}

export interface WorkspaceSetupResult {
  organization_id: string
  organization_name: string
  review_preset: ReviewPreset
  tech_stack: TechStack[]
  organization_created: boolean
  /** Present only when the organization was just created: the session now carries its id. */
  session: { access_token: string } | null
}

/** A finding as the review engine returns it (backend `EngineFinding`), before it is stored. */
export interface EngineFinding {
  finding_id?: string | null
  category: string
  severity: Severity
  file_path: string
  line_start: number
  line_end: number
  title: string
  description: string
  suggested_remediation: string
  rule_id?: string | null
  cwe_id?: string | null
}

export interface DemoReviewResult {
  filename: string
  diff_text: string
  result: {
    commit_sha: string
    findings: EngineFinding[]
    summary: { total_findings: number; provider_used: string; duration_ms: number }
  }
  suggested_fix: string
  is_sample: true
}

export interface OrganizationSummary {
  id: string
  name: string
  slug: string
}

export interface OrganizationMember {
  id: string
  email: string
  full_name: string | null
  role: string
  is_active: boolean
}

export interface GitHubIntegrationStatus {
  configured: boolean
  webhook_configured: boolean
  message: string
  install_url: string | null
}

export interface GitHubInstallationSummary {
  id: string
  installation_id: number
  account_login: string
}

/** Name to show for a user: their full name, otherwise their email. Never a made-up identity. */
export function getUserDisplayName(user: Pick<User, 'full_name' | 'email'>): string {
  return user.full_name?.trim() || user.email
}

/** Short handle derived from the user's real email (its local part). */
export function getUserHandle(user: Pick<User, 'email'>): string {
  return user.email.split('@')[0] || user.email
}

// ─── Repository ─────────────────────────────────────────────────────────────

export interface Repository {
  id: string
  github_id: number
  owner: string
  name: string
  full_name: string
  description: string | null
  language: string | null
  is_private: boolean
  default_branch: string
  installation_id: string | number | null
  installation_status?: 'active' | 'suspended' | 'disconnected'
  webhook_active: boolean
  auto_review: boolean
  review_config: ReviewConfig
  created_at: string
  updated_at: string
  last_activity_at: string | null
  last_sync_at?: string | null
}

export interface ReviewConfig {
  auto_review_enabled: boolean
  review_on_open: boolean
  review_on_update: boolean
  min_file_changes: number
  excluded_paths: string[]
  severity_threshold: Severity
  ai_provider: string
  ai_model: string
}

export interface EffectiveReviewPolicy {
  provider: string
  model_name?: string
  severity_threshold: Severity
  ignore_patterns: string[]
  max_diff_size_kb: number
  max_files_limit: number
  auto_suggest_fixes: boolean
  generate_unit_tests: boolean
  rules_profile: 'strict' | 'balanced' | 'relaxed'
  auto_review_enabled: boolean
  custom_instructions?: string | null
}

export interface EffectivePolicyResponse {
  repository_id: string
  organization_id?: string | null
  version: number
  effective_policy: EffectiveReviewPolicy
  sources: Record<string, 'repository' | 'organization' | 'system_default'>
  repository_overrides: Partial<EffectiveReviewPolicy>
  organization_baseline: EffectiveReviewPolicy
  updated_at: string
  updated_by?: string | null
}

export interface ReviewPolicyUpdatePayload {
  provider?: string
  model_name?: string
  severity_threshold?: Severity
  ignore_patterns?: string[]
  max_diff_size_kb?: number
  max_files_limit?: number
  auto_suggest_fixes?: boolean
  generate_unit_tests?: boolean
  rules_profile?: 'strict' | 'balanced' | 'relaxed'
  auto_review_enabled?: boolean
  custom_instructions?: string
}

export interface PolicyAuditHistoryItem {
  id: string
  action: string
  version: number
  actor_id?: string | null
  actor_email?: string | null
  actor_name?: string | null
  changes: Record<string, { old: unknown; new: unknown }>
  created_at: string
}

// ─── Pull Request ───────────────────────────────────────────────────────────

export interface PullRequest {
  id: string
  github_id: number
  repository_id: string
  /** Head commit the next review runs against (PullRequestRead.head_sha). */
  head_sha?: string | null
  repository: Repository
  number: number
  title: string
  description: string | null
  state: 'open' | 'closed' | 'merged'
  author: string
  author_avatar: string
  source_branch: string
  target_branch: string
  changed_files: number
  additions: number
  deletions: number
  commits: number
  labels: string[]
  review_runs: ReviewRun[]
  created_at: string
  updated_at: string
  merged_at: string | null
  closed_at: string | null
}

// ─── Review ─────────────────────────────────────────────────────────────────

export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info'
export type ReviewRunStatus = 'pending' | 'in_progress' | 'completed' | 'failed' | 'superseded'
export type ReviewScope = 'full' | 'incremental'
export type FindingCategory = 'bug' | 'security' | 'performance' | 'style' | 'maintainability' | 'documentation'

export interface ReviewRun {
  id: string
  pull_request_id: string
  status: ReviewRunStatus
  conclusion?: string | null
  trigger: 'auto' | 'manual'
  ai_provider: string
  ai_model: string
  started_at: string
  completed_at: string | null
  duration_ms: number | null
  total_findings: number
  critical_count: number
  high_count: number
  medium_count: number
  low_count: number
  summary: string | null
  findings: Finding[]
  // Incremental re-review lifecycle (Issue #115). Absent/null for reviews created before #115.
  review_scope?: ReviewScope | null
  base_commit_sha?: string | null
  new_findings_count?: number
  recurring_findings_count?: number
  resolved_findings_count?: number
  reopened_findings_count?: number
  // Newest durable job for this review (Issue #182). Absent from older API responses.
  latest_job?: ReviewJobSummary | null
}

export type ReviewJobStatus = 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled' | 'dead_letter'

/** Latest background job state for a review (ReviewRead.latest_job). */
export interface ReviewJobSummary {
  id: string
  status: ReviewJobStatus
  attempt_count: number
  max_attempts: number
  error_code: string | null
  status_detail: string
  dead_lettered_at: string | null
  completed_at: string | null
  created_at: string
}

/** POST /reviews/jobs/{job_id}/retry response. */
export interface ReviewJobRetryResponse {
  job_id: string
  previous_job_id: string
  review_id: string
  status: ReviewJobStatus
  status_detail: string
  dispatched: boolean
}

/** A finding from an earlier push that a review found fixed (GET /reviews/{id}/resolved-findings). */
export interface ResolvedFinding {
  id: string
  pull_request_id: string
  status: 'open' | 'resolved' | 'suppressed'
  file_path: string
  line_start: number
  line_end: number
  category: string
  severity: Severity
  title: string
  first_seen_commit_sha: string | null
  last_seen_commit_sha: string | null
  resolved_commit_sha: string | null
  resolved_at: string | null
  reopened_count: number
}

export interface StreamTicketResponse {
  ticket: string
  expires_in: number
  review_id: string
}

export type FindingStatus = 'open' | 'confirmed' | 'dismissed_false_positive' | 'resolved' | 'provisional'
/** How a finding relates to the previous review of the same pull request (Issue #115). */
export type OccurrenceState = 'new' | 'recurring' | 'reopened' | 'suppressed' | 'carried'
export type FindingSource = 'bandit' | 'ruff' | 'eslint' | 'semgrep' | 'secret_scanner' | 'dependency_scanner' | 'ai-review-engine' | string

export interface Finding {
  id: string
  review_run_id: string
  file_path: string
  line_start: number
  line_end: number
  severity: Severity
  category: FindingCategory
  title: string
  description: string
  suggestion: string | null
  code_snippet: string | null
  confidence: number
  is_resolved: boolean
  resolved_at: string | null
  source?: FindingSource
  rule_id?: string | null
  cwe_id?: string | null
  owasp_category?: string | null
  finding_status?: FindingStatus
  dismissal_reason?: string | null
  identity_id?: string | null
  occurrence_state?: OccurrenceState | null
}

// ─── Security ───────────────────────────────────────────────────────────────

export interface SecurityFinding extends Finding {
  cwe_id: string | null
  cve_id: string | null
  owasp_category: string | null
  remediation_effort: 'low' | 'medium' | 'high'
}

// ─── Analytics ──────────────────────────────────────────────────────────────

export interface DashboardMetrics {
  total_repositories: number
  total_prs_reviewed: number
  total_findings: number
  critical_findings: number
  avg_review_time_ms: number
  review_accuracy: number | null
  findings_by_severity: Record<Severity, number>
  findings_by_category: Record<FindingCategory, number>
  reviews_this_week: number
  trend_direction: 'up' | 'down' | 'stable'
}

export interface RecentActivity {
  id: string
  type: 'review_completed' | 'pr_opened' | 'finding_resolved' | 'repo_connected'
  title: string
  description: string
  repository: string
  timestamp: string
  metadata: Record<string, unknown>
}

// ─── AI Provider ────────────────────────────────────────────────────────────

export interface AIProvider {
  id: string
  name: string
  slug: 'gemini' | 'openai' | 'anthropic' | 'groq' | 'custom'
  models: AIModel[]
  is_configured: boolean
  is_active: boolean
}

/** An organization's configured provider exactly as the backend returns it (`AIProviderRead`). */
export interface ConfiguredAIProvider {
  id: string
  provider_name: string
  model_name: string
  api_base_url: string | null
  masked_api_key: string
  is_active: boolean
  is_default: boolean
}

export interface AIModel {
  id: string
  name: string
  provider: string
  max_tokens: number
  supports_code_review: boolean
}

export interface AIProviderConfig {
  provider_slug: string
  api_key: string
  default_model: string
  max_tokens: number
  temperature: number
}

// ─── Settings ───────────────────────────────────────────────────────────────

export interface UserSettings {
  notifications_enabled: boolean
  email_notifications: boolean
  auto_review_default: boolean
  default_severity_threshold: Severity
  theme: 'light' | 'dark' | 'system'
}

// ─── API Response Wrappers ──────────────────────────────────────────────────

export interface AuthTokenResponse {
  access_token: string
  refresh_token?: string | null
  token_type: string
  expires_in_seconds: number
  user_id: string
  email: string
  role: 'admin' | 'member' | 'viewer'
  organization_id?: string | null
}

export interface PaginatedResponse<T> {
  items: T[]
  data?: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

// ─── Fix Proposal ───────────────────────────────────────────────────────────

export interface FixProposal {
  id: string
  finding_id: string
  repository_id: string
  pull_request_id?: string | null
  status: 'pending_review' | 'approved' | 'rejected' | 'applied'
  suggested_snippet: string
  original_snippet: string
  diff_patch: string
  explanation: string
  side_effects_analysis?: string | null
  confidence_score: number
  reviewed_by?: string | null
  review_notes?: string | null
  reviewed_at?: string | null
  applied_at?: string | null
  created_at: string
  updated_at?: string
}

export interface ApiError {
  detail?: string
  status_code?: number
  error_code?: string
  /** Shape produced by the backend exception handlers: {"error": {code, message, details}}. */
  error?: { code?: string; message?: string; details?: unknown }
}

// ─── Changed File (for PR diff viewer) ──────────────────────────────────────

export interface ChangedFile {
  filename: string
  status: 'added' | 'modified' | 'removed' | 'renamed'
  additions: number
  deletions: number
  changes: number
  patch: string | null
  previous_filename?: string
  language: string | null
}

// ─── Webhook Event ──────────────────────────────────────────────────────────

export interface WebhookEvent {
  id: string
  event_type: string
  repository: string
  action: string
  payload_summary: string
  processed: boolean
  created_at: string
}

// ─── AI Usage, Cost, Latency & Quality (Issue #117) ────────────────────────
// Costs are USD estimates from list prices. `cost_usd: null` means nothing in the
// group could be priced (never shown as $0); `unpriced_calls` counts what is missing.

export interface AIUsageTotals {
  calls: number
  successful_calls: number
  failed_calls: number
  skipped_calls: number
  cache_hits: number
  fallback_calls: number
  unpriced_calls: number
  input_tokens: number
  output_tokens: number
  cost_usd: number | null
  error_rate: number | null
  fallback_rate: number | null
  avg_latency_ms: number | null
  p50_latency_ms: number | null
  p95_latency_ms: number | null
}

export interface AIModelUsage {
  provider: string
  model: string
  calls: number
  failed_calls: number
  fallback_calls: number
  unpriced_calls: number
  input_tokens: number
  output_tokens: number
  cost_usd: number | null
  error_rate: number | null
  p95_latency_ms: number | null
}

export interface AIUsageSummary {
  window_days: number
  window_start: string
  window_end: string
  totals: AIUsageTotals
  by_model: AIModelUsage[]
  by_operation: { operation: string; calls: number; cost_usd: number | null }[]
  daily: { date: string; calls: number; cost_usd: number | null }[]
}

export interface AIReviewCost {
  review_id: string
  pull_request_id: string | null
  pr_number: number | null
  pr_title: string | null
  repository_id: string | null
  repository_name: string | null
  first_call_at: string
  calls: number
  failed_calls: number
  fallback_calls: number
  unpriced_calls: number
  cost_usd: number | null
  total_latency_ms: number
}

export interface AIBenchmarkSummary {
  run_id: string
  created_at: string
  dataset_version: string
  mode: string
  case_count: number
  precision: number
  recall: number
  f1_score: number
  false_positive_rate: number
  passed_gates: boolean
}

export interface AIModelQuality {
  provider: string
  model: string
  findings: number
  confirmed_findings: number
  dismissed_false_positives: number
  false_positive_rate: number | null
  accuracy: number | null
  review_calls: number
  reviews: number
  cost_usd: number | null
  avg_cost_per_review_usd: number | null
  p95_latency_ms: number | null
  benchmark: AIBenchmarkSummary | null
}

export interface AIModelQualityReport {
  window_days: number
  models: AIModelQuality[]
}

export interface AICallEvent {
  id: string
  created_at: string
  operation: string
  provider: string
  model: string
  outcome: 'success' | 'error' | 'skipped_circuit_open' | 'skipped_unconfigured' | 'cache_hit' | string
  error_category: string | null
  http_status: number | null
  cache_status: string | null
  is_fallback: boolean
  failover_position: number | null
  job_attempt: number | null
  input_tokens: number | null
  output_tokens: number | null
  cost_usd: number | null
  pricing_status: string
  latency_ms: number
}

export interface ReviewAIUsage {
  review_id: string
  totals: AIUsageTotals
  calls: AICallEvent[]
  truncated: boolean
}

export type AIBudgetLevel = 'unconfigured' | 'disabled' | 'ok' | 'warning' | 'critical'

export interface AIBudget {
  monthly_budget_usd: number
  warning_threshold_pct: number
  critical_threshold_pct: number
  enabled: boolean
  updated_at?: string | null
}

export interface AIBudgetStatus {
  budget: AIBudget | null
  month_start: string
  spend_usd: number
  unpriced_calls: number
  utilization_pct: number | null
  level: AIBudgetLevel
}

export * from './toast'


