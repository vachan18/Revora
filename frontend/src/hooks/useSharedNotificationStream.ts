/**
 * Read the app shell's single notification stream (Issue #219).
 */

import { useContext } from 'react'
import { NotificationStreamContext } from '@/context/notification-stream-context-def'
import type { UseNotificationStreamReturn } from '@/hooks/useNotificationStream'

export function useSharedNotificationStream(): UseNotificationStreamReturn {
  const context = useContext(NotificationStreamContext)
  if (!context) {
    throw new Error('useSharedNotificationStream must be used within a NotificationStreamProvider')
  }
  return context
}
