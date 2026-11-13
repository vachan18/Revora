import React from 'react'
import {
  Cpu,
  Key,
  CheckCircle2,
  Sparkles,
  Sliders,
  Shield,
  HelpCircle,
} from 'lucide-react'
import { PageHeader } from '@/components/shared/page-header'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { fixtureAIProviders } from '@/fixtures'

export const AISettingsPage: React.FC = () => {
  const [selectedProvider, setSelectedProvider] = React.useState('gemini')
  const [apiKey, setApiKey] = React.useState('••••••••••••••••••••••••••••••••')
  const [temperature, setTemperature] = React.useState('0.2')
  const [selectedModel, setSelectedModel] = React.useState('gemini-2.5-pro')
  const [saved, setSaved] = React.useState(false)

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault()
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  const modelOptions = [
    { value: 'gemini-2.5-pro', label: 'Gemini 2.5 Pro (Recommended for Complex Audits)' },
    { value: 'gemini-2.5-flash', label: 'Gemini 2.5 Flash (Ultra-fast Gate)' },
    { value: 'claude-3-7-sonnet', label: 'Claude 3.7 Sonnet (Advanced Reasoning)' },
    { value: 'gpt-4o', label: 'GPT-4o (General Purpose)' },
  ]

  return (
    <div className="space-y-6 animate-in fade-in duration-200 max-w-4xl">
      <PageHeader
        title="AI Review Engine Configuration"
        description="Select AI models, manage API credentials, and tune prompt temperatures and analysis parameters."
      />

      <form onSubmit={handleSave} className="space-y-6">
        {/* Model Selection Card */}
        <Card className="p-6 border-border/80 bg-surface/90 space-y-6">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <Cpu className="w-4 h-4 text-purple-highlight" />
              <span>Provider & Model Architecture</span>
            </CardTitle>
            <CardDescription>
              Choose which underlying LLM powers the REVORA review pipeline.
            </CardDescription>
          </CardHeader>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {fixtureAIProviders.map((prov) => {
              const isSelected = selectedProvider === prov.slug
              return (
                <button
                  type="button"
                  key={prov.id}
                  onClick={() => setSelectedProvider(prov.slug)}
                  className={`p-4 rounded-xl border text-left transition-all ${
                    isSelected
                      ? 'bg-electric-violet/15 border-electric-violet text-white shadow-[0_0_15px_rgba(139,92,246,0.25)]'
                      : 'bg-deep-navy border-border text-muted hover:text-white hover:border-border-hover'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-semibold text-sm text-white">{prov.name}</span>
                    {prov.is_active && <Badge variant="violet" size="sm">Active</Badge>}
                  </div>
                  <p className="text-xs text-muted">{prov.models.length} verified models available</p>
                </button>
              )
            })}
          </div>

          <div className="space-y-4 pt-2">
            <div>
              <label className="block text-xs font-medium text-muted mb-1.5">
                Target Model
              </label>
              <Select
                options={modelOptions}
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-muted mb-1.5 flex items-center justify-between">
                <span>API Secret Key</span>
                <span className="text-[11px] text-purple-highlight">Encrypted in Vault</span>
              </label>
              <Input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                leftIcon={<Key className="w-4 h-4 text-muted" />}
              />
            </div>
          </div>
        </Card>

        {/* Hyperparameters Card */}
        <Card className="p-6 border-border/80 bg-surface/90 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <Sliders className="w-4 h-4 text-purple-highlight" />
              <span>Inference Parameters</span>
            </CardTitle>
            <CardDescription>
              Control creativity vs determinism for code analysis. Lower values ensure strict reproducibility.
            </CardDescription>
          </CardHeader>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-2">
            <div>
              <label className="block text-xs font-medium text-muted mb-1.5">
                Temperature ({temperature})
              </label>
              <input
                type="range"
                min="0.0"
                max="1.0"
                step="0.05"
                value={temperature}
                onChange={(e) => setTemperature(e.target.value)}
                className="w-full accent-electric-violet"
              />
              <span className="text-[11px] text-muted block mt-1">
                Recommended: 0.1 - 0.2 for precise security & bug audits.
              </span>
            </div>

            <div>
              <label className="block text-xs font-medium text-muted mb-1.5">
                Max Output Tokens
              </label>
              <Input defaultValue="8192" disabled />
            </div>
          </div>
        </Card>

        <div className="flex items-center justify-between pt-2">
          <div className="flex items-center gap-2 text-xs text-muted">
            <Shield className="w-4 h-4 text-purple-highlight" />
            <span>Zero training retention: API data is never used to train frontier models.</span>
          </div>

          <Button type="submit" variant="primary" size="md">
            {saved ? 'Saved Configuration!' : 'Save Engine Settings'}
          </Button>
        </div>
      </form>
    </div>
  )
}

