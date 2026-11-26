import type { ReviewJobSummary } from '@/types'

const RETRYABLE_STATUSES = new Set(['failed', 'dead_letter'])

/** Only failed or dead-lettered jobs can be retried (POST /reviews/jobs/{id}/retry, Issue #182). */
export function isRetryableJob(job: ReviewJobSummary | null | undefined): job is ReviewJobSummary {
  return Boolean(job && RETRYABLE_STATUSES.has(job.status))
}
