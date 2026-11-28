/**
 * UserProvider: real signed-in user, explicit loading / signed-out / error states (Issue #228).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { UserProvider } from '../context/user-context'
import { parseUser, type UserContextValue } from '../context/user-context-def'
import { useUser } from '../hooks/useUser'
import { ApiClientError, userApi } from '../services/api'
import type { User } from '../types'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

const admin: User = {
  id: 'user-admin',
  email: 'ada@acme.dev',
  full_name: 'Ada Admin',
  role: 'admin',
  is_active: true,
  organization_id: 'org-1',
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-01T00:00:00Z',
  onboarding_completed: true,
  onboarding_step: 0,
  github_login: null,
  github_login_verified: false,
}
const member: User = { ...admin, id: 'user-member', email: 'max@acme.dev', full_name: 'Max Member', role: 'member' }

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

let container: HTMLDivElement
let root: Root
let ctx: UserContextValue

const Probe: React.FC = () => {
  const value = useUser()
  React.useEffect(() => {
    ctx = value
  })
  return null
}

async function renderProvider() {
  await act(async () => {
    root.render(
      <UserProvider>
        <Probe />
      </UserProvider>,
    )
  })
}

beforeEach(() => {
  container = document.createElement('div')
  document.body.appendChild(container)
  root = createRoot(container)
})

afterEach(async () => {
  await act(async () => root.unmount())
  container.remove()
  vi.restoreAllMocks()
})

describe('UserProvider', () => {
  it('starts loading with no user, then exposes the real /users/me profile unchanged', async () => {
    const pending = deferred<User>()
    vi.spyOn(userApi, 'getMe').mockReturnValue(pending.promise)

    await renderProvider()
    expect(ctx.user).toBeNull()
    expect(ctx.status).toBe('loading')
    expect(ctx.loading).toBe(true)

    await act(async () => pending.resolve(admin))
    expect(ctx.status).toBe('authenticated')
    expect(ctx.loading).toBe(false)
    expect(ctx.user).toEqual(admin)
  })

  it('treats a 401 as signed out: no user, no error, no placeholder identity', async () => {
    vi.spyOn(userApi, 'getMe').mockRejectedValue(new ApiClientError('Not authenticated', 401))

    await renderProvider()
    expect(ctx.status).toBe('unauthenticated')
    expect(ctx.user).toBeNull()
    expect(ctx.error).toBeNull()
  })

  it('refreshUser after sign-in replaces the signed-out state with the real user', async () => {
    const getMe = vi.spyOn(userApi, 'getMe').mockRejectedValueOnce(new ApiClientError('Not authenticated', 401))
    await renderProvider()
    expect(ctx.status).toBe('unauthenticated')

    getMe.mockResolvedValueOnce(admin)
    let returned: User | null = null
    await act(async () => {
      returned = await ctx.refreshUser()
    })
    expect(returned).toEqual(admin)
    expect(ctx.status).toBe('authenticated')
    expect(ctx.user?.role).toBe('admin')
  })

  it('reports a non-401 failure as an error state and recovers on retry', async () => {
    const getMe = vi.spyOn(userApi, 'getMe').mockRejectedValueOnce(new ApiClientError('Service unavailable', 503))
    await renderProvider()
    expect(ctx.status).toBe('error')
    expect(ctx.error).toBe('Service unavailable')
    expect(ctx.user).toBeNull()

    getMe.mockResolvedValueOnce(member)
    await act(async () => {
      await ctx.refreshUser()
    })
    expect(ctx.status).toBe('authenticated')
    expect(ctx.error).toBeNull()
    expect(ctx.user).toEqual(member)
  })

  it('reports a network failure as an error state', async () => {
    vi.spyOn(userApi, 'getMe').mockRejectedValue(new TypeError('Failed to fetch'))
    await renderProvider()
    expect(ctx.status).toBe('error')
    expect(ctx.error).toBe('Failed to fetch')
    expect(ctx.user).toBeNull()
  })

  it('rejects a malformed profile instead of defaulting it to a member', async () => {
    vi.spyOn(userApi, 'getMe').mockResolvedValue({ ...admin, role: undefined } as unknown as User)
    await renderProvider()
    expect(ctx.status).toBe('error')
    expect(ctx.user).toBeNull()
  })

  it('clearUser (logout) drops the user', async () => {
    vi.spyOn(userApi, 'getMe').mockResolvedValue(admin)
    await renderProvider()
    expect(ctx.user).toEqual(admin)

    await act(async () => ctx.clearUser())
    expect(ctx.user).toBeNull()
    expect(ctx.status).toBe('unauthenticated')
  })

  it('clears the user when the API client reports an unrecoverable 401', async () => {
    vi.spyOn(userApi, 'getMe').mockResolvedValue(admin)
    await renderProvider()
    expect(ctx.user).toEqual(admin)

    await act(async () => {
      window.dispatchEvent(new CustomEvent('revora:unauthorized'))
    })
    expect(ctx.user).toBeNull()
    expect(ctx.status).toBe('unauthenticated')
  })

  it('ignores a profile response that arrives after logout', async () => {
    const getMe = vi.spyOn(userApi, 'getMe').mockRejectedValueOnce(new ApiClientError('Not authenticated', 401))
    await renderProvider()

    const slow = deferred<User>()
    getMe.mockReturnValueOnce(slow.promise)
    let inFlight!: Promise<User | null>
    await act(async () => {
      inFlight = ctx.refreshUser()
    })
    await act(async () => ctx.clearUser())
    await act(async () => {
      slow.resolve(admin)
      await inFlight
    })

    expect(ctx.user).toBeNull()
    expect(ctx.status).toBe('unauthenticated')
  })

  it('never shows the previous user after a different user signs in in the same tab', async () => {
    const getMe = vi.spyOn(userApi, 'getMe').mockResolvedValueOnce(admin)
    await renderProvider()
    expect(ctx.user?.full_name).toBe('Ada Admin')

    await act(async () => ctx.clearUser())
    expect(ctx.user).toBeNull()

    getMe.mockResolvedValueOnce(member)
    await act(async () => {
      await ctx.refreshUser()
    })
    expect(ctx.user?.full_name).toBe('Max Member')
    expect(ctx.user?.role).toBe('member')
  })
})

describe('parseUser', () => {
  it('keeps real values and does not invent missing ones', () => {
    const parsed = parseUser({ id: 'u1', email: 'a@b.dev', role: 'viewer' })
    expect(parsed.full_name).toBeNull()
    expect(parsed.email).toBe('a@b.dev')
    expect(parsed.role).toBe('viewer')
  })

  it.each([null, {}, { id: 'u1' }, { id: 'u1', email: 'a@b.dev', role: 'owner' }])(
    'rejects an incomplete or invalid payload: %j',
    (payload) => {
      expect(() => parseUser(payload)).toThrow()
    },
  )
})
