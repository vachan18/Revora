import React, { useEffect, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { authApi } from '@/services/api'
import { hasRequiredRole, type UserRole } from '@/types'
import { ForbiddenState } from '@/components/shared/forbidden-state'

export interface ProtectedRouteProps {
  allowedRoles?: UserRole[] | UserRole
  children?: React.ReactNode
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  allowedRoles,
  children,
}) => {
  const location = useLocation()
  const [status, setStatus] = useState<
    'checking' | 'authenticated' | 'unauthenticated' | 'unauthorized'
  >('checking')
  const [userRole, setUserRole] = useState<string | null>(null)

  const normalizedAllowedRoles = React.useMemo(() => {
    if (!allowedRoles) return undefined
    return Array.isArray(allowedRoles) ? allowedRoles : [allowedRoles]
  }, [allowedRoles])

  useEffect(() => {
    let active = true
    // The access token is not persisted (Issue #218): always ask the backend, which authenticates
    // the HttpOnly session cookie. An expired access token is refreshed by the API client's 401 path.
    authApi
      .getSession()
      .then((session) => {
        if (!active) return
        const role = session.role || 'member'
        setUserRole(role)

        if (hasRequiredRole(role, normalizedAllowedRoles)) {
          setStatus('authenticated')
        } else {
          // Role restriction triggered: fails closed without destroying active session
          setStatus('unauthorized')
        }
      })
      .catch(() => {
        if (active) setStatus('unauthenticated')
      })

    const handleUnauthorized = () => {
      setStatus('unauthenticated')
    }

    window.addEventListener('revora:unauthorized', handleUnauthorized)

    return () => {
      active = false
      window.removeEventListener('revora:unauthorized', handleUnauthorized)
    }
  }, [location.pathname, normalizedAllowedRoles])

  if (status === 'checking') {
    return (
      <div
        className="min-h-screen flex items-center justify-center bg-canvas text-ink"
        data-testid="protected-route-loading"
      >
        <div
          className="w-6 h-6 rounded-full border-2 border-violet-500 border-t-transparent animate-spin"
          aria-label="Checking session"
        />
      </div>
    )
  }

  if (status === 'unauthenticated') {
    const intendedTarget = location.pathname + location.search
    return (
      <Navigate
        to={`/login?from=${encodeURIComponent(intendedTarget)}`}
        replace
        state={{ from: intendedTarget }}
      />
    )
  }

  if (status === 'unauthorized') {
    return (
      <ForbiddenState
        requiredRole={normalizedAllowedRoles}
        currentRole={userRole || undefined}
      />
    )
  }

  return children ? <>{children}</> : <Outlet />
}
