import React from 'react'
import { Avatar } from '@/components/ui/avatar'
import { Skeleton } from '@/components/ui/skeleton'
import { useUser } from '@/hooks/useUser'
import { cn } from '@/lib/utils'
import { getUserDisplayName, getUserHandle } from '@/types'

interface UserIdentityProps {
  /** Show the name and handle next to the avatar (false for the collapsed sidebar). */
  showText?: boolean
  nameClassName?: string
  handleClassName?: string
}

/**
 * Avatar, name and handle of the signed-in user for the app shell (Issue #228).
 * Shows a skeleton while the profile loads and a neutral note if it could not be loaded,
 * never a placeholder identity.
 */
export const UserIdentity: React.FC<UserIdentityProps> = ({
  showText = true,
  nameClassName,
  handleClassName,
}) => {
  const { user, status } = useUser()

  if (!user) {
    if (status === 'error') {
      return (
        <div className="flex items-center gap-2.5 min-w-0" data-testid="user-identity-error">
          <Avatar fallback="?" size="sm" alt="Profile unavailable" />
          {showText && <span className="text-xs text-ink-secondary truncate">Profile unavailable</span>}
        </div>
      )
    }
    return (
      <div className="flex items-center gap-2.5 min-w-0" aria-busy="true" data-testid="user-identity-loading">
        <Skeleton className="w-7 h-7 rounded-full shrink-0" />
        {showText && (
          <div className="flex flex-col gap-1.5 min-w-0">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-2.5 w-16" />
          </div>
        )}
        <span className="sr-only">Loading profile</span>
      </div>
    )
  }

  const displayName = getUserDisplayName(user)
  return (
    <div className="flex items-center gap-2.5 min-w-0">
      <Avatar fallback={displayName} alt={displayName} size="sm" />
      {showText && (
        <div className="flex flex-col min-w-0">
          <span className={cn('text-xs font-semibold text-ink truncate', nameClassName)}>{displayName}</span>
          <span className={cn('text-ink-secondary truncate', handleClassName)}>@{getUserHandle(user)}</span>
        </div>
      )}
    </div>
  )
}
