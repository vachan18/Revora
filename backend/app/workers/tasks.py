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
