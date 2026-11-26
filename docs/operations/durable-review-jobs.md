# Durable and Idempotent Review Jobs

Issue #113. Background review execution survives API and worker restarts, and redelivery never duplicates
GitHub comments or status checks.

## State machine

```
queued ──claim──▶ processing ──complete──▶ completed
   ▲                  │ │
   │  retryable error │ └── non-retryable error ──▶ failed
   └──────────────────┤
                      └── attempts exhausted ─────▶ dead_letter
```

- `claim` is a single atomic `UPDATE` (compare-and-set). Duplicate task delivery, two workers, or the
  sweeper racing a worker can never both run a job.
- A claim takes a **lease** (`REVIEW_JOB_LEASE_SECONDS`). The worker extends it between pipeline stages.
  `complete` and failure handling only apply while the worker still owns the lease, so a worker that lost
  its lease cannot overwrite the new owner's state.
- A retryable failure returns the job to `queued` with `next_retry_at = now + min(max, base * 2^(attempt-1))`
  plus up to 10% jitter. After `max_attempts` the job becomes `dead_letter`.
- A job whose commit is no longer the pull request head is moved to `cancelled` (`error_code=superseded`) and
  publishes nothing (Issue #115).
- The database row is the single source of truth for retries. The Celery task never raises for a job
  failure, so the broker does not redeliver on top of the database-driven retry.

## What makes GitHub output idempotent

| Output | Guard |
| :--- | :--- |
| Check run | `review_publications` ledger (`kind=check_run`). Retries reuse and update the same check run. |
| PR review (summary + inline comments) | Ledger row (`kind=review`) is set to `pending` before the POST and `published` after. A `published` row is never re-posted. A `pending` row means a previous attempt may have posted without recording it, so the publisher looks for the `<!-- revora-review:{review_id} -->` marker on the PR first. If GitHub cannot be asked, it retries later instead of risking a duplicate. |
| Inline comments | Only new or reopened finding identities are commented on, and comment ids are stored per identity ([Incremental Re-Review](incremental-re-review.md)). |
| Finding identity changes | Applied once per review in the same transaction as `reviews.reconciliation_snapshot`. A retry publishes the snapshot instead of re-analysing. |
| Commit status | Set by context, so repeating it has no visible effect. |
| Findings in the database | Replaced (not appended) in one transaction per attempt. |
| Reviews | Unique `(pull_request_id, commit_sha)`. Webhook, `POST /reviews` and `/reviews/pr/{id}/publish` all reuse the review and any job already in flight. |

The review is marked `completed` only after publication succeeded, in the same transaction that completes the job.
A GitHub publish failure is now a retryable `publish_failed` error. It used to be recorded in `error_message` while
the job still ended `completed`.

## Dispatch

- Hosted environments (`uat`, `staging`, `prod`, `production`) **require** `USE_CELERY=true`. The application refuses
  to start otherwise, because the process-local asyncio fallback is lost on restart.
- If the broker is unreachable when a job is created, the job stays `queued` in the database and the sweeper dispatches it.
- Development and tests (`USE_CELERY=false`) run jobs in a process-local task. This is not durable and is for local use only.

## Stale job recovery (sweeper)

`recover_stale_review_jobs_task` runs from Celery beat every `REVIEW_JOB_SWEEP_INTERVAL_SECONDS`:

1. `processing` jobs whose lease expired go back to `queued` (or `dead_letter` if attempts are exhausted), `error_code=lease_expired`.
2. `queued` jobs that are due but have no live task (never dispatched, or dispatched more than
   `REVIEW_JOB_REDISPATCH_AFTER_SECONDS` ago) are enqueued again.

**Run exactly one beat instance.** Redispatching twice is harmless (the claim is atomic) but wasteful.
Beat also runs daily retention pruning and the daily digest; see
[Periodic Maintenance](./periodic-maintenance.md) for the full schedule and how a single beat is enforced.

## Configuration

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `USE_CELERY` | `false` | Required `true` in hosted environments. |
| `REVIEW_JOB_MAX_ATTEMPTS` | `5` | Attempts before a job is dead-lettered. Stored per job at creation. |
| `REVIEW_JOB_LEASE_SECONDS` | `900` | Lease duration. Must be greater than the hard time limit. |
| `REVIEW_JOB_SOFT_TIME_LIMIT_SECONDS` | `600` | Celery soft limit. Raised as a retryable `timeout`. |
| `REVIEW_JOB_HARD_TIME_LIMIT_SECONDS` | `660` | Celery hard limit. |
| `REVIEW_JOB_RETRY_BASE_SECONDS` / `REVIEW_JOB_RETRY_MAX_SECONDS` | `15` / `900` | Exponential backoff base and cap. |
| `REVIEW_JOB_REDISPATCH_AFTER_SECONDS` | `120` | Re-enqueue queued jobs whose task never started. |
| `REVIEW_JOB_SWEEP_INTERVAL_SECONDS` | `60` | Sweeper period. |
| `METRICS_TOKEN` | unset | Bearer token for `GET /metrics`. In hosted environments `/metrics` returns 404 until it is set. |

Celery runs with `acks_late`, `reject_on_worker_lost`, `worker_prefetch_multiplier=1`, and a Redis visibility timeout
larger than the lease.

## Observability

`GET /metrics` (Prometheus text, bearer `METRICS_TOKEN`) is computed from the `review_jobs` table, so it is correct
across API/worker restarts. It exposes aggregate numbers only (no ids, repository names or error text):

| Metric | Meaning |
| :--- | :--- |
| `revora_review_jobs{status}` | Jobs by status (`queued`, `processing`, `completed`, `failed`, `dead_letter`, `cancelled`). |
| `revora_review_queue_depth` | `queued + processing`. |
| `revora_review_queue_oldest_age_seconds` | Age of the oldest queued job that is due to run. |
| `revora_review_jobs_stale_processing` | Processing jobs with an expired lease (a worker likely died). |
| `revora_review_job_attempts_24h`, `revora_review_job_retries_24h` | Attempt and retry volume. |
| `revora_review_job_duration_seconds` | Histogram of jobs completed in the last 24 hours. |

Suggested alerts: `revora_review_queue_depth > 50` for 10m; `revora_review_queue_oldest_age_seconds > 600`;
`revora_review_jobs{status="dead_letter"}` increasing; `revora_review_jobs_stale_processing > 0` for 5m (beat or workers down).

`GET /api/v1/reviews/jobs/{id}/status` returns `status`, `attempt_count`, `max_attempts`, `error_code`, a
sanitized `error_message`, `status_detail` (for example "Retrying in 40s (attempt 2/5)"), `next_retry_at` and
`dead_lettered_at`. `error_code` is one of `timeout`, `upstream_error`, `publish_failed`, `lease_expired`,
`not_found`, `invalid_job`, `internal_error`. Raw exception text, stack traces and provider output are never stored in
the job, notifications or logs.

## Rollout

1. Deploy the migration `0007_durable_review_jobs` (`alembic upgrade head`; `AUTO_MIGRATE=true` does this on API start).
   It adds nullable or defaulted columns, creates `review_publications`, and adds the unique constraint on
   `reviews(pull_request_id, commit_sha)`. **Before adding the constraint it merges duplicate reviews for the same
   commit into the newest one**, moving their jobs and findings onto it. Take a database backup first.
2. Deploy workers and the new `beat-*` service with `USE_CELERY=true` (all hosted compose files set it).
3. Deploy the API.
4. Set `METRICS_TOKEN` and point Prometheus at `/metrics`.

Old workers and API versions keep working against the new schema during rollout. A job left `processing` by
an old worker has no lease and is treated as stale after one lease period.

### Rollback

`alembic downgrade 0006_notification_foundation` drops the new columns, the ledger table and the unique constraint.
Duplicate reviews merged by the upgrade are not restored.

## Runbook

| Symptom | Action |
| :--- | :--- |
| Jobs stay `queued` | Check that `beat` and at least one `worker` are running and that Redis is reachable. |
| `dead_letter` jobs | Read `error_code` from the status endpoint. Fix the cause, then retry with `POST /api/v1/reviews/jobs/{job_id}/retry` (admin or member; also the **Retry review job** button on the PR page). This creates a new job for the same review; the GitHub ledger prevents re-posting anything already published. The retry returns 409 if the job is not `failed`/`dead_letter`, a newer job exists, or the PR head has moved on (trigger a review of the latest commit instead). Each retry is audit-logged as `REVIEW_JOB_RETRIED`. |
| `publish_failed` repeats | GitHub is rejecting or unreachable. Check the installation and permissions. |
| `lease_expired` repeats | Review runs longer than the lease or workers are being killed (OOM). Check worker memory and the time limits. |

## Known limitations

- The sweeper recovers a dead worker only after its lease expires (default 15 minutes).
- A review that cannot be verified on GitHub after an ambiguous earlier attempt is retried instead of re-posted,
  so a permanently failing GitHub list-reviews call keeps such a job retrying until it dead-letters.
