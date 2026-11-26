# Periodic Maintenance (Celery beat)

Issue #181. This page covers what Celery beat runs on a schedule, how to configure it, and how to check that it works.
The review job sweeper is described in [Durable Review Jobs](./durable-review-jobs.md).

## Schedule

All times are UTC (`timezone="UTC"` in `backend/app/workers/celery_app.py`). Beat reads the hour settings once,
at start-up. Restart beat after changing them.

| Beat entry | Task | When | Effect |
| :--- | :--- | :--- | :--- |
| `recover-stale-review-jobs` | `recover_stale_review_jobs_task` | every `REVIEW_JOB_SWEEP_INTERVAL_SECONDS` (60 s) | Reclaims expired leases and redispatches queued jobs. |
| `prune-expired-webhook-deliveries` | `prune_expired_webhook_deliveries_task` | daily `HH:15`, `HH = WEBHOOK_PRUNE_HOUR_UTC` (02) | Deletes webhook delivery logs older than `WEBHOOK_RETENTION_DAYS` (30). |
| `prune-expired-notifications` | `prune_expired_notifications_task` | daily `HH:45`, `HH = NOTIFICATION_PRUNE_HOUR_UTC` (03) | Archives read notifications older than `NOTIFICATION_RETENTION_DAYS` (90), then deletes archived ones older than `NOTIFICATION_ARCHIVE_PRUNE_DAYS` (180). Security, critical and high notifications are never touched. |
| `dispatch-daily-review-digests` | `dispatch_daily_review_digests_task` | daily `HH:00`, `HH = DIGEST_DISPATCH_HOUR_UTC` (08) | Emails the daily review digest. **No-op unless `DIGEST_DISPATCH_ENABLED=true`.** |

The three daily entries carry `expires=3600`. If the broker is down at the scheduled time, the run is dropped
after an hour instead of firing late, and the next day's run catches up.

Every task is safe to run twice:

- Both prune tasks delete or archive by age, so a second run on the same day changes nothing.
- The digest task claims each user before sending (see below).

## Exactly one beat instance

Beat has no leader election. Two beat processes would schedule every entry twice. The deployment prevents that:

- Each hosted compose file (`infrastructure/docker-compose.{uat,prod,prod.example}.yml`) defines one `beat-*` service
  with a fixed `container_name` and `deploy.replicas: 1`. `docker compose up --scale beat-uat=2` fails because the
  container name is taken.
- Never run `celery beat` inside a worker (`celery worker -B`) or a second host against the same Redis.
- Even with a duplicate beat, digests are not sent twice (per-user daily claim) and pruning is idempotent.
  The only cost is wasted work.

The local `infrastructure/docker-compose.yml` has no beat service. Local development runs `USE_CELERY=false`.
Call the tasks manually (see the runbook below) to exercise them.

## Daily digest

### Who receives it

These users are selected:

- `User.is_active`
- A `notification_preferences` row with `email_notifications_enabled`, `email_daily_digest` and
  `digest_frequency = 'daily'`

Users who chose `weekly` or `off` are not sent the daily digest. Weekly digests are not built yet; that is a follow-up.

### At most one per user per UTC day

`notification_preferences.last_digest_sent_at` (migration `0008_digest_last_sent_at`) is the dedupe marker.
For each user, `DigestService.dispatch_daily_digests` works like this:

1. Claims the user with a single conditional `UPDATE … SET last_digest_sent_at = now WHERE user_id = :id AND
   (last_digest_sent_at IS NULL OR last_digest_sent_at < <start of today UTC>)`, and commits. Only one run can win.
2. Sends the digest.
3. If the email provider cleanly reports a failure (nothing was sent), restores the previous marker. The next run
   then retries that user.

Delivery is **at most once**. If the worker dies, or an exception is raised, between claiming and the end of the
send, the claim is kept and that user gets no digest that day. The email may already have gone out (for example,
the audit write after sending failed), so retrying could send it twice. Such users are counted in `failed` and logged
as `digest_send_error user_id=… error_type=…`. This is the right trade-off for email: a missing digest is better than
a duplicate one.

### Safety switches

- `DIGEST_DISPATCH_ENABLED` defaults to `false` everywhere. The task logs `digest_dispatch_disabled` and returns
  `{"skipped": "disabled"}`.
