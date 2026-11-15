"""Pull Request Service."""

from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.pull_request import PullRequest
from app.models.pull_request_file import PullRequestFile
from app.repositories.pr_repository import PullRequestRepository
from app.schemas.pull_request import PullRequestCreate, PullRequestUpdate


class PullRequestService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.pr_repo = PullRequestRepository(session)

    async def get_by_id(self, pr_id: str) -> PullRequest:
        pr = await self.pr_repo.get_by_id(pr_id)
        if not pr:
            raise NotFoundError("PullRequest", pr_id)
        return pr

    async def get_by_repo_and_number(self, repo_id: str, pr_number: int) -> PullRequest:
        pr = await self.pr_repo.get_by_repo_and_number(repo_id, pr_number)
        if not pr:
            raise NotFoundError("PullRequest", f"{repo_id}#{pr_number}")
        return pr

    async def create_pull_request(self, data: PullRequestCreate) -> PullRequest:
        existing = await self.pr_repo.get_by_repo_and_number(data.repository_id, data.pr_number)
        if existing:
            raise ConflictError(f"PR #{data.pr_number} already exists for this repository.")

        pr = PullRequest(
            repository_id=data.repository_id,
            github_pr_id=data.github_pr_id,
            pr_number=data.pr_number,
            title=data.title,
            author_login=data.author_login,
            source_branch=data.source_branch,
            target_branch=data.target_branch,
            state=data.state,
            head_sha=data.head_sha,
            base_sha=data.base_sha,
            diff_url=data.diff_url,
            created_in_github_at=data.created_in_github_at,
        )
        return await self.pr_repo.create(pr)

    async def update_pull_request(self, pr_id: str, data: PullRequestUpdate) -> PullRequest:
        pr = await self.get_by_id(pr_id)
        if data.title is not None:
            pr.title = data.title
        if data.state is not None:
            pr.state = data.state
        if data.head_sha is not None:
            pr.head_sha = data.head_sha
        if data.base_sha is not None:
            pr.base_sha = data.base_sha
        return await self.pr_repo.update(pr)

    async def list_pull_requests(
        self,
        repository_id: Optional[str] = None,
        organization_id: Optional[str] = None,
        state: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[PullRequest], int]:
        return await self.pr_repo.list_pull_requests(
            repository_id=repository_id,
            organization_id=organization_id,
            state=state,
            skip=skip,
            limit=limit,
        )

    async def list_files_for_pr(self, pr_id: str) -> List[PullRequestFile]:
        stmt = select(PullRequestFile).where(PullRequestFile.pull_request_id == pr_id)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

