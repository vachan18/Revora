import React from 'react'
import { Outlet } from 'react-router-dom'
import { AlertTriangle } from 'lucide-react'
import { Sidebar } from './sidebar'
import { Header } from './header'
import { MobileNav } from './mobile-nav'
import { NotificationStreamProvider } from '@/context/notification-stream-context'
import { Button } from '@/components/ui/button'
import { useUser } from '@/hooks/useUser'

export const AppLayout: React.FC = () => {
  const [mobileNavOpen, setMobileNavOpen] = React.useState(false)
  const { status, error, refreshUser } = useUser()

  // The shell only renders behind an authenticated ProtectedRoute, so a profile still marked as
  // signed out is stale (e.g. fetched while on the login page). Load it once on mount (Issue #228).
  const initialStatus = React.useRef(status)
  React.useEffect(() => {
    if (initialStatus.current === 'unauthenticated') void refreshUser()
  }, [refreshUser])

  return (
    // One notification stream for the whole shell (Issue #219)
    <NotificationStreamProvider>
      <div className="min-h-screen flex bg-canvas text-ink">
        <Sidebar />
        <MobileNav open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} />

        <div className="flex-1 flex flex-col min-w-0">
          <Header onOpenMobileNav={() => setMobileNavOpen(true)} />
          {status === 'error' && (
            <div
              role="alert"
              className="mx-4 md:mx-8 mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200"
            >
              <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span className="flex-1 min-w-0">
                We couldn't load your profile{error ? `: ${error}` : '.'} Some navigation may be hidden.
              </span>
              <Button size="sm" variant="secondary" onClick={() => void refreshUser()}>
                Retry
              </Button>
            </div>
          )}
          <main className="flex-1 p-4 md:p-8 max-w-7xl w-full mx-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </NotificationStreamProvider>
  )
}
