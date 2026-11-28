/**
 * REVORA Fixture Data
 * Development-only fixture data for local UI development.
 * NOT a mock backend — clearly labelled fixtures for component previews and testing.
 */

import type {
  User,
  Repository,
  ReviewConfig,
  PullRequest,
  ReviewRun,
  Finding,
  SecurityFinding,
  DashboardMetrics,
  RecentActivity,
  AIProvider,
  ChangedFile,
} from '@/types'

// ─── User ───────────────────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureUser: User = {
  id: 'usr_a1b2c3d4-e5f6-7890-abcd-ef1234567890',
  email: 'sarah.chen@example.com',
  full_name: 'Sarah Chen',
  role: 'member',
  is_active: true,
  organization_id: null,
  created_at: '2025-06-15T09:30:00Z',
  updated_at: '2026-11-10T14:22:00Z',
  onboarding_completed: true,
  onboarding_step: 0,
  github_login: null,
  github_login_verified: false,
}

// ─── Repositories ───────────────────────────────────────────────────────────

const sharedReviewConfig: ReviewConfig = {
  auto_review_enabled: true,
  review_on_open: true,
  review_on_update: false,
  min_file_changes: 1,
  excluded_paths: ['node_modules/', 'dist/', '.next/'],
  severity_threshold: 'low',
  ai_provider: 'gemini',
  ai_model: 'gemini-2.5-pro',
}

/** @fixture Development-only fixture data */
export const fixtureRepositories: Repository[] = [
  {
    id: 'repo_001',
    github_id: 100001,
    owner: 'acme-corp',
    name: 'web-platform',
    full_name: 'acme-corp/web-platform',
    description: 'Main customer-facing web application built with Next.js and TypeScript',
    language: 'TypeScript',
    is_private: false,
    default_branch: 'main',
    installation_id: 50001,
    webhook_active: true,
    auto_review: true,
    review_config: { ...sharedReviewConfig },
    created_at: '2024-01-10T08:00:00Z',
    updated_at: '2026-11-13T10:15:00Z',
    last_activity_at: '2026-11-13T10:15:00Z',
  },
  {
    id: 'repo_002',
    github_id: 100002,
    owner: 'acme-corp',
    name: 'api-gateway',
    full_name: 'acme-corp/api-gateway',
    description: 'REST and GraphQL API gateway — Python FastAPI',
    language: 'Python',
    is_private: true,
    default_branch: 'main',
    installation_id: 50001,
    webhook_active: true,
    auto_review: true,
    review_config: { ...sharedReviewConfig, ai_model: 'gpt-4o', ai_provider: 'openai' },
    created_at: '2024-03-22T12:00:00Z',
    updated_at: '2026-11-12T18:45:00Z',
    last_activity_at: '2026-11-12T18:45:00Z',
  },
  {
    id: 'repo_003',
    github_id: 100003,
    owner: 'acme-corp',
    name: 'mobile-app',
    full_name: 'acme-corp/mobile-app',
    description: 'Cross-platform mobile application — React Native',
    language: 'TypeScript',
    is_private: true,
    default_branch: 'develop',
    installation_id: 50001,
    webhook_active: true,
    auto_review: false,
    review_config: { ...sharedReviewConfig, auto_review_enabled: false },
    created_at: '2025-01-05T09:00:00Z',
    updated_at: '2026-11-11T16:30:00Z',
    last_activity_at: '2026-11-08T11:20:00Z',
  },
  {
    id: 'repo_004',
    github_id: 100004,
    owner: 'acme-corp',
    name: 'data-pipeline',
    full_name: 'acme-corp/data-pipeline',
    description: 'ETL and real-time data processing pipeline — Go microservices',
    language: 'Go',
    is_private: false,
    default_branch: 'main',
    installation_id: 50002,
    webhook_active: false,
    auto_review: true,
    review_config: { ...sharedReviewConfig, severity_threshold: 'medium', ai_provider: 'anthropic', ai_model: 'claude-sonnet-4' },
    created_at: '2025-07-18T14:00:00Z',
    updated_at: '2026-11-10T09:00:00Z',
    last_activity_at: '2026-11-10T09:00:00Z',
  },
]

