"""Repository Repository."""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repository import Repository
from app.repositories.base import BaseRepository


class RepoRepository(BaseRepository[Repository]):
    def __init__(self, session: AsyncSession):
        super().__init__(Repository, session)

    async def get_by_full_name(self, full_name: str) -> Optional[Repository]:
        stmt = select(Repository).where(Repository.full_name == full_name)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()


RepositoryRepository = RepoRepository

