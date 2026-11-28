/* oxlint-disable react/only-export-components */
import React from 'react'
import { createBrowserRouter, Navigate } from 'react-router-dom'
import { AppLayout } from '@/components/layout'
import { ProtectedRoute } from '@/components/protected-route'
import { OnboardingGate } from '@/components/onboarding-gate'
import { ChunkErrorBoundary } from '@/components/shared/chunk-error-boundary'
import { RouteLoadingFallback } from '@/components/shared/route-loading-fallback'

// Route-level code-splitting: Lazy-load page components into independent chunks
const AuthPage = React.lazy(() => import('@/pages/auth').then(m => ({ default: m.AuthPage })))
const DashboardPage = React.lazy(() => import('@/pages/dashboard').then(m => ({ default: m.DashboardPage })))
const RepositoriesPage = React.lazy(() => import('@/pages/repositories').then(m => ({ default: m.RepositoriesPage })))
const PullRequestsPage = React.lazy(() => import('@/pages/pull-requests').then(m => ({ default: m.PullRequestsPage })))
const PRDetailPage = React.lazy(() => import('@/pages/pr-detail').then(m => ({ default: m.PRDetailPage })))
const SecurityPage = React.lazy(() => import('@/pages/security').then(m => ({ default: m.SecurityPage })))
const AnalyticsPage = React.lazy(() => import('@/pages/analytics').then(m => ({ default: m.AnalyticsPage })))
const AIUsagePage = React.lazy(() => import('@/pages/ai-usage').then(m => ({ default: m.AIUsagePage })))
const AISettingsPage = React.lazy(() => import('@/pages/ai-settings').then(m => ({ default: m.AISettingsPage })))
const ReviewsPage = React.lazy(() => import('@/pages/reviews').then(m => ({ default: m.ReviewsPage })))
const NotificationsPage = React.lazy(() => import('@/pages/notifications').then(m => ({ default: m.NotificationsPage })))
const SettingsPage = React.lazy(() => import('@/pages/settings').then(m => ({ default: m.SettingsPage })))
const AdminOnboardingWizard = React.lazy(() =>
  import('@/pages/onboarding/admin-wizard').then(m => ({ default: m.AdminOnboardingWizard })),
)
const MemberWelcome = React.lazy(() => import('@/pages/onboarding/member-welcome').then(m => ({ default: m.MemberWelcome })))
const NotFoundPage = React.lazy(() => import('@/pages/not-found').then(m => ({ default: m.NotFoundPage })))

const withLazy = (Component: React.LazyExoticComponent<React.ComponentType<any>>) => (
  <ChunkErrorBoundary>
    <React.Suspense fallback={<RouteLoadingFallback />}>
      <Component />
    </React.Suspense>
  </ChunkErrorBoundary>
)

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Navigate to="/dashboard" replace />,
  },
  {
    path: '/auth',
    element: withLazy(AuthPage),
  },
  {
    path: '/login',
    element: withLazy(AuthPage),
  },
  // Onboarding (Issue #145): full-screen, outside the app shell. Admins set up the workspace;
  // members and viewers get the welcome tour. Both stay reachable after completion from the checklist.
  {
    element: <ProtectedRoute allowedRoles={['admin']} />,
    children: [{ path: '/onboarding', element: withLazy(AdminOnboardingWizard) }],
  },
  {
    element: <ProtectedRoute />,
    children: [{ path: '/welcome', element: withLazy(MemberWelcome) }],
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: (
          <OnboardingGate>
            <AppLayout />
          </OnboardingGate>
        ),
        children: [
          {
            path: '/dashboard',
            element: withLazy(DashboardPage),
          },
          {
            path: '/repositories',
            element: withLazy(RepositoriesPage),
          },
          {
            path: '/pull-requests',
            element: withLazy(PullRequestsPage),
          },
          {
            path: '/pull-requests/:id',
            element: withLazy(PRDetailPage),
          },
          {
            path: '/security',
            element: withLazy(SecurityPage),
          },
          {
            path: '/analytics',
            element: withLazy(AnalyticsPage),
          },
          {
            path: '/reviews',
            element: withLazy(ReviewsPage),
          },
          {
            path: '/notifications',
            element: withLazy(NotificationsPage),
          },
          // Role-restricted: Member & Admin can access general settings; Viewers are restricted
          {
            element: <ProtectedRoute allowedRoles={['admin', 'member']} />,
            children: [
              {
                path: '/settings',
                element: withLazy(SettingsPage),
              },
            ],
          },
          // Role-restricted: Only Admins can access AI Provider settings, API keys and AI spend
          {
            element: <ProtectedRoute allowedRoles={['admin']} />,
            children: [
              {
                path: '/settings/ai',
                element: withLazy(AISettingsPage),
              },
              {
                path: '/ai-usage',
                element: withLazy(AIUsagePage),
              },
            ],
          },
        ],
      },
    ],
  },
  {
    path: '*',
    element: withLazy(NotFoundPage),
  },
])
