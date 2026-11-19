import { createContext } from 'react'
import type { User } from '@/types'

export interface UserContextValue {
  user: User
  loading: boolean
  error: string | null
  refreshUser: () => Promise<void>
}

export const defaultUser: User = {
  id: 'guest',
  github_id: 0,
  username: 'developer',
  email: 'developer@revora.ai',
  avatar_url: 'https://github.com/github.png',
  display_name: 'Revora Engineer',
  role: 'member',
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
}

export const UserContext = createContext<UserContextValue>({
  user: defaultUser,
  loading: false,
  error: null,
  refreshUser: async () => {},
})