// ─── Pull Requests ──────────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixturePullRequests: PullRequest[] = [
  {
    id: 'pr_001',
    github_id: 200001,
    repository_id: 'repo_001',
    repository: fixtureRepositories[0],
    number: 342,
    title: 'feat: add real-time notification system with WebSocket support',
    description: 'Implements live notifications using WebSocket connections. Includes connection pooling, automatic reconnection, and a notification center UI.',
    state: 'open',
    author: 'sarahchen',
    author_avatar: 'https://avatars.githubusercontent.com/u/12345678',
    source_branch: 'feature/notifications',
    target_branch: 'main',
    changed_files: 14,
    additions: 847,
    deletions: 123,
    commits: 8,
    labels: ['feature', 'needs-review', 'frontend'],
    review_runs: [],
    created_at: '2026-11-12T09:30:00Z',
    updated_at: '2026-11-13T08:15:00Z',
    merged_at: null,
    closed_at: null,
  },
  {
    id: 'pr_002',
    github_id: 200002,
    repository_id: 'repo_002',
    repository: fixtureRepositories[1],
    number: 189,
    title: 'fix: resolve N+1 query in user endpoint and add caching layer',
    description: 'Addresses the N+1 query issue reported in #180. Adds Redis caching with a 5-minute TTL for the user profile endpoint.',
    state: 'merged',
    author: 'marcusj',
    author_avatar: 'https://avatars.githubusercontent.com/u/23456789',
    source_branch: 'fix/n-plus-one-users',
    target_branch: 'main',
    changed_files: 6,
    additions: 234,
    deletions: 89,
    commits: 3,
    labels: ['bugfix', 'performance', 'backend'],
    review_runs: [],
    created_at: '2026-11-08T14:00:00Z',
    updated_at: '2026-11-10T11:00:00Z',
    merged_at: '2026-11-10T11:00:00Z',
    closed_at: '2026-11-10T11:00:00Z',
  },
  {
    id: 'pr_003',
    github_id: 200003,
    repository_id: 'repo_001',
    repository: fixtureRepositories[0],
    number: 340,
    title: 'refactor: migrate auth module to OAuth 2.1 PKCE flow',
    description: 'Migrates authentication from implicit grant to PKCE-based OAuth 2.1. Breaking change for existing session tokens.',
    state: 'open',
    author: 'liwei',
    author_avatar: 'https://avatars.githubusercontent.com/u/34567890',
    source_branch: 'refactor/oauth-pkce',
    target_branch: 'main',
    changed_files: 22,
    additions: 1120,
    deletions: 650,
    commits: 15,
    labels: ['refactor', 'security', 'breaking-change'],
    review_runs: [],
    created_at: '2026-11-10T16:00:00Z',
    updated_at: '2026-11-13T07:45:00Z',
    merged_at: null,
    closed_at: null,
  },
  {
    id: 'pr_004',
    github_id: 200004,
    repository_id: 'repo_003',
    repository: fixtureRepositories[2],
    number: 78,
    title: 'feat: offline mode with local SQLite sync',
    description: 'Adds offline-first capability using local SQLite and background sync when connectivity is restored.',
    state: 'open',
    author: 'emilyk',
    author_avatar: 'https://avatars.githubusercontent.com/u/45678901',
    source_branch: 'feature/offline-mode',
    target_branch: 'develop',
    changed_files: 18,
    additions: 956,
    deletions: 42,
    commits: 11,
    labels: ['feature', 'mobile', 'offline'],
    review_runs: [],
    created_at: '2026-11-11T10:00:00Z',
    updated_at: '2026-11-13T12:30:00Z',
    merged_at: null,
    closed_at: null,
  },
  {
    id: 'pr_005',
    github_id: 200005,
    repository_id: 'repo_004',
    repository: fixtureRepositories[3],
    number: 56,
    title: 'fix: prevent goroutine leak in stream processor shutdown',
    description: 'Fixes goroutine leak when the stream processor receives SIGTERM. Adds graceful shutdown with a 30s timeout.',
    state: 'merged',
    author: 'sarahchen',
    author_avatar: 'https://avatars.githubusercontent.com/u/12345678',
    source_branch: 'fix/goroutine-leak',
    target_branch: 'main',
    changed_files: 4,
    additions: 78,
    deletions: 31,
    commits: 2,
    labels: ['bugfix', 'critical'],
    review_runs: [],
    created_at: '2026-11-07T08:30:00Z',
    updated_at: '2026-11-08T15:00:00Z',
    merged_at: '2026-11-08T15:00:00Z',
    closed_at: '2026-11-08T15:00:00Z',
  },
  {
    id: 'pr_006',
    github_id: 200006,
    repository_id: 'repo_002',
    repository: fixtureRepositories[1],
    number: 192,
    title: 'chore: upgrade FastAPI to 0.115 and remove deprecated middleware',
    description: 'Dependency upgrade. Removes deprecated CORS middleware and uses the new built-in handler.',
    state: 'closed',
    author: 'marcusj',
    author_avatar: 'https://avatars.githubusercontent.com/u/23456789',
    source_branch: 'chore/fastapi-upgrade',
    target_branch: 'main',
    changed_files: 8,
    additions: 45,
    deletions: 112,
    commits: 4,
    labels: ['chore', 'dependencies'],
    review_runs: [],
    created_at: '2026-11-09T11:00:00Z',
    updated_at: '2026-11-11T09:00:00Z',
    merged_at: null,
    closed_at: '2026-11-11T09:00:00Z',
  },
]

