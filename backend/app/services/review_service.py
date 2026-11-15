"""Review and Review Job Service."""

from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.review import Review
from app.models.review_job import ReviewJob
from app.repositories.review_repository import ReviewRepository
from app.schemas.review import ReviewCreate


class ReviewService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.review_repo = ReviewRepository(session)

    async def get_by_id(self, review_id: str) -> Review:
        review = await self.review_repo.get_with_findings(review_id)
        if not review:
            raise NotFoundError("Review", review_id)
        return review

    async def create_review_and_job(self, data: ReviewCreate) -> Tuple[Review, ReviewJob]:
        review = Review(
            pull_request_id=data.pull_request_id,
            repository_id=data.repository_id,
            commit_sha=data.commit_sha,
            triggered_by_user_id=data.triggered_by_user_id,
            status="pending",
        )
        created_review = await self.review_repo.create(review)

        job = ReviewJob(
            repository_id=data.repository_id,
            pull_request_id=data.pull_request_id,
            review_id=created_review.id,
            status="queued",
            attempt_count=0,
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)

        return created_review, job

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

