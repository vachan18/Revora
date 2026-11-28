import React from 'react'
import { Navigate, Outlet } from 'react-router-dom'
import { useUser } from '@/hooks/useUser'
import { getOnboardingPath } from '@/lib/onboarding'

/**
 * Sends a signed-in user who has not finished onboarding to their role's flow (Issue #145).
 *
 * It wraps the app shell, so deep links and bookmarks are covered, not only the sign-in redirect.
 * Authentication itself stays with ProtectedRoute: with no profile (signed out, or `/users/me`
 * failed) the gate steps aside and the existing session and error handling apply.
 */
export const OnboardingGate: React.FC<{ children?: React.ReactNode }> = ({ children }) => {
  const { user, status } = useUser()

  if (!user) {
    if (status === 'loading') {
      return (
        <div
          className="min-h-screen flex items-center justify-center bg-canvas text-ink"
          data-testid="onboarding-gate-loading"
        >
          <div
            className="w-6 h-6 rounded-full border-2 border-violet-500 border-t-transparent animate-spin"
            role="status"
            aria-label="Loading your profile"
          />
        </div>
      )
    }
    return children ? <>{children}</> : <Outlet />
  }

  const onboardingPath = getOnboardingPath(user)
  if (onboardingPath) {
    return <Navigate to={onboardingPath} replace />
  }
  return children ? <>{children}</> : <Outlet />
}