// ─── Review Runs ────────────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureReviewRuns: ReviewRun[] = [
  {
    id: 'run_001',
    pull_request_id: 'pr_001',
    status: 'completed',
    trigger: 'auto',
    ai_provider: 'gemini',
    ai_model: 'gemini-2.5-pro',
    started_at: '2026-11-12T09:31:00Z',
    completed_at: '2026-11-12T09:33:22Z',
    duration_ms: 142200,
    total_findings: 7,
    critical_count: 1,
    high_count: 2,
    medium_count: 3,
    low_count: 1,
    summary: 'Found 7 issues: 1 critical SQL injection risk in the notification query builder, 2 high-severity XSS vectors in the notification renderer, and 3 medium code quality issues. The WebSocket reconnection logic is solid.',
    findings: [],
  },
  {
    id: 'run_002',
    pull_request_id: 'pr_003',
    status: 'in_progress',
    trigger: 'manual',
    ai_provider: 'openai',
    ai_model: 'gpt-4o',
    started_at: '2026-11-13T07:50:00Z',
    completed_at: null,
    duration_ms: null,
    total_findings: 0,
    critical_count: 0,
    high_count: 0,
    medium_count: 0,
    low_count: 0,
    summary: null,
    findings: [],
  },
  {
    id: 'run_003',
    pull_request_id: 'pr_002',
    status: 'completed',
    trigger: 'auto',
    ai_provider: 'openai',
    ai_model: 'gpt-4o',
    started_at: '2026-11-08T14:02:00Z',
    completed_at: '2026-11-08T14:04:45Z',
    duration_ms: 165000,
    total_findings: 3,
    critical_count: 0,
    high_count: 0,
    medium_count: 2,
    low_count: 1,
    summary: 'Cache implementation looks correct. Two medium issues: missing cache invalidation on user update, and the TTL should be configurable. One low-priority style issue.',
    findings: [],
  },
  {
    id: 'run_004',
    pull_request_id: 'pr_004',
    status: 'failed',
    trigger: 'auto',
    ai_provider: 'anthropic',
    ai_model: 'claude-sonnet-4',
    started_at: '2026-11-11T10:05:00Z',
    completed_at: '2026-11-11T10:05:18Z',
    duration_ms: 18000,
    total_findings: 0,
    critical_count: 0,
    high_count: 0,
    medium_count: 0,
    low_count: 0,
    summary: 'Review failed: API rate limit exceeded. Please retry in a few minutes.',
    findings: [],
  },
]

