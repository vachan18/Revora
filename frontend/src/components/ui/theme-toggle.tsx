import React, { useState, useRef, useEffect } from 'react'
import { Sun, Moon, Laptop, Check } from 'lucide-react'
import { useTheme } from '@/hooks/useTheme'
import type { Theme } from '@/context/theme-context-def'

interface ThemeToggleProps {
  className?: string
  showLabel?: boolean
}

export const ThemeToggle: React.FC<ThemeToggleProps> = ({ className = '', showLabel = false }) => {
  const { theme, resolvedTheme, setTheme } = useTheme()
  const [isOpen, setIsOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setIsOpen(false)
      }
    }
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsOpen(false)
    }

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleKeyDown)
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [isOpen])

  const options: { value: Theme; label: string; icon: React.ReactNode }[] = [
    { value: 'light', label: 'Light', icon: <Sun className="w-4 h-4 text-amber-500" /> },
    { value: 'dark', label: 'Dark', icon: <Moon className="w-4 h-4 text-violet" /> },
    { value: 'system', label: 'System', icon: <Laptop className="w-4 h-4 text-ink-secondary" /> },
  ]

  const currentIcon =
    theme === 'system' ? (
      <Laptop className="w-4 h-4 text-ink-secondary" />
    ) : resolvedTheme === 'dark' ? (
      <Moon className="w-4 h-4 text-violet" />
    ) : (
      <Sun className="w-4 h-4 text-amber-500" />
    )

  return (
    <div className={`relative inline-block ${className}`} ref={menuRef}>
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="flex items-center gap-2 p-2 rounded-full text-ink-secondary hover:text-ink hover:bg-violet-soft border border-transparent hover:border-border transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-violet-deep"
        aria-label={`Theme switcher: currently ${theme} mode`}
        aria-expanded={isOpen}
        aria-haspopup="menu"
        title={`Theme: ${theme.charAt(0).toUpperCase() + theme.slice(1)}`}
      >
        {currentIcon}
        {showLabel && (
          <span className="text-xs font-semibold capitalize text-ink">
            {theme}
          </span>
        )}
      </button>

      {isOpen && (
        <div
          role="menu"
          aria-label="Theme selection"
          className="absolute right-0 mt-2 w-36 rounded-[9px] bg-surface border border-border shadow-elevated py-1.5 z-50 animate-in fade-in zoom-in-95 duration-100"
        >
          <div className="px-3 py-1 text-[10px] font-bold tracking-wider uppercase text-ink-secondary border-b border-border/60 mb-1">
            Appearance
          </div>
          {options.map((opt) => {
            const isSelected = theme === opt.value
            return (
              <button
                key={opt.value}
                type="button"
                role="menuitem"
                onClick={() => {
                  setTheme(opt.value)
                  setIsOpen(false)
                }}
                className={`w-full flex items-center justify-between px-3 py-1.5 text-xs text-left cursor-pointer transition-colors ${
                  isSelected
                    ? 'bg-violet-soft text-violet-deep dark:text-primary font-semibold'
                    : 'text-ink hover:bg-surface-hover'
                }`}
              >
                <span className="flex items-center gap-2">
                  {opt.icon}
                  <span>{opt.label}</span>
                </span>
                {isSelected && <Check className="w-3.5 h-3.5 text-violet-deep dark:text-primary" />}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
