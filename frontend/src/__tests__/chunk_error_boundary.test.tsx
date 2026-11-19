import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { ChunkErrorBoundary } from '../components/shared/chunk-error-boundary'
import { RouteLoadingFallback } from '../components/shared/route-loading-fallback'

;(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true

const ThrowError: React.FC<{ error: Error }> = ({ error }) => {
  throw error
}

describe('ChunkErrorBoundary & RouteLoadingFallback', () => {
  let container: HTMLDivElement
  let root: Root
  const originalConsoleError = console.error

  beforeEach(() => {
    console.error = vi.fn()
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    console.error = originalConsoleError
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('renders children normally when there is no error', async () => {
    await act(async () => {
      root.render(
        <ChunkErrorBoundary>
          <div data-testid="child-content">Child Content</div>
        </ChunkErrorBoundary>
      )
    })

    const child = container.querySelector('[data-testid="child-content"]')
    expect(child).not.toBeNull()
    expect(child?.textContent).toBe('Child Content')
  })

  it('catches ChunkLoadError and displays update/reload guidance', async () => {
    const chunkError = new Error('Loading chunk 123 failed: NetworkError')
    chunkError.name = 'ChunkLoadError'

    await act(async () => {
      root.render(
        <ChunkErrorBoundary>
          <ThrowError error={chunkError} />
        </ChunkErrorBoundary>
      )
    })

    const errorContainer = container.querySelector('[data-testid="chunk-error-container"]')
    expect(errorContainer).not.toBeNull()
    expect(container.textContent).toContain('Application Update Available')
    expect(container.textContent).toContain('A newer version of Revora has been deployed')

    const reloadBtn = container.querySelector('button')
    expect(reloadBtn).not.toBeNull()
    expect(reloadBtn?.textContent).toContain('Reload Page')
  })

  it('catches dynamic import module fetch error and classifies as chunk error', async () => {
    const importError = new TypeError(
      'Failed to fetch dynamically imported module: https://example.com/assets/page.js'
    )

    await act(async () => {
      root.render(
        <ChunkErrorBoundary>
          <ThrowError error={importError} />
        </ChunkErrorBoundary>
      )
    })

    expect(container.textContent).toContain('Application Update Available')
  })

  it('catches non-chunk error and displays generic module failure', async () => {
    const runtimeError = new Error('Unexpected render failure')

    await act(async () => {
      root.render(
        <ChunkErrorBoundary>
          <ThrowError error={runtimeError} />
        </ChunkErrorBoundary>
      )
    })

    expect(container.textContent).toContain('Failed to Load Module')
    expect(container.textContent).toContain('Unexpected render failure')
  })

  it('renders custom fallback if provided to ChunkErrorBoundary', async () => {
    const runtimeError = new Error('Custom fail')

    await act(async () => {
      root.render(
        <ChunkErrorBoundary fallback={<div data-testid="custom-fallback">Custom Fallback</div>}>
          <ThrowError error={runtimeError} />
        </ChunkErrorBoundary>
      )
    })

    const custom = container.querySelector('[data-testid="custom-fallback"]')
    expect(custom).not.toBeNull()
    expect(custom?.textContent).toBe('Custom Fallback')
  })

  it('triggers window.location.reload when Reload Page is clicked', async () => {
    const reloadMock = vi.fn()
    const originalLocation = window.location

    // Mock window.location.reload
    Object.defineProperty(window, 'location', {
      configurable: true,
      value: { ...originalLocation, reload: reloadMock },
    })

    const chunkError = new Error('Loading chunk failed')
    await act(async () => {
      root.render(
        <ChunkErrorBoundary>
          <ThrowError error={chunkError} />
        </ChunkErrorBoundary>
      )
    })

    const reloadBtn = container.querySelector('button')
    expect(reloadBtn).not.toBeNull()

    await act(async () => {
      reloadBtn?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })

    expect(reloadMock).toHaveBeenCalledTimes(1)

    // Restore
    Object.defineProperty(window, 'location', {
      configurable: true,
      value: originalLocation,
    })
  })

  it('renders RouteLoadingFallback with accessible loading indicator', async () => {
    await act(async () => {
      root.render(<RouteLoadingFallback />)
    })

    const fallback = container.querySelector('[data-testid="route-loading-fallback"]')
    expect(fallback).not.toBeNull()
  })
})
