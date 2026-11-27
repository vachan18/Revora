/**
 * Shared Notification Stream Provider (Issue #219)
 *
 * Owns the single SSE connection, unread-count fetch and toast handler for the app shell.
 * Header, sidebar and mobile nav read from this instead of each opening their own stream:
 * three streams per page exhausted the browser's per-host HTTP/1.1 connection pool across
 * two tabs and tripled every toast.
 */

import React from 'react'
import { useNotificationStream } from '@/hooks/useNotificationStream'
import { NotificationStreamContext } from './notification-stream-context-def'

export const NotificationStreamProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const stream = useNotificationStream()
  return <NotificationStreamContext.Provider value={stream}>{children}</NotificationStreamContext.Provider>
}
