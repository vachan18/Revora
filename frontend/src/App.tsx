import React from 'react'
import { RouterProvider } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import { router } from './router'
import { UserProvider } from './context/user-context'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,
      retry: 1,
    },
  },
})

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <UserProvider>
        <RouterProvider router={router} />
        <Toaster
          theme="light"
          position="bottom-right"
          toastOptions={{
            style: {
              background: '#FFFFFF',
              borderColor: '#E7E5EE',
              color: '#1F2023',
              boxShadow: '0 4px 16px rgba(31, 32, 35, 0.08)',
              borderRadius: '12px',
              fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
            },
          }}
        />
      </UserProvider>
    </QueryClientProvider>
  )
}

export default App
