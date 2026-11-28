import { createContext } from 'react'
import { isUserRole, type User } from '@/types'

/**
 * - `loading`: the profile is being fetched and the role is not known yet.
 * - `authenticated`: `user` holds the real signed-in user from `/users/me`.
 * - `unauthenticated`: there is no session (signed out, logged out, or expired).
 * - `error`: `/users/me` failed for a reason other than 401 (network, 5xx, malformed payload).
 */
export type UserStatus = 'loading' | 'authenticated' | 'unauthenticated' | 'error'

export interface UserContextValue {
  user: User | null
  status: UserStatus
  loading: boolean
  error: string | null
  /** Fetch the profile again; resolves to the user, or null when there is none. */
  refreshUser: () => Promise<User | null>
  /** Forget the current user (logout / session expiry). */
  clearUser: () => void
}

/** Validate the `/users/me` payload. Missing fields are an error, never filled with fake values. */
export function parseUser(data: unknown): User {
  const raw = (data ?? {}) as Record<string, unknown>
  if (typeof raw.id !== 'string' || !raw.id || typeof raw.email !== 'string' || !raw.email) {
    throw new Error('The user profile response is missing required fields.')
  }
  if (!isUserRole(raw.role)) {
    throw new Error('The user profile response has an unknown role.')
  }
  return {
    id: raw.id,
    email: raw.email,
    full_name: typeof raw.full_name === 'string' ? raw.full_name : null,
    role: raw.role,
    is_active: raw.is_active !== false,
    organization_id: typeof raw.organization_id === 'string' ? raw.organization_id : null,
    created_at: typeof raw.created_at === 'string' ? raw.created_at : '',
    updated_at: typeof raw.updated_at === 'string' ? raw.updated_at : '',
    // A backend without onboarding fields must never trap users in the onboarding flow (Issue #145).
    onboarding_completed: raw.onboarding_completed !== false,
    onboarding_step:
      typeof raw.onboarding_step === 'number' && Number.isInteger(raw.onboarding_step) && raw.onboarding_step >= 0
        ? raw.onboarding_step
        : 0,
    github_login: typeof raw.github_login === 'string' && raw.github_login ? raw.github_login : null,
    github_login_verified: raw.github_login_verified === true,
  }
}

export const UserContext = createContext<UserContextValue>({
  user: null,
  status: 'unauthenticated',
  loading: false,
  error: null,
  refreshUser: async () => null,
  clearUser: () => {},
})
