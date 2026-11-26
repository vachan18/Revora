/**
 * Interactive Diff Viewer (Issue #57)
 * Interactive inline diff lines with line numbers, finding badges, and one-click GitHub comment threading.
 * Adapted to Mixpanel Modern SaaS aesthetic with developer-optimized dark code canvas.
 */

import React, { useState } from 'react'
import { FileCode, Sparkles, ExternalLink, AlertCircle } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { FindingLifecycleBadge } from '@/components/shared/finding-lifecycle-badge'
import { Button } from '@/components/ui/button'
import { SeverityIndicator } from '@/components/shared/severity-indicator'
import { FixProposalModal } from '@/components/shared/fix-proposal-modal'
import type { Finding } from '@/types'

interface DiffViewerProps {
  filename: string
  patch: string | null
  additions?: number
  deletions?: number
  findings?: Finding[]
  githubPrUrl?: string
  githubRepoFullName?: string
  githubPrNumber?: number
  onFixApplied?: () => void
}

interface ParsedLine {
  type: 'header' | 'add' | 'del' | 'normal'
  content: string
  oldLineNumber: number | null
  newLineNumber: number | null
}

export const DiffViewer: React.FC<DiffViewerProps> = ({
  filename,
  patch,
  additions,
  deletions,
  findings = [],
  githubPrUrl,
  githubRepoFullName,
  githubPrNumber,
  onFixApplied,
}) => {
  const [activeFinding, setActiveFinding] = useState<Finding | null>(null)
  const [isFixModalOpen, setIsFixModalOpen] = useState<boolean>(false)
  const [highlightedLine, setHighlightedLine] = useState<number | null>(null)

  // Parse unified diff patch into structured lines with line numbering
  const parsedLines = React.useMemo<ParsedLine[]>(() => {
    if (!patch) return []

    const lines = patch.split('\n')
    const result: ParsedLine[] = []
    let currentOld = 1
    let currentNew = 1

    for (const rawLine of lines) {
      if (rawLine.startsWith('@@')) {
        // Parse @@ -oldStart,oldLen +newStart,newLen @@
        const match = rawLine.match(/@@\s*-(\d+)(?:,\d+)?\s*\+(\d+)(?:,\d+)?\s*@@/)
        if (match) {
          currentOld = parseInt(match[1], 10)
          currentNew = parseInt(match[2], 10)
        }
        result.push({
          type: 'header',
          content: rawLine,
          oldLineNumber: null,
          newLineNumber: null,
        })
      } else if (rawLine.startsWith('+') && !rawLine.startsWith('+++')) {
        result.push({
          type: 'add',
          content: rawLine.slice(1),
          oldLineNumber: null,
          newLineNumber: currentNew++,
        })
      } else if (rawLine.startsWith('-') && !rawLine.startsWith('---')) {
        result.push({
          type: 'del',
          content: rawLine.slice(1),
          oldLineNumber: currentOld++,
          newLineNumber: null,
        })
      } else {
        result.push({
          type: 'normal',
          content: rawLine.startsWith(' ') ? rawLine.slice(1) : rawLine,
          oldLineNumber: currentOld++,
          newLineNumber: currentNew++,
        })
      }
    }

    return result
  }, [patch])

  // Helper to find any findings for a given line number
  const getFindingsForLine = (lineNum: number | null): Finding[] => {
    if (!lineNum) return []
    return findings.filter((f) => lineNum >= f.line_start && lineNum <= f.line_end)
  }

  const handleOpenFixModal = (finding: Finding) => {
    setActiveFinding(finding)
    setIsFixModalOpen(true)
  }

  return (
    <div className="rounded-[9px] border border-border bg-surface overflow-hidden shadow-xs space-y-0">
      {/* Diff Header Bar */}
      <div className="p-3.5 sm:px-5 bg-canvas border-b border-border flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2.5">
          <div className="p-1.5 rounded-[4px] bg-white/5 border border-border text-primary">
            <FileCode className="w-4 h-4 shrink-0" />
          </div>
          <span className="text-xs font-mono font-bold text-ink">{filename}</span>
          {(additions !== undefined || deletions !== undefined) && (
            <span className="text-[11px] font-mono text-ink-secondary flex items-center gap-1.5">
              <span className="text-emerald-500 font-semibold">+{additions ?? 0}</span>
              <span className="text-rose-500 font-semibold">-{deletions ?? 0}</span>
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 text-xs">
          {findings.length > 0 && (
            <Badge variant="error" size="sm">
              {findings.length} inline {findings.length === 1 ? 'finding' : 'findings'}
            </Badge>
          )}
          <Badge variant="secondary">Unified Diff</Badge>
        </div>
      </div>

      {/* Diff Lines Table (Linear Dark developer surface) */}
      <div className="overflow-x-auto font-mono text-xs p-3 bg-neutral divide-y divide-white/5 leading-relaxed">
        {parsedLines.length > 0 ? (
          parsedLines.map((line, idx) => {
            const lineNum = line.newLineNumber || line.oldLineNumber
            const lineFindings = getFindingsForLine(lineNum)
            const hasFindings = lineFindings.length > 0
            const isHighlighted = highlightedLine === lineNum

            return (
              <React.Fragment key={idx}>
                <div
                  onClick={() => lineNum && setHighlightedLine(lineNum === highlightedLine ? null : lineNum)}
                  className={`flex items-start py-0.5 px-2 rounded-[4px] cursor-pointer transition-colors ${
                    isHighlighted
                      ? 'bg-primary/20 ring-1 ring-primary'
                      : hasFindings
                      ? 'bg-rose-950/50 hover:bg-rose-900/60'
                      : line.type === 'add'
                      ? 'bg-emerald-950/40 text-emerald-300 hover:bg-emerald-900/50'
                      : line.type === 'del'
                      ? 'bg-rose-950/40 text-rose-300 hover:bg-rose-900/50'
                      : line.type === 'header'
                      ? 'bg-surface-elevated text-primary font-semibold border-y border-border my-0.5'
                      : 'text-on-surface/90 hover:bg-white/5'
                  }`}
                >
                  {/* Old line number */}
                  <span className="w-10 shrink-0 text-slate-500 select-none text-right pr-2 font-mono text-[11px]">
                    {line.oldLineNumber ?? ''}
                  </span>

                  {/* New line number */}
                  <span className="w-10 shrink-0 text-slate-500 select-none text-right pr-3 font-mono text-[11px]">
                    {line.newLineNumber ?? ''}
                  </span>

                  {/* Diff marker */}
                  <span className="w-5 shrink-0 select-none font-bold text-center">
                    {line.type === 'add' ? '+' : line.type === 'del' ? '-' : line.type === 'header' ? '@' : ' '}
                  </span>

                  {/* Line text */}
                  <span className="whitespace-pre flex-1 min-w-0 font-mono text-[12px]">{line.content}</span>

                  {/* Inline finding indicator badge */}
                  {hasFindings && (
                    <div className="shrink-0 flex items-center gap-1.5 ml-2">
                      {lineFindings.map((f) => (
                        <button
                          key={f.id}
                          onClick={(e) => {
                            e.stopPropagation()
                            handleOpenFixModal(f)
                          }}
                          className="flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-600/30 text-rose-300 border border-rose-500/50 hover:bg-rose-600/50 transition-colors cursor-pointer"
                          title={`${f.severity.toUpperCase()}: ${f.title}`}
                        >
                          <AlertCircle className="w-3 h-3" />
                          <span className="capitalize">{f.severity}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {/* Inline finding expanded card: Mixpanel light surface embedded in diff */}
                {hasFindings && (
                  <div className="p-4 my-2 ml-16 mr-2 rounded-xl bg-surface border border-violet/30 shadow-md space-y-3 font-sans">
                    {lineFindings.map((finding) => {
                      const ghCommentUrl =
                        githubRepoFullName && githubPrNumber
                          ? `https://github.com/${githubRepoFullName}/pull/${githubPrNumber}#discussion_r${finding.id}`
                          : githubPrUrl || null

                      return (
                        <div key={finding.id} className="space-y-2">
                          <div className="flex items-center justify-between flex-wrap gap-2 text-xs">
                            <div className="flex items-center gap-2">
                              <SeverityIndicator severity={finding.severity} />
                              <span className="font-bold text-ink text-sm">{finding.title}</span>
                              <FindingLifecycleBadge state={finding.occurrence_state} />
                              {finding.rule_id && (
                                <Badge variant="outline" className="font-mono text-[10px]">
                                  {finding.rule_id}
                                </Badge>
                              )}
                            </div>
                            <div className="flex items-center gap-2">
                              {ghCommentUrl && (
                                <a
                                  href={ghCommentUrl}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-xs text-violet-deep font-semibold hover:underline flex items-center gap-1"
                                >
                                  <span>View on GitHub</span>
                                  <ExternalLink className="w-3 h-3" />
                                </a>
                              )}
                              <Button
                                variant="primary"
                                size="sm"
                                onClick={() => handleOpenFixModal(finding)}
                                leftIcon={<Sparkles className="w-3.5 h-3.5 text-violet" />}
                              >
                                AI Fix Proposal
                              </Button>
                            </div>
                          </div>
                          <p className="text-xs text-ink-secondary leading-relaxed font-sans">{finding.description}</p>
                        </div>
                      )
                    })}
                  </div>
                )}
              </React.Fragment>
            )
          })
        ) : (
          <div className="p-8 text-center text-slate-400 font-sans">No unified diff patch available for this file.</div>
        )}
      </div>

      {/* Fix Proposal Modal */}
      <FixProposalModal
        isOpen={isFixModalOpen}
        onClose={() => setIsFixModalOpen(false)}
        finding={activeFinding}
        githubPrUrl={githubPrUrl}
        onFixApplied={onFixApplied}
      />
    </div>
  )
}
