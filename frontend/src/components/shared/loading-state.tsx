import React from 'react'
import { Skeleton } from '@/components/ui/skeleton'

export interface LoadingStateProps {
  variant?: 'page' | 'card' | 'table' | 'list'
}

export const LoadingState: React.FC<LoadingStateProps> = ({ variant = 'page' }) => {
  if (variant === 'card') {
    return (
      <div className="p-5 rounded-xl border border-border bg-surface space-y-3">
        <Skeleton className="h-4 w-1/3" />
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-3 w-3/4" />
      </div>
    )
  }

  if (variant === 'table') {
    return (
      <div className="rounded-xl border border-border bg-surface p-4 space-y-4">
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-12 w-full" />
      </div>
    )
  }

  return (
    <div className="space-y-6 p-6">
      <div className="space-y-2">
        <Skeleton className="h-7 w-48" />
        <Skeleton className="h-4 w-72" />
      </div>
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Skeleton className="h-28 rounded-xl" />
        <Skeleton className="h-28 rounded-xl" />
        <Skeleton className="h-28 rounded-xl" />
        <Skeleton className="h-28 rounded-xl" />
      </div>
      <Skeleton className="h-64 rounded-xl" />
    </div>
  )
}