// ─── Findings ───────────────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureFindings: Finding[] = [
  {
    id: 'find_001',
    review_run_id: 'run_001',
    file_path: 'src/services/notifications/query-builder.ts',
    line_start: 45,
    line_end: 52,
    severity: 'critical',
    category: 'security',
    title: 'SQL injection via unsanitised user input in notification query',
    description: 'The `buildNotificationQuery` function interpolates user-supplied `channelId` directly into a raw SQL string without parameterisation, enabling SQL injection.',
    suggestion: 'Use parameterised queries: `db.query(\'SELECT * FROM notifications WHERE channel_id = $1\', [channelId])`',
    code_snippet: `const query = \`SELECT * FROM notifications
  WHERE channel_id = '\${channelId}'
  AND user_id = '\${userId}'
  ORDER BY created_at DESC
  LIMIT \${limit}\`;
return db.raw(query);`,
    confidence: 0.97,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_002',
    review_run_id: 'run_001',
    file_path: 'src/components/NotificationItem.tsx',
    line_start: 28,
    line_end: 33,
    severity: 'high',
    category: 'security',
    title: 'XSS vulnerability: rendering unsanitised HTML in notification body',
    description: 'Using `dangerouslySetInnerHTML` with the raw `notification.body` field allows script injection if notification content originates from user input.',
    suggestion: 'Sanitise with DOMPurify: `dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(notification.body) }}`',
    code_snippet: `<div
  className="notification-body"
  dangerouslySetInnerHTML={{ __html: notification.body }}
/>`,
    confidence: 0.95,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_003',
    review_run_id: 'run_001',
    file_path: 'src/hooks/useWebSocket.ts',
    line_start: 67,
    line_end: 78,
    severity: 'high',
    category: 'bug',
    title: 'Race condition in WebSocket reconnection logic',
    description: 'The reconnection timer is not cleared when a new connection attempt starts, potentially creating multiple concurrent connections competing for the same channel.',
    suggestion: 'Clear the existing timer before setting a new one and add a connection-state guard.',
    code_snippet: `const reconnect = () => {
  setTimeout(() => {
    socketRef.current = new WebSocket(url);
    socketRef.current.onopen = handleOpen;
    socketRef.current.onclose = handleClose;
  }, retryDelay);
  retryDelay = Math.min(retryDelay * 2, 30000);
};`,
    confidence: 0.91,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_004',
    review_run_id: 'run_001',
    file_path: 'src/services/notifications/index.ts',
    line_start: 112,
    line_end: 118,
    severity: 'medium',
    category: 'performance',
    title: 'Unbounded query without pagination on notification fetch',
    description: 'The `getAllNotifications` function fetches all notifications for a user without any pagination, which will degrade as notification volume grows.',
    suggestion: 'Add cursor-based pagination with a sensible default limit (e.g. 50).',
    code_snippet: `export async function getAllNotifications(userId: string) {
  return db.notifications
    .where({ user_id: userId })
    .orderBy('created_at', 'desc')
    .select('*');
}`,
    confidence: 0.88,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_005',
    review_run_id: 'run_001',
    file_path: 'src/components/NotificationCenter.tsx',
    line_start: 15,
    line_end: 22,
    severity: 'medium',
    category: 'bug',
    title: 'Missing error boundary around notification list',
    description: 'If a single notification fails to render (malformed data), the entire notification center crashes with an unhandled exception.',
    suggestion: 'Wrap `NotificationList` in a React error boundary with a fallback UI.',
    code_snippet: `export function NotificationCenter() {
  const { data } = useNotifications();
  return (
    <div className="notification-center">
      <NotificationList items={data} />
    </div>
  );
}`,
    confidence: 0.85,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_006',
    review_run_id: 'run_001',
    file_path: 'src/hooks/useWebSocket.ts',
    line_start: 12,
    line_end: 14,
    severity: 'medium',
    category: 'maintainability',
    title: 'Magic numbers for reconnection delays',
    description: 'Reconnection delay values (1000, 30000) are hard-coded. These should be named constants or configurable options.',
    suggestion: 'Extract to constants: `const INITIAL_RETRY_DELAY = 1000; const MAX_RETRY_DELAY = 30_000;`',
    code_snippet: `let retryDelay = 1000;
const MAX_RETRIES = 10;`,
    confidence: 0.82,
    is_resolved: true,
    resolved_at: '2026-11-12T15:00:00Z',
  },
  {
    id: 'find_007',
    review_run_id: 'run_001',
    file_path: 'src/services/notifications/query-builder.ts',
    line_start: 8,
    line_end: 10,
    severity: 'low',
    category: 'style',
    title: 'Inconsistent naming convention for query builder functions',
    description: 'Functions in this file mix camelCase (`buildNotificationQuery`) and snake_case (`get_channel_filter`). The project standard is camelCase.',
    suggestion: 'Rename `get_channel_filter` to `getChannelFilter` for consistency.',
    code_snippet: `function get_channel_filter(channel: string) {
  return channel === 'all' ? '' : \`AND channel = '\${channel}'\`;
}`,
    confidence: 0.78,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_008',
    review_run_id: 'run_003',
    file_path: 'src/api/users/cache.py',
    line_start: 34,
    line_end: 45,
    severity: 'medium',
    category: 'bug',
    title: 'Missing cache invalidation on user profile update',
    description: 'When a user updates their profile via PUT /users/{id}, the cached profile is not invalidated, serving stale data until the 5-minute TTL expires.',
    suggestion: 'Add `cache.delete(f"user:{user_id}")` in the update endpoint before returning the response.',
    code_snippet: `@router.put("/users/{user_id}")
async def update_user(user_id: str, payload: UserUpdate):
    user = await db.users.update(user_id, payload.dict())
    # BUG: cached version is now stale
    return UserResponse.from_orm(user)`,
    confidence: 0.93,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_009',
    review_run_id: 'run_003',
    file_path: 'src/api/users/cache.py',
    line_start: 12,
    line_end: 15,
    severity: 'medium',
    category: 'maintainability',
    title: 'Hard-coded cache TTL should be configurable',
    description: 'The Redis cache TTL is hard-coded to 300 seconds. This should be pulled from configuration to allow tuning per environment.',
    suggestion: 'Use `settings.CACHE_TTL` from the app configuration module.',
    code_snippet: `CACHE_TTL = 300  # 5 minutes
redis = Redis(host="localhost", port=6379)`,
    confidence: 0.80,
    is_resolved: false,
    resolved_at: null,
  },
  {
    id: 'find_010',
    review_run_id: 'run_003',
    file_path: 'src/api/users/router.py',
    line_start: 56,
    line_end: 60,
    severity: 'low',
    category: 'style',
    title: 'Unused import: json module',
    description: 'The `json` module is imported but never used after the refactor removed manual serialisation.',
    suggestion: 'Remove the unused `import json` statement.',
    code_snippet: `import json  # unused after refactor
from fastapi import APIRouter, Depends
from .cache import get_cached_user`,
    confidence: 0.99,
    is_resolved: true,
    resolved_at: '2026-11-09T10:00:00Z',
  },
  {
    id: 'find_011',
    review_run_id: 'run_001',
    file_path: 'src/components/NotificationBadge.tsx',
    line_start: 5,
    line_end: 12,
    severity: 'medium',
    category: 'performance',
    title: 'Component re-renders on every WebSocket message',
    description: 'The `NotificationBadge` re-renders on every incoming WebSocket message, even when the unread count has not changed, causing unnecessary DOM updates.',
    suggestion: 'Use `React.memo` with a custom comparator or derive the count in a `useMemo` that only updates when the count value changes.',
    code_snippet: `export function NotificationBadge() {
  const { messages } = useWebSocket();
  const unreadCount = messages.filter(m => !m.read).length;
  return (
    <span className="badge">{unreadCount}</span>
  );
}`,
    confidence: 0.86,
    is_resolved: false,
    resolved_at: null,
  },
]

