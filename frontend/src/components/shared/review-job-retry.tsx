import React, { useState } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useToast } from '@/hooks/useToast'
import { useUser } from '@/hooks/useUser'
import { isRetryableJob } from '@/lib/review-job'
import { reviewApi, ApiClientError } from '@/services/api'
import type { ReviewJobRetryResponse, ReviewJobSummary } from '@/types'

const RETRY_ROLES = new Set(['admin', 'member'])

interface ReviewJobRetryProps {
  job: ReviewJobSummary | null | undefined
  /** Called after a successful retry, e.g. to reload the page and follow the new job. */
  onRetried?: (result: ReviewJobRetryResponse) => void | Promise<void>
}

/**
 * Shows why a review job failed and lets admins/members retry it (Issue #182).
 * Renders nothing unless the latest job is failed or dead-lettered.
 */
export const ReviewJobRetry: React.FC<ReviewJobRetryProps> = ({ job, onRetried }) => {
  const { user } = useUser()
  const toast = useToast()
  const [isRetrying, setIsRetrying] = useState(false)

  if (!isRetryableJob(job)) return null
  const canRetry = RETRY_ROLES.has(user?.role ?? '')

  const handleRetry = async () => {
    setIsRetrying(true)
    try {
      const result = await reviewApi.retryJob(job.id)
      toast.success(
        'Review job retried',
        result.dispatched ? 'A new review job has been queued.' : 'A new job is queued and will be picked up shortly.',
      )
      await onRetried?.(result)
    } catch (err) {
      toast.error(
        'Retry failed',
        err instanceof ApiClientError && err.message ? err.message : 'The review job could not be retried.',
      )
    } finally {
      setIsRetrying(false)
    }
  }

  return (
    <div
      role="status"
      className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-[9px] border border-red-200 bg-red-50 dark:border-rose-800/60 dark:bg-rose-950/30 text-xs"
      data-testid="review-job-retry"
    >
      <div className="flex items-start gap-2 text-ink">
        <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0 text-red-600 dark:text-rose-300" aria-hidden="true" />
        <span>
          <span className="font-bold">{job.status === 'dead_letter' ? 'Review job dead-lettered: ' : 'Review job failed: '}</span>
          <span className="text-ink-secondary">{job.status_detail}</span>
        </span>
      </div>
      {canRetry && (
        <Button
          variant="secondary"
          size="sm"
          onClick={handleRetry}
          disabled={isRetrying}
          aria-busy={isRetrying}
          leftIcon={<RotateCcw className={isRetrying ? 'w-4 h-4 animate-spin' : 'w-4 h-4'} aria-hidden="true" />}
        >
          {isRetrying ? 'Retrying…' : 'Retry review job'}
        </Button>
      )}
    </div>
  )
}
