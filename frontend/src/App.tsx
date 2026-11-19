import React from 'react'
import { RouterProvider } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import { router } from './router'
import { UserProvider } from './context/user-context'
import { ThemeProvider } from './context/theme-context'
import { TelemetryProvider } from './context/telemetry-context'
import { ToastProvider } from './context/toast-context'
import { ToastContainer } from './components/ui/toast'
import { useTheme } from './hooks/useTheme'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,
      retry: 1,
    },
  },
})

const ThemedToaster: React.FC = () => {
  const { resolvedTheme } = useTheme()
  return (
    <Toaster
      theme={resolvedTheme}
      position="bottom-right"
      toastOptions={{
        className: 'font-sans',
        style: {
          background: 'var(--color-surface)',
          borderColor: 'var(--color-border)',
          color: 'var(--color-ink)',
          boxShadow: 'var(--shadow-card)',
          borderRadius: '12px',
        },
      }}
    />
  )
}

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <UserProvider>
          <TelemetryProvider>
            <ToastProvider>
              <RouterProvider router={router} />
              <ToastContainer />
              <ThemedToaster />
            </ToastProvider>
          </TelemetryProvider>
        </UserProvider>
      </ThemeProvider>
    </QueryClientProvider>
  )
}

export default App
