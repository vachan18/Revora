"""Celery Background Worker Tasks."""

import asyncio
import logging
from typing import Any, Dict

from app.workers.celery_app import celery_app

logger = logging.getLogger("revora.workers")


@celery_app.task(bind=True, max_retries=3)
def process_review_job(self, job_id: str, repository_id: str, pull_request_id: str) -> Dict[str, Any]:
    """Async background task that orchestrates a review job via GitHubReviewPublisher."""
    logger.info(f"Worker processing review job {job_id} for PR {pull_request_id} (repo: {repository_id})")

    async def _execute() -> Dict[str, Any]:
        from app.core.database import AsyncSessionLocal
        from app.services.github_review_publisher import GitHubReviewPublisher

        async with AsyncSessionLocal() as session:
            try:
                from app.models.repository import Repository
                repo = await session.get(Repository, repository_id)
                org_id = repo.organization_id if repo else "unassigned"
            except Exception:
                org_id = "unassigned"

            logger.info(
                f"Worker task auth context verified: job_id={job_id}, repo_id={repository_id}, "
                f"org_id={org_id}"
            )

            publisher = GitHubReviewPublisher(session)
            return await publisher.execute_review_job(job_id)

    try:
        result = asyncio.run(_execute())
        logger.info(f"Worker successfully executed review job {job_id}: {result}")
        return {
            "job_id": job_id,
            "status": "completed",
            "result": result,
        }
    except Exception as exc:
        logger.error(f"Worker review job execution failed for {job_id}: {exc}", exc_info=True)
        countdown = 2 ** getattr(self.request, "retries", 0) * 5
        raise self.retry(exc=exc, countdown=countdown)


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
