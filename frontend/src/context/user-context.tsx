/**
 * Authenticated User Provider Component
 *
 * Holds the real signed-in user from `GET /users/me` (Issue #228). There is no placeholder identity:
 * `user` is null until the profile is known, and `status` says why (loading, signed out, or error).
 */

import React, { useEffect, useState, useCallback, useRef, useMemo } from 'react'
import { ApiClientError, userApi } from '@/services/api'
import { UserContext, parseUser, type UserContextValue, type UserStatus } from './user-context-def'
import type { User } from '@/types'

export const UserProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<UserStatus>('loading')
  const [error, setError] = useState<string | null>(null)
  // Each fetch or clear bumps this; a response from an older request is dropped, so a profile that
  // arrives after logout (or after another user signs in) can never be shown.
  const requestSeq = useRef(0)

  const clearUser = useCallback(() => {
    requestSeq.current += 1
    setUser(null)
    setError(null)
    setStatus('unauthenticated')
  }, [])

  const refreshUser = useCallback(async (): Promise<User | null> => {
    const seq = ++requestSeq.current
    setStatus('loading')
    setError(null)
    try {
      const next = parseUser(await userApi.getMe())
      if (seq !== requestSeq.current) return null
      setUser(next)
      setStatus('authenticated')
      return next
    } catch (err: unknown) {
      if (seq !== requestSeq.current) return null
      if (err instanceof ApiClientError && err.status === 401) {
        setUser(null)
        setStatus('unauthenticated')
        return null
      }
      setError(err instanceof Error && err.message ? err.message : 'Failed to fetch user profile')
      setStatus('error')
      return null
    }
  }, [])

  useEffect(() => {
    // Covers a reload on a protected page, where the HttpOnly session cookie is still valid (#218).
    void refreshUser()
  }, [refreshUser])

  useEffect(() => {
    // The API client fires this on an unrecoverable 401 (session expired / revoked).
    window.addEventListener('revora:unauthorized', clearUser)
    return () => window.removeEventListener('revora:unauthorized', clearUser)
  }, [clearUser])

  const value = useMemo<UserContextValue>(
    () => ({ user, status, loading: status === 'loading', error, refreshUser, clearUser }),
    [user, status, error, refreshUser, clearUser],
  )

  return <UserContext.Provider value={value}>{children}</UserContext.Provider>
}
