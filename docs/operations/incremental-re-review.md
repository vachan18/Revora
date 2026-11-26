# Incremental Re-Review and Finding Identity

Issue #115. Builds on [Durable Review Jobs](durable-review-jobs.md).

When new commits are pushed to a pull request, REVORA re-analyses only the files that changed since the last
review. It also keeps one identity per issue across pushes. As a result:

- fixed findings are resolved, both in the database and on their GitHub comment thread;
- recurring findings keep their identity and their single GitHub comment;
- moved findings (shifted lines, renamed files, reworded AI titles) are matched instead of reported as new;
- a dismissed finding stays suppressed on later pushes;
- a push never duplicates comments.

## Data model

| Table / column | Purpose |
| :--- | :--- |
| `finding_identities` | One row per tracked issue on a pull request. Unique on `(pull_request_id, fingerprint)`. Stores `status` (`open`, `resolved`, `suppressed`), latest location, first/last/resolved commit, `reopened_count`, and GitHub thread state (`github_comment_id`, `github_thread_node_id`, `github_resolution_state`). |
| `review_findings.identity_id`, `fingerprint`, `anchor_hash`, `occurrence_state` | Links each occurrence to its identity. `occurrence_state` is one of `new`, `recurring`, `reopened`, `suppressed`, or `carried` (the file was not re-analysed; the finding is copied forward so every review lists all open findings at its commit). |
| `reviews.review_scope`, `base_review_id`, `base_commit_sha` | `full` or `incremental`, and the review it was compared against. |
| `reviews.new/recurring/resolved/reopened_findings_count` | Lifecycle counts shown in the GitHub summary and the UI. |
| `reviews.reconciled_at`, `reconciliation_snapshot` | Written once, in the same transaction as the identity changes. A retried job publishes this snapshot instead of re-running analysis, so identity state changes exactly once per review. |

## Fingerprint

A fingerprint is `sha256(path | category | rule key | anchor text)`:

- The rule key is the static rule id, else the CWE, else the AI title normalized to lowercase with identifiers, literals and numbers removed.
- The anchor text is the whitespace-normalized source of the line the finding points at.
- **Line numbers are never part of the fingerprint.**

Matching a finding to an identity is one-to-one and tries these in order:

1. Exact fingerprint.
2. Rename-aware match, using `previous_filename` from the compare API.
3. Same file, same category and same anchor text. This catches a reworded AI title.
4. Same file and category, a title token similarity of at least 0.6, and lines within 30 of each other. The closest candidate wins.

## Review scope

The base is the latest **reconciled** review of the pull request for a different commit. The publisher calls
`GET /repos/{o}/{r}/compare/{base}...{head}`:

- **Incremental.** When the compare status is `ahead`, the PR diff is filtered to the files that changed since the
  base. Hunks keep their PR-relative line numbers, so inline comment positions stay valid.
- **Full.** Used for the first review, without a GitHub installation, when history was rewritten (compare status
  `diverged` or `behind`, as after a force-push), when the compare call fails, or when more than `MAX_DIFF_FILES`
  files changed.

An open identity is resolved only when its file was re-analysed in this review, or deleted or renamed away. In a
full review that covers every file. Identities in untouched files are carried over.

## GitHub behaviour

- **Comments.** Inline comments are posted only for `new` and `reopened` findings. Recurring findings are listed
  in a collapsed "Still open" section of the summary and are not re-commented.
- **Comment ids.** After the review is posted, its comments are listed (`GET /pulls/{n}/reviews/{id}/comments`)
  and each comment id is stored on its identity.
- **Resolution** (best effort, never fails the review). For each finding resolved in this push, REVORA:
  1. replies "✅ Resolved in `<sha>`" on its comment thread;
  2. finds the thread and resolves it through GraphQL `resolveReviewThread`.

  Progress is stored in `github_resolution_state` (`none` → `replied` → `resolved`, or `failed`), so a retry
  never replies twice.
- **Reopened findings** get a new comment, because their old thread was resolved.
- **Check run / commit status** block on **open, unsuppressed** critical or high identities on the pull request.
  That includes identities carried over from files this review did not re-analyse.
- **Superseded jobs.** A job whose commit is no longer the PR head is cancelled (`status=cancelled`,
  `error_code=superseded`, review `status=superseded`) before analysis and again before reconciliation. It posts
  nothing.

### GitHub App permissions

No new permissions are needed. Replying to review comments and `resolveReviewThread` both use the existing
**Pull requests: Read and write** permission.

## Rollout

1. Apply migration `0009_finding_identity` (`alembic upgrade head`; `AUTO_MIGRATE=true` does this on API start).
   It only adds a table and nullable or defaulted columns.
2. Deploy workers and the API. There are no new settings.

Identities are **not backfilled**. A pull request reviewed before this change gets a full review on its next push:

- Its findings start as `new`.
- To avoid duplicate comments, the publisher scans the PR's existing comments for legacy
  `<!-- revora-fingerprint: path:line:rule -->` markers and skips findings that already have one.
- If that scan fails, the review is posted with no inline comments rather than risk duplicates. The summary
  still lists the findings.
- Legacy `review_findings` rows from before the change are not linked to identities and keep their old state.

### Rollback

`alembic downgrade 0007_durable_review_jobs` drops `finding_identities` and the new columns. Lifecycle history
is lost. Reviews and findings remain.

## Runbook

| Symptom | Action |
| :--- | :--- |
| Every push is a full review | Look for `compare_commits_failed` or `history_rewritten` in the worker logs. Force-pushes always produce a full review. |
| A fixed finding's GitHub thread is not resolved | Check `github_resolution_state` on its identity. `failed` means the reply or GraphQL call failed (`thread_resolution_failed` log). The finding is still resolved in REVORA. |
| A finding reappears as `new` after code moved | The move changed both the anchor text and the title beyond the fuzzy threshold. It is tracked as a new identity, and the old one resolves because its file was re-analysed. |
| Jobs show `cancelled` / `superseded` | Expected: a newer push replaced that commit before its review ran. |

## Known limitations

- An AI provider can stop reporting an issue that was not actually fixed. If its file was re-analysed, that
  finding is resolved. Static-analysis findings are deterministic and do not have this problem.
- Re-running a review for the same commit reuses its reconciled snapshot instead of re-analysing it. Analysis
  happens again on the next push.
- Cross-file effects are not re-checked: a change in file A that fixes an issue reported in untouched file B is
  detected only by a later full review, for example after a force-push.
- If GitHub rejects a review's inline comments (HTTP 422), the existing fallback posts the summary without them.
  Those findings then have no comment id: they are listed in the summary and are not re-commented on later pushes,
  so they also get no thread resolution.
- Reconciliation is serialized per pull request with a row lock (`SELECT … FOR UPDATE` on `pull_requests`).
  SQLite, which is used in tests, ignores the lock; production uses PostgreSQL.