// ─── Dashboard Metrics ──────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureDashboardMetrics: DashboardMetrics = {
  total_repositories: 4,
  total_prs_reviewed: 147,
  total_findings: 683,
  critical_findings: 12,
  avg_review_time_ms: 156000,
  review_accuracy: 0.92,
  findings_by_severity: {
    critical: 12,
    high: 45,
    medium: 234,
    low: 298,
    info: 94,
  },
  findings_by_category: {
    bug: 156,
    security: 78,
    performance: 112,
    style: 189,
    maintainability: 103,
    documentation: 45,
  },
  reviews_this_week: 23,
  trend_direction: 'down',
}

// ─── Recent Activity ────────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureRecentActivity: RecentActivity[] = [
  {
    id: 'act_001',
    type: 'review_completed',
    title: 'Review completed on PR #342',
    description: 'Found 7 issues (1 critical, 2 high) in web-platform',
    repository: 'acme-corp/web-platform',
    timestamp: '2026-11-13T09:33:22Z',
    metadata: { pr_number: 342, findings_count: 7 },
  },
  {
    id: 'act_002',
    type: 'pr_opened',
    title: 'New PR #342 opened',
    description: 'feat: add real-time notification system with WebSocket support',
    repository: 'acme-corp/web-platform',
    timestamp: '2026-11-12T09:30:00Z',
    metadata: { pr_number: 342, author: 'sarahchen' },
  },
  {
    id: 'act_003',
    type: 'finding_resolved',
    title: 'Finding resolved in PR #342',
    description: 'Magic numbers for reconnection delays — marked as resolved',
    repository: 'acme-corp/web-platform',
    timestamp: '2026-11-12T15:00:00Z',
    metadata: { finding_id: 'find_006', pr_number: 342 },
  },
  {
    id: 'act_004',
    type: 'review_completed',
    title: 'Review completed on PR #189',
    description: 'Found 3 issues (2 medium, 1 low) in api-gateway',
    repository: 'acme-corp/api-gateway',
    timestamp: '2026-11-08T14:04:45Z',
    metadata: { pr_number: 189, findings_count: 3 },
  },
  {
    id: 'act_005',
    type: 'repo_connected',
    title: 'Repository connected',
    description: 'acme-corp/data-pipeline is now connected with auto-review enabled',
    repository: 'acme-corp/data-pipeline',
    timestamp: '2026-11-07T14:00:00Z',
    metadata: { auto_review: true },
  },
  {
    id: 'act_006',
    type: 'pr_opened',
    title: 'New PR #78 opened',
    description: 'feat: offline mode with local SQLite sync',
    repository: 'acme-corp/mobile-app',
    timestamp: '2026-11-11T10:00:00Z',
    metadata: { pr_number: 78, author: 'emilyk' },
  },
  {
    id: 'act_007',
    type: 'finding_resolved',
    title: 'Finding resolved in PR #189',
    description: 'Unused import: json module — marked as resolved',
    repository: 'acme-corp/api-gateway',
    timestamp: '2026-11-09T10:00:00Z',
    metadata: { finding_id: 'find_010', pr_number: 189 },
  },
  {
    id: 'act_008',
    type: 'review_completed',
    title: 'Review completed on PR #56',
    description: 'No critical issues found in data-pipeline',
    repository: 'acme-corp/data-pipeline',
    timestamp: '2026-11-08T08:45:00Z',
    metadata: { pr_number: 56, findings_count: 0 },
  },
]

