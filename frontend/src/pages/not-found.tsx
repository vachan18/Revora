import React from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'

export const NotFoundPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-midnight text-white flex flex-col items-center justify-center p-6 text-center">
      <div className="w-12 h-12 rounded-2xl bg-electric-violet flex items-center justify-center mb-6 shadow-[0_0_20px_rgba(139,92,246,0.5)]">
        <Sparkles className="w-6 h-6 text-white" />
      </div>

      <h1 className="text-4xl font-extrabold tracking-tight text-white mb-2">404</h1>
      <h2 className="text-xl font-semibold text-purple-highlight mb-4">Page Not Found</h2>
      <p className="text-sm text-muted max-w-md mb-8">
        The requested review route or resource does not exist or has been moved.
      </p>

      <Link to="/dashboard">
        <Button variant="primary" size="md" leftIcon={<ArrowLeft className="w-4 h-4" />}>
          Back to Dashboard
        </Button>
      </Link>
    </div>
  )
}

