import type { User } from '@/types'

export const ADMIN_ONBOARDING_PATH = '/onboarding'
export const MEMBER_ONBOARDING_PATH = '/welcome'

/** GitHub usernames: 1-39 letters, digits or single hyphens, not starting or ending with a hyphen. */
export const GITHUB_LOGIN_PATTERN = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/

/** Where an unfinished user belongs: admins get the setup wizard, members and viewers the welcome tour. */
export function getOnboardingPath(user: Pick<User, 'role' | 'onboarding_completed'>): string | null {
  if (user.onboarding_completed) return null
  return user.role === 'admin' ? ADMIN_ONBOARDING_PATH : MEMBER_ONBOARDING_PATH
}

/** After sign-in: onboarding first when it is unfinished, otherwise the page the user asked for. */
export function getPostAuthDestination(user: User | null, requested: string): string {
  return (user && getOnboardingPath(user)) || requested
}

/** Read a 1-based `?step=` deep link (as used by the dashboard checklist) as a 0-based index. */
export function readStepParam(value: string | null, totalSteps: number): number | null {
  if (!value || !/^\d+$/.test(value)) return null
  const step = Number(value) - 1
  return step >= 0 && step < totalSteps ? step : null
}
