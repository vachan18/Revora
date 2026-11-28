"""Celery Background Worker Tasks."""

import asyncio
import logging
import uuid
from typing import Any, Dict, Literal, Optional

from app.core.config import settings
from app.workers.celery_app import celery_app

logger = logging.getLogger("revora.workers")


@celery_app.task(
    bind=True,
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=settings.REVIEW_JOB_SOFT_TIME_LIMIT_SECONDS,
    time_limit=settings.REVIEW_JOB_HARD_TIME_LIMIT_SECONDS,
)
def process_review_job(
    self,
    job_id: str,
    repository_id: Optional[str] = None,
    pull_request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute a review job. Safe to deliver more than once.

    Retries, backoff, and dead-lettering are persisted on the job row by the runner (single source of
    truth) and re-dispatched by the sweeper, so this task never raises for a job failure: raising would
    make the broker redeliver on top of the database-driven retry.
    """
    task_id = getattr(self.request, "id", None) or uuid.uuid4().hex
    worker_id = f"celery-{task_id}"
    logger.info("worker_review_job_start job_id=%s task_id=%s", job_id, task_id)

    async def _execute() -> Dict[str, Any]:
        from app.core.database import AsyncSessionLocal
        from app.services.github_review_publisher import GitHubReviewPublisher

        async with AsyncSessionLocal() as session:
            publisher = GitHubReviewPublisher(session)
            return await publisher.execute_review_job(job_id, worker_id=worker_id)

    try:
        result = asyncio.run(_execute())
        logger.info("worker_review_job_done job_id=%s status=%s", job_id, result.get("status"))
        return {"job_id": job_id, "status": result.get("status", "completed"), "result": result}
    except Exception as exc:
        # Failure state was persisted by the publisher/runner. Log only the type: no raw error text.
        logger.error("worker_review_job_error job_id=%s error_type=%s", job_id, type(exc).__name__)
        return {"job_id": job_id, "status": "error", "error_type": type(exc).__name__}


@celery_app.task
def recover_stale_review_jobs_task() -> Dict[str, int]:
    """Periodic sweeper: reclaim expired leases and (re)dispatch queued jobs that have no live task."""

    async def _execute() -> Dict[str, int]:
        from app.core.database import AsyncSessionLocal
        from app.services import review_job_runner as runner
        from app.workers.dispatch import enqueue_review_job

        async with AsyncSessionLocal() as session:
            requeued, dead_lettered = await runner.recover_stale_jobs(session)
            dispatched = 0
            # Without Celery there is no worker to hand jobs to (a local asyncio task would die with this loop).
            dispatchable = await runner.find_dispatchable_jobs(session) if settings.USE_CELERY else []
            for job_id, repo_id, pr_id in dispatchable:
                if await enqueue_review_job(session, job_id, repo_id, pr_id):
                    dispatched += 1
            return {"requeued": requeued, "dead_lettered": dead_lettered, "dispatched": dispatched}

    try:
        summary = asyncio.run(_execute())
        if any(summary.values()):
            logger.info("review_job_sweep %s", summary)
        return summary
    except Exception as exc:
        logger.error("review_job_sweep_error error_type=%s", type(exc).__name__)
        return {"requeued": 0, "dead_lettered": 0, "dispatched": 0, "error": 1}


@celery_app.task
def prune_expired_webhook_deliveries_task(days: Optional[int] = None) -> Dict[str, int]:
    """Daily maintenance: delete webhook delivery logs older than WEBHOOK_RETENTION_DAYS (Issues #53, #181).

    Idempotent: a second run on the same day deletes nothing.
    """
    retention_days = days if days is not None else settings.WEBHOOK_RETENTION_DAYS

    async def _execute() -> int:
        from app.core.database import AsyncSessionLocal
        from app.repositories.webhook_repository import WebhookRepository

        async with AsyncSessionLocal() as session:
            return await WebhookRepository(session).prune_expired_webhook_deliveries(days=retention_days)

    try:
        deleted = asyncio.run(_execute())
        logger.info("webhook_retention_prune deleted=%d days=%d", deleted, retention_days)
        return {"deleted": deleted, "days": retention_days}
    except Exception as exc:
        logger.error("webhook_retention_prune_error error_type=%s", type(exc).__name__)
        return {"deleted": 0, "days": retention_days, "error": 1}


@celery_app.task
def prune_expired_notifications_task(
    retention_days: Optional[int] = None, prune_days: Optional[int] = None
) -> Dict[str, Any]:
    """Daily maintenance: archive, then prune, old non-security notifications (Issues #96, #181).

    Idempotent: a second run on the same day archives and prunes nothing.
    """
    retention = retention_days if retention_days is not None else settings.NOTIFICATION_RETENTION_DAYS
    prune = prune_days if prune_days is not None else settings.NOTIFICATION_ARCHIVE_PRUNE_DAYS

    async def _execute() -> Dict[str, Any]:
        from app.core.database import AsyncSessionLocal
        from app.workers.notification_cleanup import NotificationRetentionManager

        async with AsyncSessionLocal() as session:
            manager = NotificationRetentionManager(session)
            return await manager.execute_retention_cycle(retention_days=retention, prune_days=prune)

    try:
        results = asyncio.run(_execute())
        logger.info(
            "notification_retention_prune archived=%d pruned=%d retention_days=%d prune_days=%d",
            results["soft_archived_count"],
            results["hard_pruned_count"],
            retention,
            prune,
        )
        return results
    except Exception as exc:
        logger.error("notification_retention_prune_error error_type=%s", type(exc).__name__)
        return {"soft_archived_count": 0, "hard_pruned_count": 0, "error": 1}


@celery_app.task
def dispatch_daily_review_digests_task() -> Dict[str, Any]:
    """Daily digest email to daily-frequency users (Issues #96, #181).

    A no-op unless DIGEST_DISPATCH_ENABLED is true. Idempotent per UTC day: each user is claimed atomically
    before sending, so a second run (restart, manual call, duplicate beat) sends nothing more.
    """
    return _run_digest_dispatch("daily")


@celery_app.task
def dispatch_weekly_review_digests_task() -> Dict[str, Any]:
    """Weekly digest email to weekly-frequency users (Issue #200).

    Scheduled every day but idempotent per ISO week (UTC): the first successful run of the week sends it,
    normally Monday, and later runs that week send nothing. A no-op unless DIGEST_DISPATCH_ENABLED is true.
    """
    return _run_digest_dispatch("weekly")


def _run_digest_dispatch(frequency: Literal["daily", "weekly"]) -> Dict[str, Any]:
    if not settings.DIGEST_DISPATCH_ENABLED:
        logger.info("digest_dispatch_disabled frequency=%s", frequency)
        return {"skipped": "disabled"}

    async def _execute() -> Dict[str, int]:
        from app.core.database import AsyncSessionLocal
        from app.services.digest_service import DigestService

        async with AsyncSessionLocal() as session:
            service = DigestService(session, email_provider=email_provider)
            if frequency == "weekly":
                return await service.dispatch_weekly_digests()
            return await service.dispatch_daily_digests()

    try:
        from app.services.email.factory import get_email_provider

        email_provider = get_email_provider()
        if settings.is_hosted and email_provider.provider_name == "mock":
            # The factory silently falls back to the in-memory mock when SMTP is unconfigured. Sending would mark
            # every user as served for the period while nobody receives anything, so refuse instead.
            logger.error(
                "digest_dispatch_no_email_provider frequency=%s environment=%s",
                frequency,
                settings.ENVIRONMENT.lower(),
            )
            return {"skipped": "no_email_provider"}
        summary = asyncio.run(_execute())
        logger.info(
            "digest_dispatch frequency=%s total_users=%d sent=%d failed=%d skipped_already_sent=%d",
            frequency,
            summary["total_users"],
            summary["sent"],
            summary["failed"],
            summary["skipped_already_sent"],
        )
        return summary
    except Exception as exc:
        logger.error("digest_dispatch_error frequency=%s error_type=%s", frequency, type(exc).__name__)
        return {"total_users": 0, "sent": 0, "failed": 0, "skipped_already_sent": 0, "error": 1}