- In hosted environments (`uat`, `staging`, `prod`, `production`), the task refuses to run when the effective email
  provider is the in-memory mock. That happens when `EMAIL_PROVIDER` is unset, or is `smtp` without `SMTP_HOST`.
  It logs `digest_dispatch_no_email_provider` and returns `{"skipped": "no_email_provider"}`. This way users are never
  marked as served while nobody actually receives mail.

## Configuration

Workers run the tasks, so they need the retention, digest and email variables. Beat only needs the hour variables.
In compose, each variable is read from a `UAT_`- or `PROD_`-prefixed host variable, e.g. `UAT_DIGEST_DISPATCH_ENABLED`.

| Variable | Service | Default | Notes |
| :--- | :--- | :--- | :--- |
| `WEBHOOK_PRUNE_HOUR_UTC` | beat | `2` | 0–23 |
| `NOTIFICATION_PRUNE_HOUR_UTC` | beat | `3` | 0–23 |
| `DIGEST_DISPATCH_HOUR_UTC` | beat | `8` | 0–23 |
| `WEBHOOK_RETENTION_DAYS` | worker | `30` | ≥ 1 |
| `NOTIFICATION_RETENTION_DAYS` | worker | `90` | ≥ 1 |
| `NOTIFICATION_ARCHIVE_PRUNE_DAYS` | worker | `180` | ≥ `NOTIFICATION_RETENTION_DAYS` |
| `DIGEST_DISPATCH_ENABLED` | worker | `false` | Explicit opt-in. |
| `EMAIL_PROVIDER`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | worker | `mock`, unset, `587`, unset, unset, `notifications@revora.dev` | Needed for real digest delivery. |
| `FRONTEND_URL` | worker | per environment | Link target inside the digest email. |

Invalid values (an hour outside 0–23, retention < 1, prune window shorter than the archive window) stop the app
at start-up.

## Rollout

1. Deploy with the migration (`alembic upgrade head` adds `last_digest_sent_at`) and restart `worker-*` and `beat-*`.
   Pruning starts immediately. The digest stays off.
2. **UAT:** check pruning on the next day (see below).
3. **UAT digest:** set `UAT_EMAIL_PROVIDER=smtp`, `UAT_SMTP_*` and `UAT_DIGEST_DISPATCH_ENABLED=true`, then restart
   `worker-uat`. Trigger a run manually. Confirm one email per subscribed test user. Run it again and confirm
   `sent=0 skipped_already_sent=N`.
4. **Prod:** only after step 3 is signed off, set `PROD_EMAIL_PROVIDER`, `PROD_SMTP_*` and
   `PROD_DIGEST_DISPATCH_ENABLED=true`, then restart `worker-prod`.

To turn digests off again, set `*_DIGEST_DISPATCH_ENABLED=false` and restart the worker.

## Runbook

Log lines (JSON logs in hosted environments) to check after each scheduled time:

| Log message | Meaning |
| :--- | :--- |
| `webhook_retention_prune deleted=N days=30` | Webhook pruning ran. |
| `notification_retention_prune archived=N pruned=M …` | Notification retention ran. An audit row `notification.retention_prune_executed` is also written. |
| `digest_dispatch total_users=N sent=S failed=F skipped_already_sent=K` | Digest ran. |
| `digest_dispatch_disabled` | Digest flag is off (expected until rollout). |
| `digest_dispatch_no_email_provider` | Flag is on but SMTP is not configured. Fix `*_SMTP_HOST`. |
| `*_error error_type=…` | The task failed. Only the exception type is logged. Check the worker/DB health. |

Run a task by hand (from the worker container):

```bash
celery -A app.workers.celery_app call app.workers.tasks.prune_expired_webhook_deliveries_task
celery -A app.workers.celery_app call app.workers.tasks.prune_expired_notifications_task
celery -A app.workers.celery_app call app.workers.tasks.dispatch_daily_review_digests_task
```

To confirm beat has the entries, look at beat's start-up log. With `-l info`, each due entry is logged as
`Scheduler: Sending due task <entry>` at its scheduled time.

The beat schedule state file is `/tmp/celerybeat-schedule` inside the container and is not persisted. After a
restart, beat starts fresh and runs each daily entry at its next scheduled time. It does not catch up on runs
missed while it was down.
