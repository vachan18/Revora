/**
 * Authenticated User Provider Component
 */

import React, { useEffect, useState, useCallback } from 'react'
import { userApi } from '@/services/api'
import { UserContext, defaultUser } from './user-context-def'
import type { User } from '@/types'

export const UserProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User>(defaultUser)
  const [, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const refreshUser = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await userApi.getMe()
      if (data) {
        setUser({
          id: data.id,
          github_id: data.github_id || 1,
          username: (data as any).full_name ? (data as any).full_name.toLowerCase().replace(/\s+/g, '') : data.username || 'developer',
          email: data.email || 'developer@revora.ai',
          avatar_url: data.avatar_url || `https://github.com/${data.username || 'ghost'}.png`,
          display_name: (data as any).full_name || data.display_name || 'Revora Engineer',
          role: data.role || 'member',
          created_at: data.created_at || new Date().toISOString(),
          updated_at: data.updated_at || new Date().toISOString(),
        })
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to fetch user profile')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshUser()
  }, [refreshUser])

  return (
    <UserContext.Provider value={{ user, loading: false, error, refreshUser }}>
      {children}
    </UserContext.Provider>
  )
}
