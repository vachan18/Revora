"""Pull Request Repository."""

from typing import Optional

from sqlalchemy import select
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

