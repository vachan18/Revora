"""Single entry point for starting background review execution (Issue #113).

Hosted environments (uat/staging/production) always use Celery: ``settings`` refuses to start
without ``USE_CELERY``. If the broker is unreachable the job simply stays ``queued`` in the database
and the periodic sweeper (``recover_stale_review_jobs_task``) dispatches it later, so a job is never lost
just because the API could not reach Redis at request time.

Development and test (``USE_CELERY=false``) run the job in a process-local asyncio task. That path is
NOT durable across restarts and is intentionally unavailable in hosted environments.
"""

import asyncio
import uuid
from typing import Set

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.review_job import ReviewJob
from app.services.review_job_runner import utcnow

# Strong references: the event loop only keeps weak references to tasks, so an unreferenced
# fire-and-forget task can be garbage-collected before it finishes.
_local_tasks: Set["asyncio.Task[None]"] = set()


async def _run_local(job_id: str) -> None:
    from app.core.database import AsyncSessionLocal
    from app.services.github_review_publisher import GitHubReviewPublisher

    try:
        async with AsyncSessionLocal() as session:
            await GitHubReviewPublisher(session).execute_review_job(job_id)
    except Exception as exc:
        # Failure state (retry / dead-letter) is already persisted by the runner.
        logger.error("local_review_job_error job_id=%s error_type=%s", job_id, type(exc).__name__)


async def enqueue_review_job(session: AsyncSession, job_id: str, repository_id: str, pull_request_id: str) -> bool:
    """Hand a queued job to a worker. Returns True if it was handed off, False if left for the sweeper."""
    if not settings.USE_CELERY:
        task = asyncio.create_task(_run_local(job_id))
        _local_tasks.add(task)
        task.add_done_callback(_local_tasks.discard)
        return True

    task_id = str(uuid.uuid4())
    # Record the dispatch before sending so the sweeper can see it; roll the marker back if the send fails.
    await session.execute(
        update(ReviewJob)
        .where(ReviewJob.id == job_id, ReviewJob.status == "queued")
        .values(celery_task_id=task_id, queued_at=utcnow())
        .execution_options(synchronize_session=False)
    )
    await session.commit()
    try:
        from app.workers.tasks import process_review_job

        await asyncio.to_thread(
            process_review_job.apply_async,
            args=[job_id, repository_id, pull_request_id],
            task_id=task_id,
        )
        logger.info("review_job_dispatched job_id=%s", job_id)
        return True
    except Exception as exc:
        logger.warning(
            "review_job_dispatch_failed job_id=%s error_type=%s; left queued for the sweeper",
            job_id,
            type(exc).__name__,
        )
        await session.execute(
            update(ReviewJob)
            .where(ReviewJob.id == job_id, ReviewJob.celery_task_id == task_id)
            .values(celery_task_id=None)
            .execution_options(synchronize_session=False)
        )
        await session.commit()
        return False
