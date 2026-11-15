export interface PRCardData {
  id: string
  prNumber: number
  branch: string
  status: 'reviewing' | 'approved' | 'analyzing'
  label: string
}

export interface DiffLine {
  type: 'removed' | 'added' | 'context'
  code: string
}

export interface SecurityFindingData {
  severity: 'High' | 'Critical' | 'Medium' | 'Low'
  title: string
  subtitle: string
  diffLines: DiffLine[]
  resolvedCode: string[]
  suggestionLabel: string
  resolvedTitle: string
  resolvedSubtitle: string
}

export interface FeaturePillar {
  id: string
  icon: 'shield' | 'zap' | 'branch'
  title: string
}

export const PR_CARDS: PRCardData[] = [
  {
    id: 'pr-128',
    prNumber: 128,
    branch: 'feature/auth-security',
    status: 'reviewing',
    label: 'Reviewing...',
  },
  {
    id: 'pr-132',
    prNumber: 132,
    branch: 'fix/validation',
    status: 'approved',
    label: 'Approved ✓',
  },
  {
    id: 'pr-135',
    prNumber: 135,
    branch: 'perf/cache-optimization',
    status: 'analyzing',
    label: 'Analyzing...',
  },
]

export const SECURITY_FINDING: SecurityFindingData = {
  severity: 'High',
  title: 'Security Issue Detected',
  subtitle: 'SQL injection risk in user query',
  diffLines: [
    {
      type: 'removed',
      code: "- const query = `SELECT * FROM users WHERE id = '${id}';`",
    },
    {
      type: 'added',
      code: '+ const query = db.query(',
    },
    {
      type: 'added',
      code: "    'SELECT * FROM users WHERE id = ?', [id]",
    },
    {
      type: 'added',
      code: '  );',
    },
  ],
  resolvedCode: [
    'const query = db.query(',
    "  'SELECT * FROM users WHERE id = ?', [id]",
    ');',
  ],
  suggestionLabel: 'AI Suggestion',
  resolvedTitle: 'Resolved ✓',
  resolvedSubtitle: 'Security issue fixed',
}

export const FEATURE_PILLARS: FeaturePillar[] = [
  {
    id: 'pillar-security',
    icon: 'shield',
    title: 'Find & fix security issues',
  },
  {
    id: 'pillar-speed',
    icon: 'zap',
    title: 'Fast, automated reviews',
  },
  {
    id: 'pillar-context',
    icon: 'branch',
    title: 'Smarter code understanding',
  },
]
