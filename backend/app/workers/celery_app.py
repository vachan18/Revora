"""Celery Worker Configuration."""

from celery import Celery
from celery.signals import worker_init

from app.core.config import settings
from app.core.error_tracking import init_error_tracking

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
    broker_transport_options={"visibility_timeout": settings.REVIEW_JOB_LEASE_SECONDS + 300},
    beat_schedule={
        "recover-stale-review-jobs": {
            "task": "app.workers.tasks.recover_stale_review_jobs_task",
            "schedule": float(settings.REVIEW_JOB_SWEEP_INTERVAL_SECONDS),
        },
    },
)


@worker_init.connect
def _init_worker_error_tracking(**_kwargs) -> None:
    init_error_tracking("worker")