// ─── AI Providers ───────────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureAIProviders: AIProvider[] = [
  {
    id: 'aip_001',
    name: 'Google Gemini',
    slug: 'gemini',
    models: [
      { id: 'mod_001', name: 'Gemini 2.5 Pro', provider: 'gemini', max_tokens: 65536, supports_code_review: true },
      { id: 'mod_002', name: 'Gemini 2.5 Flash', provider: 'gemini', max_tokens: 65536, supports_code_review: true },
    ],
    is_configured: true,
    is_active: true,
  },
  {
    id: 'aip_002',
    name: 'OpenAI',
    slug: 'openai',
    models: [
      { id: 'mod_003', name: 'GPT-4o', provider: 'openai', max_tokens: 128000, supports_code_review: true },
      { id: 'mod_004', name: 'GPT-4o Mini', provider: 'openai', max_tokens: 128000, supports_code_review: true },
    ],
    is_configured: true,
    is_active: true,
  },
  {
    id: 'aip_003',
    name: 'Anthropic',
    slug: 'anthropic',
    models: [
      { id: 'mod_005', name: 'Claude Sonnet 4', provider: 'anthropic', max_tokens: 200000, supports_code_review: true },
      { id: 'mod_006', name: 'Claude Haiku', provider: 'anthropic', max_tokens: 200000, supports_code_review: false },
    ],
    is_configured: false,
    is_active: false,
  },
]

