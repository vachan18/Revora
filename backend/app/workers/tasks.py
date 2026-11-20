"""Celery Background Worker Tasks."""

import asyncio
import logging
import uuid
from typing import Any, Dict, Optional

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
def prune_expired_webhook_deliveries_task(days: int = 30) -> int:
    """Periodic maintenance task deleting webhook delivery logs older than retention period (Issue #53)."""
    logger.info(f"Running automated webhook delivery retention pruning (retention: {days} days)...")

    async def _execute() -> int:
        from app.core.database import AsyncSessionLocal
        from app.repositories.webhook_repository import WebhookRepository

        async with AsyncSessionLocal() as session:
            repo = WebhookRepository(session)
            return await repo.prune_expired_webhook_deliveries(days=days)

    try:
        deleted_count = asyncio.run(_execute())
        logger.info(f"Webhook retention cleanup completed. Deleted {deleted_count} expired deliveries.")
        return deleted_count
    except Exception as exc:
        logger.error(f"Failed to prune expired webhook deliveries: {exc}", exc_info=True)
        return 0


@celery_app.task
def prune_expired_notifications_task(retention_days: int = 90, prune_days: int = 180) -> Dict[str, Any]:
    """Periodic maintenance task enforcing notification retention & soft-archival policy (Issue #96)."""
    logger.info(f"Running automated notification retention pruning (retention: {retention_days}d, prune: {prune_days}d)...")

    async def _execute() -> Dict[str, Any]:
        from app.core.database import AsyncSessionLocal
        from app.workers.notification_cleanup import NotificationRetentionManager

        async with AsyncSessionLocal() as session:
            manager = NotificationRetentionManager(session)
            return await manager.execute_retention_cycle(retention_days=retention_days, prune_days=prune_days)

    try:
        results = asyncio.run(_execute())
        logger.info(f"Notification retention completed: {results}")
        return results
    except Exception as exc:
        logger.error(f"Failed to execute notification retention cycle: {exc}", exc_info=True)
        return {"error": str(exc)}


@celery_app.task
def dispatch_daily_review_digests_task() -> Dict[str, Any]:
    """Periodic task dispatching daily review summary digests to subscribed users (Issue #96)."""
    logger.info("Executing daily review summary digest dispatch...")

    async def _execute() -> Dict[str, Any]:
        from sqlalchemy import select

        from app.core.database import AsyncSessionLocal
        from app.models.notification_preference import NotificationPreference
        from app.models.user import User
        from app.services.digest_service import DigestService

        async with AsyncSessionLocal() as session:
            service = DigestService(session)
            # Find users with daily digest enabled
            stmt = (
                select(User)
                .join(NotificationPreference, User.id == NotificationPreference.user_id)
                .where(
                    NotificationPreference.email_notifications_enabled.is_(True),
                    NotificationPreference.email_daily_digest.is_(True),
                    User.is_active.is_(True),
                )
            )
            users = (await session.execute(stmt)).scalars().all()
            sent = 0
            failed = 0
            for user in users:
                res = await service.send_user_digest(user, period_label="Daily Summary", days_window=1)
                if res.get("status") == "delivered":
                    sent += 1
                elif res.get("status") == "failed":
                    failed += 1

            return {"total_users": len(users), "sent": sent, "failed": failed}

    try:
        summary = asyncio.run(_execute())
        logger.info(f"Digest dispatch completed: {summary}")
        return summary
    except Exception as exc:
        logger.error(f"Daily digest dispatch failed: {exc}", exc_info=True)
        return {"error": str(exc)}
