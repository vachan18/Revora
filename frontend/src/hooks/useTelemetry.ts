import { useContext } from 'react'
import { TelemetryContext } from '@/context/telemetry-context-def'
import type { TelemetryState } from '@/context/telemetry-context-def'

export const useTelemetry = (): TelemetryState => {
  const context = useContext(TelemetryContext)
  if (!context) {
    throw new Error('useTelemetry must be used within a TelemetryProvider')
  }
  return context
}

export type { TelemetryState }
