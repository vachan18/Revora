import React from 'react'
import { Badge } from '@/components/ui/badge'
import type { ReviewRunStatus } from '@/types'

export interface StatusBadgeProps {
  status: ReviewRunStatus | 'open' | 'closed' | 'merged'
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status }) => {
  switch (status) {
    case 'completed':
    case 'merged':
      return <Badge variant="success">Completed</Badge>
    case 'in_progress':
    case 'open':
      return <Badge variant="violet">In Progress</Badge>
    case 'pending':
      return <Badge variant="warning">Pending</Badge>
    case 'failed':
    case 'closed':
      return <Badge variant="error">Failed</Badge>
    default:
      return <Badge variant="secondary">{status}</Badge>
  }
}
