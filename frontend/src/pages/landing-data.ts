export type DemoFileKey = 'jwt' | 'billing' | 'cache'

export interface DemoFile {
  id: DemoFileKey
  path: string
  cwe: string
  cweTitle: string
  severity: 'Critical' | 'High' | 'Medium'
  cvss: string
  description: string
  callers: string
  vulnerableSnippet: string
  suggestedFix: string
  fixExplanation: string
  line: number
}

export const DEMO_FILES: Record<DemoFileKey, DemoFile> = {
  jwt: {
    id: 'jwt',
    path: 'auth/jwt_handler.py',
    cwe: 'CWE-347',
    cweTitle: 'Improper Verification of Cryptographic Signature',
    severity: 'Critical',
    cvss: '9.1',
    description:
      'Disabling signature verification permits token forgery with arbitrary claims (e.g. is_admin=True), resulting in complete authentication bypass.',
    callers: 'middleware/auth_guard.py:28 · api/v1/auth.py:45',
    vulnerableSnippet: 'payload = jwt.decode(token, verify=False)',
    suggestedFix: 'payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])',
    fixExplanation:
      'Enforces cryptographic validation against the server secret key with an explicit HMAC-SHA256 algorithm whitelist.',
    line: 42,
  },
  billing: {
    id: 'billing',
    path: 'api/v1/endpoints/billing.py',
    cwe: 'CWE-89',
    cweTitle: 'Improper Neutralization of Special Elements in SQL Command (SQL Injection)',
    severity: 'High',
    cvss: '8.4',
    description:
      'Direct string interpolation into raw query strings without parameterized binding permits SQL syntax injection and unauthorized data exfiltration.',
    callers: 'services/billing_service.py:112 · jobs/invoice_exporter.py:34',
    vulnerableSnippet: 'query = f"SELECT * FROM invoices WHERE customer_id = \'{customer_id}\' ORDER BY {sort_by}"',
    suggestedFix: 'query = select(Invoice).where(Invoice.customer_id == customer_id).order_by(sort_column)',
    fixExplanation:
      'Replaces raw interpolated SQL with an ORM statement and parameterized column binding to prevent query modification.',
    line: 88,
  },
  cache: {
    id: 'cache',
    path: 'services/cache_service.py',
    cwe: 'CWE-662',
    cweTitle: 'Improper Synchronization in Distributed Cache Lock Access',
    severity: 'Medium',
    cvss: '6.5',
    description:
      'Acquiring a distributed cache key without atomic lease timeouts or retry backoffs causes thread starvation and race conditions during high concurrency.',
    callers: 'workers/sync_worker.py:67 · api/v1/session.py:89',
    vulnerableSnippet: 'if not redis_client.set(lock_key, "1", nx=True): return None',
    suggestedFix: 'async with redis_client.lock(lock_key, timeout=10.0, blocking_timeout=2.0) as lock:',
    fixExplanation:
      'Utilizes an asynchronous distributed context manager with automated heartbeats and controlled blocking timeouts.',
    line: 114,
  },
}

export interface IntelligencePillar {
  title: string
  subtitle: string
  badge: string
  description: string
  codeSnippet: string
  fileContext: string
  details: string[]
}

export const INTELLIGENCE_PILLARS: IntelligencePillar[] = [
  {
    title: 'Pinpointed Root Cause Analysis',
    subtitle: 'Precise Line-Level Coordinates',
    badge: 'AST Precision',
    description:
      'REVORA does not provide vague warnings. It pinpoints the exact file, line number, and AST node causing the vulnerability or logic regression.',
    fileContext: 'auth/jwt_handler.py:42',
    codeSnippet: `41:  def validate_session_token(token: str) -> dict:\n42: -    payload = jwt.decode(token, verify=False)\n42: +    payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])`,
    details: [
      'Identifies the exact Call node in the Python AST graph',
      'Highlights the insecure parameter assignment (verify=False)',
      'Cross-references CWE-347 and OWASP A02:2021 Cryptographic Failures',
    ],
  },
  {
    title: 'Evidence & Blast Radius Tracing',
    subtitle: 'Downstream Caller Mapping',
    badge: 'Call Graph',
    description:
      'Constructs caller hierarchies across imported modules to determine which API routes and downstream microservices would be affected by the vulnerable code.',
    fileContext: 'Repository Call Graph Traversal',
    codeSnippet: `[Caller Graph]\n├── middleware/auth_guard.py:28 (AuthGuard.authenticate)\n├── api/v1/auth.py:45 (POST /api/v1/auth/refresh)\n└── workers/token_cleaner.py:19 (verify_active_session)`,
    details: [
      'Maps incoming call graph across 3 internal files',
      'Calculates blast radius impact on authenticated HTTP endpoints',
      'Validates that caller signature interfaces remain fully compatible',
    ],
  },
  {
    title: 'Verified Drop-in Fix Proposals',
    subtitle: 'Syntactically Valid Patches',
    badge: 'Developer Control',
    description:
      'Every finding is accompanied by a ready-to-stage fix proposal. Code is verified against your language syntax and project configuration.',
    fileContext: 'Fix Proposal #42-1 (Diff Patch)',
    codeSnippet: `--- a/auth/jwt_handler.py\n+++ b/auth/jwt_handler.py\n@@ -42,1 +42,1 @@\n-    payload = jwt.decode(token, verify=False)\n+    payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])`,
    details: [
      'Syntactically valid patch targeting unified diff format',
      'One-click staging directly from the review workspace',
      'Developers retain 100% commit control — no auto-merges',
    ],
  },
  {
    title: 'Backwards Compatibility Check',
    subtitle: 'Schema & Contract Protection',
    badge: 'API Integrity',
    description:
      'Verifies that public API response types, database migrations, and function arguments remain strictly backward-compatible with existing consumers.',
    fileContext: 'Differential Contract Audit',
    codeSnippet: `[Contract Verification]\n✓ Return type Dict[str, Any] matches Pydantic TokenPayload\n✓ No breaking changes detected in public export validate_session_token\n✓ All 4 unit test fixtures continue to pass`,
    details: [
      'Validates type annotations against downstream usage',
      'Prevents breaking changes from merging into main',
      'Ensures database models match existing ORM migrations',
    ],
  },
]
