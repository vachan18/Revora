/**
 * Interactive Diff Viewer (Issue #57)
 * Interactive inline diff lines with line numbers, finding badges, and one-click GitHub comment threading.
 */

import React, { useState } from 'react'
import { FileCode, Sparkles, ExternalLink, AlertCircle } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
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
    <div className="rounded-xl border border-border/80 bg-surface/95 overflow-hidden space-y-0">
      {/* Diff Header Bar */}
      <div className="p-3.5 bg-deep-navy border-b border-border flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <FileCode className="w-4 h-4 text-purple-highlight shrink-0" />
          <span className="text-xs font-mono font-medium text-white">{filename}</span>
          {(additions !== undefined || deletions !== undefined) && (
            <span className="text-[11px] font-mono text-muted">
              (<span className="text-success">+{additions ?? 0}</span>,{' '}
              <span className="text-error">-{deletions ?? 0}</span>)
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 text-xs">
          {findings.length > 0 && (
            <Badge variant="error" size="sm">
              {findings.length} inline {findings.length === 1 ? 'finding' : 'findings'}
            </Badge>
          )}
          <Badge variant="outline">Unified Diff</Badge>
        </div>
      </div>

      {/* Diff Lines Table */}
      <div className="overflow-x-auto font-mono text-xs p-2 bg-midnight/90 divide-y divide-border/10 leading-relaxed">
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
                  className={`flex items-start py-0.5 px-2 rounded-xs cursor-pointer transition-colors ${
                    isHighlighted
                      ? 'bg-electric-violet/20 ring-1 ring-electric-violet'
                      : hasFindings
                      ? 'bg-error/10 hover:bg-error/15'
                      : line.type === 'add'
                      ? 'bg-success/15 text-green-300 hover:bg-success/20'
                      : line.type === 'del'
                      ? 'bg-error/15 text-red-300 hover:bg-error/20'
                      : line.type === 'header'
                      ? 'bg-electric-violet/10 text-purple-highlight font-semibold'
                      : 'text-muted/90 hover:bg-white/5'
                  }`}
                >
                  {/* Old line number */}
                  <span className="w-9 shrink-0 text-muted/40 select-none text-right pr-2 font-mono text-[11px]">
                    {line.oldLineNumber ?? ''}
                  </span>

                  {/* New line number */}
                  <span className="w-9 shrink-0 text-muted/40 select-none text-right pr-3 font-mono text-[11px]">
                    {line.newLineNumber ?? ''}
                  </span>

                  {/* Diff marker */}
                  <span className="w-4 shrink-0 select-none font-bold text-center">
                    {line.type === 'add' ? '+' : line.type === 'del' ? '-' : line.type === 'header' ? '@' : ' '}
                  </span>

                  {/* Line text */}
                  <span className="whitespace-pre flex-1 min-w-0">{line.content}</span>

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
                          className="flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-bold bg-error/25 text-error border border-error/40 hover:bg-error/35 transition-colors"
                          title={`${f.severity.toUpperCase()}: ${f.title}`}
                        >
                          <AlertCircle className="w-3 h-3" />
                          <span className="capitalize">{f.severity}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {/* Inline finding expanded drawer if line is highlighted or has findings */}
                {hasFindings && (
                  <div className="p-3 my-1 ml-22 mr-2 rounded-lg bg-deep-navy border border-border/80 space-y-2">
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
                              <span className="font-bold text-white">{finding.title}</span>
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
                                  className="text-[11px] text-purple-highlight hover:underline flex items-center gap-1"
                                >
                                  <span>View GitHub Comment</span>
                                  <ExternalLink className="w-3 h-3" />
                                </a>
                              )}
                              <Button
                                variant="primary"
                                size="sm"
                                onClick={() => handleOpenFixModal(finding)}
                                leftIcon={<Sparkles className="w-3.5 h-3.5" />}
                              >
                                AI Fix Proposal
                              </Button>
                            </div>
                          </div>
                          <p className="text-xs text-muted leading-relaxed font-sans">{finding.description}</p>
                        </div>
                      )
                    })}
                  </div>
                )}
              </React.Fragment>
            )
          })
        ) : (
          <div className="p-8 text-center text-muted">No unified diff patch available for this file.</div>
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
