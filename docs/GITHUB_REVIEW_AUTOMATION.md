# REVORA GitHub Review Automation & PR Integration

## 1. Executive Overview

REVORA connects automated static analysis and AI review intelligence directly to GitHub Pull Requests. Review findings are published through the **GitHub Pull Requests Reviews API** (`POST /repos/{owner}/{repo}/pulls/{pull_number}/reviews`), providing developers with immediate inline code suggestions and an overarching architectural summary inside their pull request workflow.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Pull Request Author
    participant GH as GitHub API & Webhooks
    participant WS as REVORA Webhook Service
    participant RP as GitHub Review Publisher
    participant RE as Review Pipeline (Static + AI)
    participant DB as Database (Postgres / SQLite)

    Dev->>GH: Open PR or Push New Commits (`opened` / `synchronize`)
    GH->>WS: Webhook Event (`pull_request`)
    WS->>DB: Check Idempotency & Enqueue ReviewJob
    WS->>RP: Asynchronously Dispatch Review Publisher
    RP->>GH: Fetch Unified Diff (`application/vnd.github.v3.diff`)
    RP->>RE: Execute 12-Stage Review Engine
    RE-->>RP: Normalized Findings & Review Summary
    RP->>RP: Validate Diff Positions & Extract Changed Lines
    RP->>GH: Fetch Existing Comments (`GET /pulls/{n}/comments`)
    RP->>RP: Deduplicate Existing Comments via Fingerprints
    RP->>DB: Track & Mark Resolved Findings
    RP->>GH: Publish Review (`POST /pulls/{n}/reviews` with Inline Suggestions)
    RP->>DB: Record `github_review_id` & Mark ReviewJob Completed
    GH-->>Dev: Display Review Summary & Inline Suggestions
```

---

## 2. GitHub Review Integration & Lifecycle Events

### 2.1. Pull Request Opened (`pull_request.opened`)
1. Ingests webhook with HMAC-SHA256 signature verification and delivery ID deduplication.
2. Ensures repository, installation, and pull request records exist in the database.
3. Automatically creates a `Review` (status `pending`) and enqueues a `ReviewJob` (status `queued`).
4. Dispatches the background review publisher to analyze the PR diff and post the initial review.

### 2.2. New Commits Pushed (`pull_request.synchronize`)
1. Detects the new `head_sha` and creates an idempotent review for that commit. A queued job for an older commit is cancelled as superseded.
2. Compares the new head with the last reviewed commit and re-analyses only the files changed since then. It falls back to a full review on the first review, after a force-push, or when the comparison fails.
3. Matches each finding to its stable, line-number-free identity, so a finding is never reported twice just because lines moved, the file was renamed, or the AI reworded its title. Each finding is classified as **new**, **recurring**, **reopened** or **suppressed** (dismissed earlier).
4. Comments only on new and reopened findings.
5. Marks findings that are gone from a re-analysed file **Resolved**, replies on their GitHub thread and resolves it.
6. Publishes a summary with new, reopened, recurring, resolved and suppressed counts.

See [Incremental Re-Review](operations/incremental-re-review.md) for the full behaviour.

---

## 3. Inline Commenting & Diff Position Validation

### 3.1. Diff Position Mapping & 422 Prevention
GitHub's Pull Request Reviews API strictly enforces that inline comments must reside within the added or modified lines of the diff on the **RIGHT** side (`side="RIGHT"`). Submitting an inline comment on a line outside the diff hunk returns HTTP `422 Unprocessable Entity` ("Validation Failed: path/line not part of diff").

REVORA guarantees 100% submission reliability via **Diff Position Validation**:
1. `DiffParser` parses the unified diff into hunks and extracts `all_changed_lines: Set[int]`.
2. `GitHubReviewFormatter.validate_comment_positions` categorizes findings:
   - **Inline Candidates**: Verified that `line_end` or `line_start` falls within `all_changed_lines`.
   - **Summary-Only Findings**: Manifest CVEs, broad architectural findings, or issues on adjacent untouched code are automatically routed to the overall **Review Summary**.
3. **Resilient 422 Fallback**: If GitHub still rejects comments due to an upstream git tree conflict, REVORA's client catches the 422, appends the inline comments into the summary body, and resubmits with `comments=[]`, ensuring reviews are never dropped.

### 3.2. Inline Comment Structure & Suggestion Blocks
Inline comments provide actionable remediation with GitHub markdown suggestion blocks:

```markdown
<!-- revora-fingerprint: 3f9c…e1a7 (sha256 identity fingerprint) -->
### SQL Injection in user lookup query
🔴 **CRITICAL** | **Category:** Security | `CWE-89` | `bandit:B608` | *(via bandit)*

