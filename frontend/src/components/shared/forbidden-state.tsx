import React from 'react'
import { Link } from 'react-router-dom'
import { ShieldAlert, ArrowLeft, Home } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'

export interface ForbiddenStateProps {
  requiredRole?: string | string[]
  currentRole?: string
  title?: string
  description?: string
}

export const ForbiddenState: React.FC<ForbiddenStateProps> = ({
  requiredRole,
  currentRole,
  title = 'Access Restricted (403)',
  description = 'You do not have the required authorization or role permissions to view this resource.',
}) => {
  const rolesList = Array.isArray(requiredRole)
    ? requiredRole.join(', ')
    : requiredRole

  return (
    <div className="min-h-[60vh] flex items-center justify-center p-6" data-testid="forbidden-state">
      <div className="max-w-md w-full bg-surface border border-border rounded-xl p-8 text-center shadow-lg transition-all animate-in fade-in duration-300">
        <div className="w-14 h-14 mx-auto mb-5 rounded-2xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center text-rose-500">
          <ShieldAlert className="w-7 h-7" aria-hidden="true" />
        </div>

        <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20 mb-3">
          HTTP 403 Forbidden
        </div>

        <h1 className="text-xl font-bold text-ink tracking-tight mb-2">
          {title}
        </h1>

        <p className="text-sm text-ink-muted mb-6 leading-relaxed">
          {description}
        </p>

        {(rolesList || currentRole) && (
          <div className="bg-canvas border border-border/80 rounded-lg p-3.5 mb-6 text-xs text-left space-y-2">
            {rolesList && (
              <div className="flex items-center justify-between">
                <span className="text-ink-muted">Required Privileges:</span>
                <Badge variant="violet" className="capitalize text-[11px] font-mono">
                  {rolesList}
                </Badge>
              </div>
            )}
            {currentRole && (
              <div className="flex items-center justify-between">
                <span className="text-ink-muted">Your Active Role:</span>
                <Badge variant="secondary" className="capitalize text-[11px] font-mono">
                  {currentRole}
                </Badge>
              </div>
            )}
            <p className="text-[11px] text-ink-faint pt-1 border-t border-border/60">
              Your session is still valid and active. Contact an organization administrator if you need elevated access.
            </p>
          </div>
        )}

        <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
          <Button
            variant="outline"
            size="sm"
            className="w-full sm:w-auto gap-2"
            onClick={() => window.history.back()}
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Go Back</span>
          </Button>

          <Link to="/dashboard" className="w-full sm:w-auto">
            <Button
              variant="violet"
              size="sm"
              className="w-full gap-2"
            >
              <Home className="w-4 h-4" />
              <span>Dashboard</span>
            </Button>
          </Link>
        </div>
      </div>
    </div>
  )
}
