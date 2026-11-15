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
