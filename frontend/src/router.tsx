import React from 'react'
import { createBrowserRouter } from 'react-router-dom'
import { AppLayout } from '@/components/layout'

import { LandingPage } from '@/pages/landing'
import { AuthPage } from '@/pages/auth'
import { DashboardPage } from '@/pages/dashboard'
import { RepositoriesPage } from '@/pages/repositories'
import { PullRequestsPage } from '@/pages/pull-requests'
import { PRDetailPage } from '@/pages/pr-detail'
import { SecurityPage } from '@/pages/security'
import { AnalyticsPage } from '@/pages/analytics'
import { AISettingsPage } from '@/pages/ai-settings'
import { ReviewsPage } from '@/pages/reviews'
import { SettingsPage } from '@/pages/settings'
import { NotFoundPage } from '@/pages/not-found'
import { ProtectedRoute } from '@/components/protected-route'

export const router = createBrowserRouter([
  {
    path: '/',
    element: <LandingPage />,
  },
  {
    path: '/auth',
    element: <AuthPage />,
  },
  {
    path: '/login',
    element: <AuthPage />,
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppLayout />,
        children: [
          {
            path: '/dashboard',
            element: <DashboardPage />,
          },
          {
            path: '/repositories',
            element: <RepositoriesPage />,
          },
          {
            path: '/pull-requests',
            element: <PullRequestsPage />,
          },
          {
            path: '/pull-requests/:id',
            element: <PRDetailPage />,
          },
          {
            path: '/security',
            element: <SecurityPage />,
          },
          {
            path: '/analytics',
            element: <AnalyticsPage />,
          },
          {
            path: '/reviews',
            element: <ReviewsPage />,
          },
          // Role-restricted: Member & Admin can access general settings; Viewers are restricted
          {
            element: <ProtectedRoute allowedRoles={['admin', 'member']} />,
            children: [
              {
                path: '/settings',
                element: <SettingsPage />,
              },
            ],
          },
          // Role-restricted: Only Admins can access AI Provider settings & API keys
          {
            element: <ProtectedRoute allowedRoles={['admin']} />,
            children: [
              {
                path: '/settings/ai',
                element: <AISettingsPage />,
              },
            ],
          },
        ],
      },
    ],
  },
  {
    path: '*',
    element: <NotFoundPage />,
  },
])
