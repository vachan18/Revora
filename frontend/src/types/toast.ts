/**
 * Toast Notification System Types (Issue #95)
 */

export type ToastVariant = 'success' | 'error' | 'warning' | 'info' | 'critical'

export interface ToastAction {
  label: string
  onClick?: () => void
  href?: string
}

export interface Toast {
  id: string
  title: string
  message?: string
  variant: ToastVariant
  duration?: number // Milliseconds (0 or undefined for persistent / manual dismiss)
  count?: number // Multiplier badge for deduplicated consecutive events (e.g. x2)
  action?: ToastAction
  dismissible?: boolean
  createdAt: number
}

export interface ShowToastOptions {
  title: string
  message?: string
  variant?: ToastVariant
  duration?: number
  action?: ToastAction
  dismissible?: boolean
}

export interface NotificationPreference {
  id: string
  user_id: string
  notify_critical_findings: boolean
  notify_high_findings: boolean
  notify_review_completed: boolean
  notify_review_failed: boolean
  notify_repo_sync: boolean
  notify_webhook_failures: boolean
  notify_ai_failures: boolean
  email_notifications_enabled: boolean
  email_daily_digest: boolean
  digest_frequency: 'daily' | 'weekly' | 'off'
  created_at?: string
  updated_at?: string
}

export interface NotificationPreferenceUpdatePayload {
  notify_critical_findings?: boolean
  notify_high_findings?: boolean
  notify_review_completed?: boolean
  notify_review_failed?: boolean
  notify_repo_sync?: boolean
  notify_webhook_failures?: boolean
  notify_ai_failures?: boolean
  email_notifications_enabled?: boolean
  email_daily_digest?: boolean
  digest_frequency?: 'daily' | 'weekly' | 'off'
}

export interface NotificationItem {
  id: string
  recipient_user_id: string
  organization_id?: string
  repository_id?: string
  pull_request_id?: string
  finding_id?: string
  event_type: string
  category: string
  severity: string
  title: string
  message: string
  source_module?: string
  action_url?: string
  is_read: boolean
  read_at?: string
  is_archived?: boolean
  archived_at?: string
  created_at: string
}