// ─── Changed Files ──────────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureChangedFiles: ChangedFile[] = [
  {
    filename: 'src/services/notifications/query-builder.ts',
    status: 'added',
    additions: 86,
    deletions: 0,
    changes: 86,
    patch: `@@ -0,0 +1,86 @@
+import { db } from '@/lib/database';
+
+function get_channel_filter(channel: string) {
+  return channel === 'all' ? '' : \`AND channel = '\${channel}'\`;
+}
+
+export function buildNotificationQuery(
+  userId: string,
+  channelId: string,
+  limit: number = 50
+) {
+  const query = \`SELECT * FROM notifications
+    WHERE channel_id = '\${channelId}'
+    AND user_id = '\${userId}'
+    ORDER BY created_at DESC
+    LIMIT \${limit}\`;
+  return db.raw(query);
+}`,
    language: 'TypeScript',
  },
  {
    filename: 'src/hooks/useWebSocket.ts',
    status: 'modified',
    additions: 120,
    deletions: 45,
    changes: 165,
    patch: `@@ -1,15 +1,30 @@
-import { useEffect, useRef } from 'react';
+import { useEffect, useRef, useCallback } from 'react';
+import { useAuth } from '@/hooks/useAuth';
 
 export function useWebSocket(url: string) {
   const socketRef = useRef<WebSocket | null>(null);
+  let retryDelay = 1000;
+  const MAX_RETRIES = 10;
 
-  useEffect(() => {
-    const socket = new WebSocket(url);
-    socketRef.current = socket;
-    return () => socket.close();
-  }, [url]);
+  const reconnect = () => {
+    setTimeout(() => {
+      socketRef.current = new WebSocket(url);
+      socketRef.current.onopen = handleOpen;
+      socketRef.current.onclose = handleClose;
+    }, retryDelay);
+    retryDelay = Math.min(retryDelay * 2, 30000);
+  };`,
    language: 'TypeScript',
  },
  {
    filename: 'src/components/NotificationCenter.tsx',
    status: 'added',
    additions: 95,
    deletions: 0,
    changes: 95,
    patch: `@@ -0,0 +1,95 @@
+import React from 'react';
+import { useNotifications } from '@/hooks/useNotifications';
+import { NotificationList } from './NotificationList';
+
+export function NotificationCenter() {
+  const { data } = useNotifications();
+  return (
+    <div className="notification-center">
+      <NotificationList items={data} />
+    </div>
+  );
+}`,
    language: 'TypeScript',
  },
  {
    filename: 'src/components/NotificationItem.tsx',
    status: 'added',
    additions: 42,
    deletions: 0,
    changes: 42,
    patch: `@@ -0,0 +1,42 @@
+import React from 'react';
+
+interface NotificationItemProps {
+  notification: {
+    id: string;
+    title: string;
+    body: string;
+    read: boolean;
+  };
+}
+
+export function NotificationItem({ notification }: NotificationItemProps) {
+  return (
+    <div className={\`notification-item \${notification.read ? '' : 'unread'}\`}>
+      <h4>{notification.title}</h4>
+      <div
+        className="notification-body"
+        dangerouslySetInnerHTML={{ __html: notification.body }}
+      />
+    </div>
+  );
+}`,
    language: 'TypeScript',
  },
  {
    filename: 'README.md',
    status: 'modified',
    additions: 12,
    deletions: 2,
    changes: 14,
    patch: `@@ -45,8 +45,18 @@
 ## Features
 
-### Planned
-- Real-time notifications
+### Real-time Notifications
+
+The app now supports real-time notifications via WebSocket:
+
+- Connection pooling and automatic reconnection
+- Channel-based notification filtering
+- Unread count badge with live updates
+- Notification center with mark-as-read
+
+#### Configuration
+
+Set \`WEBSOCKET_URL\` in your environment to point to the notification server.`,
    language: null,
  },
]

// ─── Security Findings ──────────────────────────────────────────────────────

