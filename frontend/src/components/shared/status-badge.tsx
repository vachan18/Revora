import React from 'react'
import { Badge } from '@/components/ui/badge'
import type { ReviewRunStatus } from '@/types'
import {
  GitPullRequest,
  GitMerge,
  GitPullRequestClosed,
  CheckCircle2,
  Clock,
  AlertTriangle,
  XCircle,
} from 'lucide-react'

export interface StatusBadgeProps {
  status: ReviewRunStatus | 'open' | 'closed' | 'merged'
  showIcon?: boolean
}

/**
 * Renders status badges aligned with:
 * 1. GitHub Pull Request lifecycle:
 *    - Open PR -> Green
 *    - Closed PR -> Red
 *    - Merged PR -> Purple
 * 2. REVORA AI Review Pipeline states:
 *    - Completed -> Green
 *    - In Progress -> Purple/Violet
 *    - Pending -> Amber
 *    - Failed -> Red
 *    - Superseded (a newer push replaced this review) -> Neutral
 */
export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, showIcon = true }) => {
  switch (status) {
    case 'open':
      return (
        <Badge variant="success" className="gap-1 font-semibold">
          {showIcon && <GitPullRequest className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />}
          <span>Open</span>
        </Badge>
      )
    case 'merged':
      return (
        <Badge variant="violet" className="gap-1 font-semibold">
          {showIcon && <GitMerge className="w-3 h-3 text-violet-deep dark:text-violet" />}
          <span>Merged</span>
        </Badge>
      )
    case 'closed':
      return (
        <Badge variant="error" className="gap-1 font-semibold">
          {showIcon && <GitPullRequestClosed className="w-3 h-3 text-rose-600 dark:text-rose-400" />}
          <span>Closed</span>
        </Badge>
      )
    case 'completed':
      return (
        <Badge variant="success" className="gap-1 font-medium">
          {showIcon && <CheckCircle2 className="w-3 h-3" />}
          <span>Completed</span>
        </Badge>
      )
    case 'in_progress':
      return (
        <Badge variant="violet" className="gap-1 font-medium">
          {showIcon && <Clock className="w-3 h-3" />}
          <span>In Progress</span>
        </Badge>
      )
    case 'pending':
      return (
        <Badge variant="warning" className="gap-1 font-medium">
          {showIcon && <AlertTriangle className="w-3 h-3" />}
          <span>Pending</span>
        </Badge>
      )
    case 'failed':
      return (
        <Badge variant="error" className="gap-1 font-medium">
          {showIcon && <XCircle className="w-3 h-3" />}
          <span>Failed</span>
        </Badge>
      )
    case 'superseded':
      return (
        <Badge variant="secondary" className="gap-1 font-medium">
          {showIcon && <Clock className="w-3 h-3" />}
          <span>Superseded</span>
        </Badge>
      )
    default:
      return <Badge variant="secondary">{status}</Badge>
  }
}
