import React from 'react'
import { Outlet } from 'react-router-dom'
import { Sidebar } from './sidebar'
import { Header } from './header'
import { MobileNav } from './mobile-nav'
import { NotificationStreamProvider } from '@/context/notification-stream-context'

export const AppLayout: React.FC = () => {
  const [mobileNavOpen, setMobileNavOpen] = React.useState(false)

  return (
    // One notification stream for the whole shell (Issue #219)
    <NotificationStreamProvider>
      <div className="min-h-screen flex bg-canvas text-ink">
        <Sidebar />
        <MobileNav open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} />

        <div className="flex-1 flex flex-col min-w-0">
          <Header onOpenMobileNav={() => setMobileNavOpen(true)} />
          <main className="flex-1 p-4 md:p-8 max-w-7xl w-full mx-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </NotificationStreamProvider>
  )
}