/** @fixture Development-only fixture data */
export const fixtureSecurityFindings: SecurityFinding[] = [
  {
    id: 'sfind_001',
    review_run_id: 'run_001',
    file_path: 'src/services/notifications/query-builder.ts',
    line_start: 45,
    line_end: 52,
    severity: 'critical',
    category: 'security',
    title: 'SQL Injection via string interpolation in query builder',
    description: 'User-controlled input is interpolated directly into a raw SQL query string, enabling arbitrary SQL execution.',
    suggestion: 'Replace string interpolation with parameterised queries using placeholders ($1, $2).',
    code_snippet: `const query = \`SELECT * FROM notifications WHERE channel_id = '\${channelId}'\`;`,
    confidence: 0.97,
    is_resolved: false,
    resolved_at: null,
    source: 'bandit',
    rule_id: 'B608',
    finding_status: 'confirmed',
    cwe_id: 'CWE-89',
    cve_id: null,
    owasp_category: 'A03:2021 — Injection',
    remediation_effort: 'low',
  },
  {
    id: 'sfind_002',
    review_run_id: 'run_001',
    file_path: 'src/components/NotificationItem.tsx',
    line_start: 28,
    line_end: 33,
    severity: 'high',
    category: 'security',
    title: 'Cross-Site Scripting (XSS) via dangerouslySetInnerHTML',
    description: 'Rendering unsanitised user content with `dangerouslySetInnerHTML` allows injected scripts to execute in the user\'s browser session.',
    suggestion: 'Sanitise with DOMPurify before rendering, or switch to a safe markdown renderer.',
    code_snippet: `dangerouslySetInnerHTML={{ __html: notification.body }}`,
    confidence: 0.95,
    is_resolved: false,
    resolved_at: null,
    source: 'eslint',
    rule_id: 'react/no-danger',
    finding_status: 'open',
    cwe_id: 'CWE-79',
    cve_id: null,
    owasp_category: 'A03:2021 — Injection',
    remediation_effort: 'low',
  },
  {
    id: 'sfind_003',
    review_run_id: 'run_001',
    file_path: 'src/hooks/useWebSocket.ts',
    line_start: 5,
    line_end: 8,
    severity: 'medium',
    category: 'security',
    title: 'WebSocket connection without origin validation',
    description: 'The WebSocket client connects without verifying the server origin. A man-in-the-middle could redirect the connection to a malicious endpoint.',
    suggestion: 'Validate that the WebSocket URL matches a trusted origin before connecting. Use `wss://` exclusively.',
    code_snippet: `const socket = new WebSocket(url); // url from props, unchecked`,
    confidence: 0.82,
    is_resolved: false,
    resolved_at: null,
    source: 'semgrep',
    rule_id: 'cors-wildcard-origin',
    finding_status: 'open',
    cwe_id: 'CWE-346',
    cve_id: null,
    owasp_category: 'A07:2021 — Identification and Authentication Failures',
    remediation_effort: 'medium',
  },
  {
    id: 'sfind_004',
    review_run_id: 'run_003',
    file_path: 'src/api/users/router.py',
    line_start: 22,
    line_end: 28,
    severity: 'high',
    category: 'security',
    title: 'Insecure Direct Object Reference (IDOR) on user endpoint',
    description: 'The GET /users/{user_id} endpoint does not verify that the authenticated user is authorised to access the requested profile, exposing any user\'s data.',
    suggestion: 'Add authorisation middleware that checks `request.user.id == user_id` or admin role.',
    code_snippet: `@router.get("/users/{user_id}")
async def get_user(user_id: str):
    user = await db.users.get(user_id)
    return UserResponse.from_orm(user)`,
    confidence: 0.90,
    is_resolved: false,
    resolved_at: null,
    source: 'ai-review-engine',
    rule_id: null,
    finding_status: 'open',
    cwe_id: 'CWE-639',
    cve_id: 'CVE-2024-28102',
    owasp_category: 'A01:2021 — Broken Access Control',
    remediation_effort: 'medium',
  },
  {
    id: 'sfind_005',
    review_run_id: 'run_003',
    file_path: 'src/api/users/cache.py',
    line_start: 8,
    line_end: 12,
    severity: 'medium',
    category: 'security',
    title: 'Sensitive data stored in Redis without encryption',
    description: 'Full user profiles including email addresses and OAuth tokens are cached in Redis as plaintext JSON. If Redis is compromised, PII is exposed.',
    suggestion: 'Encrypt sensitive fields before caching, or exclude PII from the cached representation.',
    code_snippet: `redis.setex(
    f"user:{user_id}",
    CACHE_TTL,
    json.dumps(user.dict())  # includes email, oauth_token
)`,
    confidence: 0.85,
    is_resolved: false,
    resolved_at: null,
    source: 'ruff',
    rule_id: 'S105',
    finding_status: 'confirmed',
    cwe_id: 'CWE-312',
    cve_id: null,
    owasp_category: 'A02:2021 — Cryptographic Failures',
    remediation_effort: 'high',
  },
]
