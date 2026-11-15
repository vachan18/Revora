import { createContext } from 'react'

export interface TelemetryState {
  criticalCount: number
  highCount: number
  totalFindings: number
  totalReviews: number
  activeRepositories: number
  averageDurationMs: number
  isLoading: boolean
  refreshTelemetry: () => Promise<void>
}

export const TelemetryContext = createContext<TelemetryState>({
  criticalCount: 0,
  highCount: 0,
  totalFindings: 0,
  totalReviews: 0,
  activeRepositories: 0,
  averageDurationMs: 0,
  isLoading: false,
  refreshTelemetry: async () => {},
})
