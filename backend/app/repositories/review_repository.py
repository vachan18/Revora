"""Review and Finding Repository."""

from typing import List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.review_job import ReviewJob
from app.repositories.base import BaseRepository


class ReviewRepository(BaseRepository[Review]):
    def __init__(self, session: AsyncSession):
        super().__init__(Review, session)

    async def get_with_findings(self, review_id: str) -> Optional[Review]:
        stmt = (
            select(Review)
            .where(Review.id == review_id)
            .options(selectinload(Review.findings))
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_by_pr(
        self, pull_request_id: str, skip: int = 0, limit: int = 20
    ) -> Tuple[List[Review], int]:
        query = select(Review).where(Review.pull_request_id == pull_request_id)
        count_stmt = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        items = list(
            (
                await self.session.execute(
                    query.order_by(Review.created_at.desc()).offset(skip).limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return items, total


class FindingRepository(BaseRepository[ReviewFinding]):
    def __init__(self, session: AsyncSession):
        super().__init__(ReviewFinding, session)

    async def list_findings(
        self,
        repository_id: Optional[str] = None,
        review_id: Optional[str] = None,
        severity: Optional[str] = None,
        category: Optional[str] = None,
        is_resolved: Optional[bool] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[ReviewFinding], int]:
        query = select(ReviewFinding)
        if repository_id:
            query = query.where(ReviewFinding.repository_id == repository_id)
        if review_id:
            query = query.where(ReviewFinding.review_id == review_id)
        if severity:
            query = query.where(ReviewFinding.severity == severity)
        if category:
            query = query.where(ReviewFinding.category == category)
        if is_resolved is not None:
            query = query.where(ReviewFinding.is_resolved == is_resolved)

        count_stmt = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        items = list(
            (
                await self.session.execute(
                    query.order_by(ReviewFinding.created_at.desc()).offset(skip).limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return items, total

