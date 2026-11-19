import React, { Component, type ErrorInfo, type ReactNode } from 'react'
import { RotateCw, AlertTriangle } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface Props {
  children: ReactNode
  fallback?: ReactNode
}

interface State {
  hasError: boolean
  isChunkError: boolean
  error: Error | null
}

export class ChunkErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = {
      hasError: false,
      isChunkError: false,
      error: null,
    }
  }

  static getDerivedStateFromError(error: Error): State {
    const message = error?.message || ''
    const isChunkError =
      message.includes('Loading chunk') ||
      message.includes('Failed to fetch dynamically imported module') ||
      message.includes('importing a module script failed') ||
      error.name === 'ChunkLoadError'

    return {
      hasError: true,
      isChunkError,
      error,
    }
  }

  override componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error('ChunkErrorBoundary captured render error:', error, errorInfo)
  }

  private handleRetry = () => {
    // Attempt to reload current page or window to fetch fresh asset chunks
    if (typeof window !== 'undefined') {
      window.location.reload()
    }
  }

  override render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback
      }

      return (
        <div
          data-testid="chunk-error-container"
          className="min-h-[50vh] flex flex-col items-center justify-center p-6 text-center"
        >
          <div className="w-14 h-14 rounded-2xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-500 mb-4 shadow-xs">
            <AlertTriangle className="w-7 h-7" />
          </div>
          <h2 className="text-lg font-bold text-ink mb-2">
            {this.state.isChunkError
              ? 'Application Update Available'
              : 'Failed to Load Module'}
          </h2>
          <p className="text-sm text-ink-secondary max-w-md mb-6 leading-relaxed">
            {this.state.isChunkError
              ? 'A newer version of Revora has been deployed or network connectivity was temporarily interrupted. Please reload to load the latest bundle.'
              : this.state.error?.message || 'An unexpected error occurred while loading this page.'}
          </p>
          <Button
            onClick={this.handleRetry}
            variant="primary"
            size="md"
            className="flex items-center gap-2"
          >
            <RotateCw className="w-4 h-4" />
            Reload Page
          </Button>
        </div>
      )
    }

    return this.props.children
  }
}
