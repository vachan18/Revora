import React from 'react'
import { Badge } from '@/components/ui/badge'
import type { OccurrenceState } from '@/types'

type BadgeVariant = 'info' | 'warning' | 'secondary' | 'outline' | 'violet'

const LIFECYCLE: Record<OccurrenceState, { label: string; description: string; variant: BadgeVariant }> = {
  new: { label: 'New', description: 'First reported in this review', variant: 'info' },
  reopened: {
    label: 'Reopened',
    description: 'Previously fixed, detected again in this review',
    variant: 'warning',
  },
  recurring: {
    label: 'Recurring',
    description: 'Still present from an earlier review; not re-commented on GitHub',
    variant: 'violet',
  },
  carried: {
    label: 'Unchanged',
    description: 'File not changed since the last review; carried over without re-analysis',
    variant: 'outline',
  },
  suppressed: {
    label: 'Suppressed',
    description: 'Dismissed earlier; stays suppressed on later pushes',
    variant: 'secondary',
  },
}

export interface FindingLifecycleBadgeProps {
  state?: OccurrenceState | null
}

/**
 * Shows how a finding relates to the previous review of the pull request (Issue #115).
 * Renders nothing for findings from reviews created before lifecycle tracking existed.
 * The state is conveyed as text (not only color) and described for assistive technology.
 */
export const FindingLifecycleBadge: React.FC<FindingLifecycleBadgeProps> = ({ state }) => {
  if (!state || !(state in LIFECYCLE)) return null
  const { label, description, variant } = LIFECYCLE[state]
  return (
    <Badge
      variant={variant}
      size="sm"
      title={description}
      aria-label={`${label}: ${description}`}
      data-testid="finding-lifecycle-badge"
    >
      {label}
    </Badge>
  )
}
