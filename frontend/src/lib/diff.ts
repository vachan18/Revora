/** A unified-diff line with its old and new line numbers. */
export interface ParsedDiffLine {
  type: 'header' | 'add' | 'del' | 'normal'
  content: string
  oldLineNumber: number | null
  newLineNumber: number | null
}

/** Split a unified diff patch into numbered lines. File headers (`diff --git`, `---`, `+++`) are dropped. */
export function parseUnifiedDiff(patch: string | null | undefined): ParsedDiffLine[] {
  if (!patch) return []

  const result: ParsedDiffLine[] = []
  let currentOld = 1
  let currentNew = 1

  for (const rawLine of patch.split('\n')) {
    if (rawLine.startsWith('diff --git') || rawLine.startsWith('+++') || rawLine.startsWith('---')) {
      continue
    }
    if (rawLine.startsWith('@@')) {
      // @@ -oldStart,oldLen +newStart,newLen @@
      const match = rawLine.match(/@@\s*-(\d+)(?:,\d+)?\s*\+(\d+)(?:,\d+)?\s*@@/)
      if (match) {
        currentOld = parseInt(match[1], 10)
        currentNew = parseInt(match[2], 10)
      }
      result.push({ type: 'header', content: rawLine, oldLineNumber: null, newLineNumber: null })
    } else if (rawLine.startsWith('+')) {
      result.push({ type: 'add', content: rawLine.slice(1), oldLineNumber: null, newLineNumber: currentNew++ })
    } else if (rawLine.startsWith('-')) {
      result.push({ type: 'del', content: rawLine.slice(1), oldLineNumber: currentOld++, newLineNumber: null })
    } else {
      result.push({
        type: 'normal',
        content: rawLine.startsWith(' ') ? rawLine.slice(1) : rawLine,
        oldLineNumber: currentOld++,
        newLineNumber: currentNew++,
      })
    }
  }

  // A patch ending in a newline yields one empty trailing context line; it is not part of the diff.
  const last = result[result.length - 1]
  if (last && last.type === 'normal' && last.content === '') result.pop()
  return result
}