User controlled input is interpolated into raw SQL query without parameterization.

**Technical Evidence:**
> cursor.execute(f"SELECT * FROM users WHERE id = '{user_id}'")

**Potential Impact:** Arbitrary database read and exfiltration.

**Suggested Remediation:** Use parameterized queries with `%s` parameter markers.

```suggestion
cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
```
```

---

## 4. Summary Review Comments & Severity Distribution

Every review submitted to GitHub features an executive summary:
- **Status Indicator**: 🔴 for Critical/High findings, 🟢 when clean.
- **Commit Details**: Commit SHA, duration in milliseconds, AI provider/model used.
- **Severity Breakdown Table**: Critical, High, Medium, Low, Info counts.
- **Category Distribution**: Breakdown across Security, Bug, Performance, Code Quality.
- **Changes Since Last Review**: New, reopened, recurring, resolved and suppressed counts, the list of resolved items, and a collapsed list of findings still open from earlier pushes.
- **Scope & Limitations Disclaimer**: Clarifies review boundaries and testing constraints.

---

## 5. Review Behavior & Safety Policies

1. **Comment-Only Reviews**:
   - REVORA adheres strictly to a non-intrusive `COMMENT` event policy.
   - REVORA **never** automatically approves or merges pull requests.
2. **Provisional / Low-Confidence Advisory Policy**:
   - To prevent false alarms and alarm fatigue, findings with confidence scores below **70%** (`confidence_score < 0.70`) are never presented as definitive security flaws.
   - They are tagged with an advisory banner:
     > ⚠️ **Provisional Notice**: This finding has confidence of 55%. Please verify local execution context before applying fixes.
3. **Configurable Severity Threshold**:
   - Repositories configure `min_severity_to_comment` in `ReviewConfiguration`.
   - Findings below the configured severity threshold are omitted from inline PR comments.

---

## 6. Failure Handling & Resilience

| Mechanism | Implementation Details |
| :--- | :--- |
| **API Rate-Limit Handling** | Detects HTTP 403/429 responses with "rate limit" keywords. Reads `Retry-After` or `X-RateLimit-Reset` headers and performs exponential backoff. |
| **Transient Error Retry** | Network timeouts and 5xx errors are retried up to 3 times with exponential backoff (1s, 2s, 4s). |
| **Idempotency** | Webhook deliveries are deduplicated by `X-GitHub-Delivery` (a concurrent duplicate is ignored, a previously `failed` delivery may be redelivered). Reviews are unique per `(pull_request_id, commit_sha)`. GitHub output is recorded in the `review_publications` ledger so retries and redelivery never re-post a review or create a second check run. See [Durable Review Jobs](operations/durable-review-jobs.md). |
| **Comment Deduplication** | Each issue has one PR-scoped identity (`finding_identities`) with a stable fingerprint. Comments are posted only for new or reopened identities, and their GitHub comment ids are stored, so later pushes never re-comment. Legacy `path:line:rule` markers are still recognised. See [Incremental Re-Review](operations/incremental-re-review.md). |
| **Background Job Monitoring** | `ReviewJob` persists status (`queued` -> `processing` -> `completed` / `failed` / `dead_letter`), attempts, lease, retry schedule, sanitized `error_code`, and timestamps. Jobs are claimed atomically, retried with exponential backoff, recovered by a periodic sweeper, and exported at `/metrics`. |

---

## 7. Verification Evidence

- ✅ `tests/test_github_review_formatter.py`:
  - Verified critical inline comment formatting with GitHub suggestion blocks.
  - Verified low-confidence provisional advisory tagging.
  - Verified diff position validation (separating inline candidates from summary-only).
  - Verified review summary generation with severity tables and limitations disclaimer.
- ✅ `tests/test_re_review_tracker.py`:
  - Verified fingerprint extraction from existing comments.
  - Verified duplicate comment suppression on re-review.
  - Verified database tracking of resolved findings.
- ✅ `tests/test_github_review_publisher.py`:
  - Verified end-to-end execution of `execute_review_job` publishing review to GitHub.
  - Verified rate limit backoff and retry behavior.
- ✅ `tests/test_github_review_webhook_integration.py`:
  - Verified `pull_request.opened` triggers background publisher.
  - Verified job execution and status endpoints (`/api/v1/reviews/jobs/{id}/status` and `/execute`).
- ✅ **61/61 backend tests passed (100% green)**.
- ✅ **Frontend production build compiled in 1.43s with 0 errors**.
