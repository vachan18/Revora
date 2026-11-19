import React, { useEffect, useState } from 'react'
import { History, RotateCcw, Sliders, User as UserIcon, Calendar } from 'lucide-react'
import { Dialog } from '@/components/ui/dialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { formatRelativeTime } from '@/lib/utils'
import { repositoryApi } from '@/services/api'
import type { PolicyAuditHistoryItem } from '@/types'

export interface PolicyHistoryModalProps {
  repositoryId: string
  repositoryName: string
  open: boolean
  onClose: () => void
}

export const PolicyHistoryModal: React.FC<PolicyHistoryModalProps> = ({
  repositoryId,
  repositoryName,
  open,
  onClose,
}) => {
  const [history, setHistory] = useState<PolicyAuditHistoryItem[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open || !repositoryId) return

    let isMounted = true
    setIsLoading(true)
    setError(null)

    repositoryApi
      .getPolicyHistory(repositoryId, 50)
      .then((items) => {
        if (isMounted) {
          setHistory(items)
        }
      })
      .catch((err: unknown) => {
        if (isMounted) {
          setError(err instanceof Error ? err.message : 'Failed to load policy audit history')
        }
      })
      .finally(() => {
        if (isMounted) {
          setIsLoading(false)
        }
      })

    return () => {
      isMounted = false
    }
  }, [open, repositoryId])

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Policy Revision & Audit Trail"
      description={`Auditable change log and version history for ${repositoryName}.`}
      className="max-w-2xl"
    >
      <div className="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
        {isLoading ? (
          <div className="space-y-3 py-2">
            {[1, 2, 3].map((i) => (
              <div key={i} className="p-4 rounded-xl border border-border bg-canvas space-y-2">
                <Skeleton className="h-4 w-1/3" />
                <Skeleton className="h-3 w-1/2" />
              </div>
            ))}
          </div>
        ) : error ? (
          <div className="p-4 rounded-xl border border-rose-200 dark:border-rose-900/40 bg-rose-50 dark:bg-rose-950/20 text-rose-700 dark:text-rose-400 text-xs">
            {error}
          </div>
        ) : history.length === 0 ? (
          <div className="text-center py-8 text-xs text-ink-secondary">
            <History className="w-8 h-8 mx-auto mb-2 text-ink-tertiary" />
            No policy modifications recorded yet. Repository is following baseline configuration.
          </div>
        ) : (
          <div className="relative border-l-2 border-border ml-3 pl-4 space-y-4 py-2">
            {history.map((item) => {
              const isReset = item.action === 'review_policy.reset'
              return (
                <div key={item.id} className="relative group">
                  {/* Timeline bullet */}
                  <div className="absolute -left-[23px] top-1 p-1 rounded-full bg-surface border border-border text-ink-secondary group-hover:border-violet transition-colors">
                    {isReset ? (
                      <RotateCcw className="w-3 h-3 text-amber-500" />
                    ) : (
                      <Sliders className="w-3 h-3 text-violet" />
                    )}
                  </div>

                  <div className="p-3.5 rounded-xl border border-border bg-canvas hover:border-violet/30 transition-all space-y-2">
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <div className="flex items-center gap-2">
                        <Badge variant="violet" className="text-[10px] font-mono font-bold">
                          v{item.version}
                        </Badge>
                        <span className="text-xs font-bold text-ink">
                          {isReset ? 'Reset to Organization Baseline' : 'Policy Overrides Updated'}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5 text-[11px] text-ink-secondary font-mono">
                        <Calendar className="w-3 h-3" />
                        <span>{formatRelativeTime(item.created_at)}</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 text-xs text-ink-secondary">
                      <UserIcon className="w-3 h-3" />
                      <span>
                        Editor: <strong className="text-ink">{item.actor_email || item.actor_id || 'System'}</strong>
                      </span>
                    </div>

                    {/* Diff / changes details */}
                    {item.changes && Object.keys(item.changes).length > 0 && (
                      <div className="mt-2 pt-2 border-t border-border/60 space-y-1">
                        <p className="text-[10px] uppercase font-bold text-ink-secondary tracking-wider">
                          Modified Properties:
                        </p>
                        <div className="grid grid-cols-1 gap-1 text-[11px] font-mono">
                          {Object.entries(item.changes).map(([field, diff]: [string, any]) => (
                            <div
                              key={field}
                              className="px-2 py-1 rounded bg-surface border border-border/40 flex items-center justify-between text-xs"
                            >
                              <span className="text-ink font-semibold">{field}</span>
                              <span className="text-ink-secondary">
                                <span className="line-through text-rose-500 mr-1.5">
                                  {JSON.stringify(diff.old)}
                                </span>
                                →
                                <span className="text-emerald-500 ml-1.5 font-bold">
                                  {JSON.stringify(diff.new)}
                                </span>
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      <div className="flex justify-end pt-4 border-t border-border mt-4">
        <Button variant="secondary" size="sm" onClick={onClose}>
          Close
        </Button>
      </div>
    </Dialog>
  )
}
