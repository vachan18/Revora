/**
 * Shared Notification Stream Context Definition (Issue #219)
 */

import { createContext } from 'react'
import type { UseNotificationStreamReturn } from '@/hooks/useNotificationStream'

export const NotificationStreamContext = createContext<UseNotificationStreamReturn | null>(null)
