import React from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'

export const NotFoundPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col items-center justify-center p-6 text-center relative selection:bg-violet/25">
      <div className="absolute top-1/3 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-gradient-to-tr from-violet-soft/80 via-mint/20 to-transparent rounded-full blur-3xl pointer-events-none -z-10" />

      <div className="w-14 h-14 rounded-2xl bg-violet-deep flex items-center justify-center mb-6 shadow-[0_4px_16px_rgba(124,58,237,0.35)]">
        <Sparkles className="w-7 h-7 text-white" />
      </div>

      <h1 className="text-5xl font-extrabold tracking-tight text-ink mb-2">404</h1>
      <h2 className="text-xl font-bold text-violet-deep dark:text-violet mb-3 tracking-tight">Page Not Found</h2>
      <p className="text-sm text-ink-secondary max-w-md mb-8 leading-relaxed font-normal">
        The requested review route, diff workspace, or security report does not exist or has been relocated.
      </p>

      <Link to="/dashboard">
        <Button variant="primary" size="md" leftIcon={<ArrowLeft className="w-4 h-4" />}>
          Back to Dashboard
        </Button>
      </Link>
    </div>
  )
}
