import React from 'react'
import { cn } from '@/lib/utils'

export interface TabsProps {
  tabs: { id: string; label: string; count?: number; icon?: React.ReactNode }[]
  activeTab: string
  onChange: (id: string) => void
  className?: string
}

export const Tabs: React.FC<TabsProps> = ({ tabs, activeTab, onChange, className }) => {
  return (
    <div className={cn('flex items-center gap-1 border-b border-border overflow-x-auto', className)}>
      {tabs.map((tab) => {
        const isActive = tab.id === activeTab
        return (
          <button
            key={tab.id}
            onClick={() => onChange(tab.id)}
            className={cn(
              'flex items-center gap-2 px-4 py-2.5 text-xs font-medium border-b-2 transition-all whitespace-nowrap rounded-t-md cursor-pointer',
              isActive
                ? 'border-violet-deep text-ink font-semibold bg-violet-soft/60'
                : 'border-transparent text-ink-secondary hover:text-ink hover:bg-violet-soft/30'
            )}
          >
            {tab.icon && <span className="shrink-0">{tab.icon}</span>}
            <span>{tab.label}</span>
            {tab.count !== undefined && (
              <span
                className={cn(
                  'rounded-full px-2 py-0.5 text-[10px] font-semibold',
                  isActive
                    ? 'bg-violet-soft text-violet-deep border border-violet/30'
                    : 'bg-canvas text-ink-secondary border border-border'
                )}
              >
                {tab.count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}
