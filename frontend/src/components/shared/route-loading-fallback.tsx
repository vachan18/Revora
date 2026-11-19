import React from 'react'
import { LoadingState } from './loading-state'

export const RouteLoadingFallback: React.FC = () => {
  return (
    <div
      data-testid="route-loading-fallback"
      className="w-full min-h-[60vh] flex flex-col justify-center animate-fade-in"
    >
      <LoadingState variant="page" />
    </div>
  )
}
