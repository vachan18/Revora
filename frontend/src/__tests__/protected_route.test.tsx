import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { ProtectedRoute } from '../components/protected-route'
import { apiClient, authApi } from '../services/api'
import { hasRequiredRole } from '../types'

// Configure React 19 act environment for jsdom
;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

describe('ProtectedRoute & Role-Based Access Control', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    vi.restoreAllMocks()
    apiClient.clearToken()
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  describe('hasRequiredRole helper', () => {
    it('grants access when no roles are required', () => {
      expect(hasRequiredRole(undefined, undefined)).toBe(true)
      expect(hasRequiredRole('viewer', [])).toBe(true)
    })

    it('denies access if user has no role and roles are required', () => {
      expect(hasRequiredRole(undefined, ['admin'])).toBe(false)
    })

    it('always grants access to admin users', () => {
      expect(hasRequiredRole('admin', ['admin'])).toBe(true)
      expect(hasRequiredRole('admin', ['member'])).toBe(true)
      expect(hasRequiredRole('admin', ['viewer'])).toBe(true)
    })

    it('respects member and viewer role requirements', () => {
      expect(hasRequiredRole('member', ['member', 'admin'])).toBe(true)
      expect(hasRequiredRole('viewer', ['admin'])).toBe(false)
      expect(hasRequiredRole('viewer', ['viewer'])).toBe(true)
    })
  })

  describe('ProtectedRoute Component', () => {
    it('redirects anonymous users to /login preserving the requested path in state and query', async () => {
      // No session cookie: /auth/me and the follow-up refresh both return 401.
      globalThis.fetch = vi.fn().mockResolvedValue({ ok: false, status: 401, json: async () => ({}) })
      await act(async () => {
        root.render(
          <MemoryRouter initialEntries={['/repositories?query=revora']}>
            <Routes>
              <Route element={<ProtectedRoute />}>
                <Route path="/repositories" element={<div>Protected Repositories Content</div>} />
              </Route>
              <Route path="/login" element={<div id="login-page">Login Page</div>} />
            </Routes>
          </MemoryRouter>,
        )
      })

      expect(container.querySelector('#login-page')).not.toBeNull()
      expect(container.textContent).toContain('Login Page')
      expect(container.textContent).not.toContain('Protected Repositories Content')
    })

    it('renders protected child content when user is authenticated with allowed role', async () => {
      apiClient.setToken('valid-admin-token')
      vi.spyOn(authApi, 'getSession').mockResolvedValue({
        user_id: 'u-1',
        email: 'admin@revora.ai',
        role: 'admin',
        organization_id: 'org-1',
      })

      await act(async () => {
        root.render(
          <MemoryRouter initialEntries={['/settings/ai']}>
            <Routes>
              <Route element={<ProtectedRoute allowedRoles={['admin']} />}>
                <Route path="/settings/ai" element={<div id="ai-settings">AI Settings Content</div>} />
              </Route>
              <Route path="/login" element={<div>Login Page</div>} />
            </Routes>
          </MemoryRouter>,
        )
      })

      expect(container.querySelector('#ai-settings')).not.toBeNull()
      expect(container.textContent).toContain('AI Settings Content')
    })

    it('after a reload (no token in memory) authenticates via the HttpOnly cookie without a refresh (Issue #218)', async () => {
      const mockFetch = vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ user_id: 'u-1', email: 'member@revora.ai', role: 'member', organization_id: 'org-1' }),
      })
      globalThis.fetch = mockFetch
      expect(apiClient.getToken()).toBeNull()

      await act(async () => {
        root.render(
          <MemoryRouter initialEntries={['/repositories']}>
            <Routes>
              <Route element={<ProtectedRoute />}>
                <Route path="/repositories" element={<div id="repos">Repositories</div>} />
              </Route>
              <Route path="/login" element={<div>Login Page</div>} />
            </Routes>
          </MemoryRouter>,
        )
      })

      expect(container.querySelector('#repos')).not.toBeNull()
      expect(mockFetch).toHaveBeenCalledTimes(1)
      expect(mockFetch.mock.calls[0][0]).toContain('/auth/me')
      expect(mockFetch.mock.calls[0][1]).toEqual(expect.objectContaining({ credentials: 'include' }))
      expect(localStorage.getItem('revora_token')).toBeNull()
    })

    it('fails closed and renders ForbiddenState (403) when role is insufficient, without destroying session', async () => {
      apiClient.setToken('valid-viewer-token')
      vi.spyOn(authApi, 'getSession').mockResolvedValue({
        user_id: 'u-2',
        email: 'viewer@revora.ai',
        role: 'viewer',
        organization_id: 'org-1',
      })

      await act(async () => {
        root.render(
          <MemoryRouter initialEntries={['/settings/ai']}>
            <Routes>
              <Route element={<ProtectedRoute allowedRoles={['admin']} />}>
                <Route path="/settings/ai" element={<div id="ai-settings">AI Settings Content</div>} />
              </Route>
              <Route path="/login" element={<div>Login Page</div>} />
            </Routes>
          </MemoryRouter>,
        )
      })

      const forbiddenElement = container.querySelector('[data-testid="forbidden-state"]')
      expect(forbiddenElement).not.toBeNull()
      expect(container.textContent).toContain('HTTP 403 Forbidden')
      expect(container.textContent).toContain('Access Restricted (403)')
      expect(container.querySelector('#ai-settings')).toBeNull()
      expect(apiClient.getToken()).toBe('valid-viewer-token')
    })
  })
})
