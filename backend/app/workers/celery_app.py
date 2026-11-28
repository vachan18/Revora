"""Celery Worker Configuration."""

from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_init

from app.core.config import settings
from app.core.error_tracking import init_error_tracking

DAILY_TASK_EXPIRES_SECONDS = 3600

celery_app = Celery(
    "revora_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 min hard limit for ordinary tasks; review jobs override per task
    task_soft_time_limit=240,  # 4 min soft limit for ordinary tasks
    # Durability (Issue #113): acknowledge only after the task finishes, and redeliver if the worker dies.
    # Redelivery is safe because the job runner claims jobs atomically and publication is idempotent.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    # The Redis visibility timeout must exceed the longest task, otherwise a healthy long task is redelivered.
    # It follows the hard time limit, not the lease: the lease is short and renewed by a heartbeat (Issue #183).
    broker_transport_options={"visibility_timeout": settings.REVIEW_JOB_HARD_TIME_LIMIT_SECONDS + 300},
    # Exactly one beat process may run (see docs/operations/periodic-maintenance.md). Daily entries expire
    # after an hour so a broker backlog does not fire a stale run late; every task is safe to run twice.
    beat_schedule={
        "recover-stale-review-jobs": {
            "task": "app.workers.tasks.recover_stale_review_jobs_task",
            "schedule": float(settings.REVIEW_JOB_SWEEP_INTERVAL_SECONDS),
        },
        "prune-expired-webhook-deliveries": {
            "task": "app.workers.tasks.prune_expired_webhook_deliveries_task",
            "schedule": crontab(minute=15, hour=settings.WEBHOOK_PRUNE_HOUR_UTC),
            "options": {"expires": DAILY_TASK_EXPIRES_SECONDS},
        },
        "prune-expired-notifications": {
            "task": "app.workers.tasks.prune_expired_notifications_task",
            "schedule": crontab(minute=45, hour=settings.NOTIFICATION_PRUNE_HOUR_UTC),
            "options": {"expires": DAILY_TASK_EXPIRES_SECONDS},
        },
        # Always scheduled; the task itself is a no-op unless DIGEST_DISPATCH_ENABLED is true.
        "dispatch-daily-review-digests": {
            "task": "app.workers.tasks.dispatch_daily_review_digests_task",
            "schedule": crontab(minute=0, hour=settings.DIGEST_DISPATCH_HOUR_UTC),
            "options": {"expires": DAILY_TASK_EXPIRES_SECONDS},
        },
        # Runs every day with a per-ISO-week claim: one digest per week (normally Monday), and a missed or failed
        # Monday is caught up the next day. Also a no-op unless DIGEST_DISPATCH_ENABLED is true.
        "dispatch-weekly-review-digests": {
            "task": "app.workers.tasks.dispatch_weekly_review_digests_task",
            "schedule": crontab(minute=5, hour=settings.DIGEST_DISPATCH_HOUR_UTC),
            "options": {"expires": DAILY_TASK_EXPIRES_SECONDS},
        },
    },
)


@worker_init.connect
def _init_worker_error_tracking(**_kwargs) -> None:
    init_error_tracking("worker")
