import React, { useEffect, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { authApi, apiClient } from '@/services/api'

export const ProtectedRoute: React.FC = () => {
  const location = useLocation()
  const [status, setStatus] = useState<'checking' | 'authenticated' | 'unauthenticated'>(
    apiClient.getToken() ? 'checking' : 'unauthenticated',
  )

  useEffect(() => {
    if (!apiClient.getToken()) {
      setStatus('unauthenticated')
      return
    }

    let active = true
    authApi.getSession()
      .then(() => {
        if (active) setStatus('authenticated')
      })
      .catch(() => {
        if (active) setStatus('unauthenticated')
      })

    const handleUnauthorized = () => setStatus('unauthenticated')
    window.addEventListener('revora:unauthorized', handleUnauthorized)

    return () => {
      active = false
      window.removeEventListener('revora:unauthorized', handleUnauthorized)
    }
  }, [])

  if (status === 'checking') {
    return (
      <div className="min-h-screen flex items-center justify-center bg-canvas text-ink">
        <div className="w-6 h-6 rounded-full border-2 border-violet-500 border-t-transparent animate-spin" aria-label="Checking session" />
      </div>
    )
  }

  if (status === 'unauthenticated') {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }

  return <Outlet />
}
