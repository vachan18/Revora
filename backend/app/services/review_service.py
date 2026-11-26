"""Review and Review Job Service."""

from typing import List, Optional, Tuple

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models.pull_request import PullRequest
from app.models.review import Review
from app.models.review_job import ReviewJob
from app.repositories.review_repository import ReviewRepository
from app.schemas.review import ReviewCreate

RETRYABLE_JOB_STATUSES = ("failed", "dead_letter")


class ReviewService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.review_repo = ReviewRepository(session)

    async def get_by_id(self, review_id: str) -> Review:
        review = await self.review_repo.get_with_findings(review_id)
        if not review:
            raise NotFoundError("Review", review_id)
        return review

    async def ensure_review_and_job(
        self,
        *,
        pull_request_id: str,
        repository_id: str,
        commit_sha: str,
        triggered_by_user_id: Optional[str] = None,
        rerun_completed: bool = True,
    ) -> Tuple[Review, Optional[ReviewJob], bool]:
        """Return the review for (pull request, commit) and an active job for it.

        Idempotent: an existing review is reused (the table has a unique constraint on
        pull_request_id + commit_sha) and an already queued/processing job is returned
        instead of creating a duplicate. The bool is True when a new job was created.

        With ``rerun_completed=False`` (webhook redelivery) an already completed review yields
        ``(review, None, False)`` instead of a new job.
        """
        review = await self._get_review(pull_request_id, commit_sha)
        if review is None:
            review = Review(
                pull_request_id=pull_request_id,
                repository_id=repository_id,
                commit_sha=commit_sha,
                triggered_by_user_id=triggered_by_user_id,
                status="pending",
            )
            try:
                async with self.session.begin_nested():
                    self.session.add(review)
                    await self.session.flush()
            except IntegrityError:
                # Lost a creation race against a concurrent request; reuse the winner's review.
                review = await self._get_review(pull_request_id, commit_sha)
                if review is None:
                    raise

        active_job = (
            await self.session.execute(
                select(ReviewJob)
                .where(ReviewJob.review_id == review.id, ReviewJob.status.in_(("queued", "processing")))
                .order_by(ReviewJob.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if active_job is not None:
            await self.session.commit()
            return review, active_job, False

        if review.status == "completed" and not rerun_completed:
            await self.session.commit()
            return review, None, False
        if review.status in ("completed", "failed"):
            review.status = "pending"
        job = ReviewJob(
            repository_id=repository_id,
            pull_request_id=pull_request_id,
            review_id=review.id,
            status="queued",
            attempt_count=0,
            max_attempts=settings.REVIEW_JOB_MAX_ATTEMPTS,
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        await self.session.refresh(review)
        return review, job, True

    async def retry_job(self, job: ReviewJob, *, triggered_by_user_id: Optional[str] = None) -> ReviewJob:
        """Create a fresh job for the review behind a ``failed``/``dead_letter`` job (Issue #182).

        The old job is left untouched as history. The new job reuses the same review, so the
        GitHub publication ledger keyed on that review prevents re-posting published output.
        The caller is responsible for authorization and for dispatching the returned job.
        """
        if job.status not in RETRYABLE_JOB_STATUSES:
            raise ConflictError(
                f"Review job is '{job.status}'; only failed or dead-lettered jobs can be retried."
            )
        if job.review_id is None:
            raise ConflictError("The review for this job no longer exists; trigger a new review instead.")

        # Row lock serializes concurrent retries of the same review (no-op on SQLite).
        review = (
            await self.session.execute(select(Review).where(Review.id == job.review_id).with_for_update())
        ).scalar_one_or_none()
        if review is None:
            raise ConflictError("The review for this job no longer exists; trigger a new review instead.")

        pr = await self.session.get(PullRequest, job.pull_request_id)
        if review.status == "superseded" or pr is None or pr.head_sha != review.commit_sha:
            raise ConflictError(
                "This review is for an outdated commit; trigger a review of the latest commit instead."
            )

        newer_job = (
            await self.session.execute(
                select(ReviewJob.id)
                .where(
                    ReviewJob.review_id == review.id,
                    ReviewJob.id != job.id,
                    or_(
                        ReviewJob.status.in_(("queued", "processing")),
                        ReviewJob.created_at > job.created_at,
                    ),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if newer_job is not None:
            raise ConflictError("A newer job already exists for this review; retry that job instead.")

        _review, new_job, created = await self.ensure_review_and_job(
            pull_request_id=job.pull_request_id,
            repository_id=job.repository_id,
            commit_sha=review.commit_sha,
            triggered_by_user_id=triggered_by_user_id,
            rerun_completed=True,
        )
        if new_job is None or not created:
            raise ConflictError("A job for this review is already queued or running.")
        return new_job

    async def _get_review(self, pull_request_id: str, commit_sha: str) -> Optional[Review]:
        return (
            await self.session.execute(
                select(Review).where(Review.pull_request_id == pull_request_id, Review.commit_sha == commit_sha)
            )
        ).scalar_one_or_none()

    async def create_review_and_job(self, data: ReviewCreate) -> Tuple[Review, ReviewJob]:
        review, job, _ = await self.ensure_review_and_job(
            pull_request_id=data.pull_request_id,
            repository_id=data.repository_id,
            commit_sha=data.commit_sha,
            triggered_by_user_id=data.triggered_by_user_id,
        )
        assert job is not None  # rerun_completed defaults to True
        return review, job

    async def list_reviews(
        self,
        pull_request_id: Optional[str] = None,
        organization_id: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[Review], int]:
        return await self.review_repo.list_reviews(
            pull_request_id=pull_request_id,
            organization_id=organization_id,
            skip=skip,
            limit=limit,
        )

