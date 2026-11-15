"""Pull Request Repository."""

from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pull_request import PullRequest
from app.repositories.base import BaseRepository


class PullRequestRepository(BaseRepository[PullRequest]):
    def __init__(self, session: AsyncSession):
        super().__init__(PullRequest, session)

    async def get_by_repo_and_number(self, repository_id: str, pr_number: int) -> Optional[PullRequest]:
        stmt = select(PullRequest).where(
            PullRequest.repository_id == repository_id,
            PullRequest.pr_number == pr_number,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_pull_requests(
        self,
        repository_id: Optional[str] = None,
        organization_id: Optional[str] = None,
        state: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[PullRequest], int]:
        from app.models.repository import Repository

        query = select(PullRequest)
        if repository_id:
            query = query.where(PullRequest.repository_id == repository_id)
        elif organization_id:
            query = query.join(Repository, PullRequest.repository_id == Repository.id).where(
                Repository.organization_id == organization_id
            )

        if state:
            query = query.where(PullRequest.state == state)

        count_stmt = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        items = list(
            (
                await self.session.execute(
                    query.order_by(PullRequest.created_at.desc()).offset(skip).limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return items, total
