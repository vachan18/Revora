import React, { useState, useEffect, useCallback } from 'react'
import { dashboardApi } from '@/services/api'
import { TelemetryContext } from './telemetry-context-def'

export const TelemetryProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [criticalCount, setCriticalCount] = useState<number>(0)
  const [highCount, setHighCount] = useState<number>(0)
  const [totalFindings, setTotalFindings] = useState<number>(0)
  const [totalReviews, setTotalReviews] = useState<number>(0)
  const [activeRepositories, setActiveRepositories] = useState<number>(0)
  const [averageDurationMs, setAverageDurationMs] = useState<number>(0)
  const [isLoading, setIsLoading] = useState<boolean>(true)

  const refreshTelemetry = useCallback(async () => {
    setIsLoading(true)
    try {
      const data: any = await dashboardApi.getMetrics()
      if (data) {
        setCriticalCount(data.severities?.critical ?? 0)
        setHighCount(data.severities?.high ?? 0)
        setTotalFindings(data.total_findings ?? 0)
        setTotalReviews(data.total_reviews ?? 0)
        setActiveRepositories(data.active_repositories ?? 0)
        setAverageDurationMs(data.average_review_duration_ms ?? 0)
      }
    } catch {
      // Keep defaults on failure without breaking UI
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshTelemetry()
  }, [refreshTelemetry])

  return (
    <TelemetryContext.Provider
      value={{
        criticalCount,
        highCount,
        totalFindings,
        totalReviews,
        activeRepositories,
        averageDurationMs,
        isLoading,
        refreshTelemetry,
      }}
    >
      {children}
    </TelemetryContext.Provider>
  )
}
