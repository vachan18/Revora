"""Repository Service."""

from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.repository import Repository
from app.models.review_configuration import ReviewConfiguration
from app.repositories.repo_repository import RepoRepository
from app.schemas.repository import RepositoryCreate, RepositoryUpdate
from app.services.audit_service import AuditService


class RepositoryService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo_repo = RepoRepository(session)

    async def get_by_id(self, repo_id: str) -> Repository:
        repo = await self.repo_repo.get_by_id(repo_id)
        if not repo:
            raise NotFoundError("Repository", repo_id)
        return repo

    async def create_repository(self, data: RepositoryCreate) -> Repository:
        existing = await self.repo_repo.get_by_full_name(data.full_name)
        if existing:
            raise ConflictError(f"Repository '{data.full_name}' already exists.")

        repo = Repository(
            github_repo_id=data.github_repo_id,
            organization_id=data.organization_id,
            installation_id=data.installation_id,
            name=data.name,
            full_name=data.full_name,
            owner_login=data.owner_login,
            is_private=data.is_private,
            default_branch=data.default_branch,
            is_active=data.is_active,
        )
        created = await self.repo_repo.create(repo)

        # Create default review configuration
        config = ReviewConfiguration(
            repository_id=created.id,
            auto_review_enabled=True,
            rules_profile="strict",
            min_severity_to_comment="low",
            max_files_limit=100,
        )
        self.session.add(config)
        await self.session.commit()

        # Audit log repository creation
        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="REPO_INSTALLED",
            resource_type="repository",
            resource_id=created.id,
            organization_id=created.organization_id,
            details={"full_name": created.full_name, "is_private": created.is_private},
        )

        return created

    async def update_repository(self, repo_id: str, data: RepositoryUpdate) -> Repository:
        repo = await self.get_by_id(repo_id)
        if data.is_active is not None:
            repo.is_active = data.is_active
        if data.default_branch is not None:
            repo.default_branch = data.default_branch
        updated = await self.repo_repo.update(repo)

        audit_service = AuditService(self.session)
        await audit_service.record_event(
            action="REPO_UPDATED",
            resource_type="repository",
            resource_id=updated.id,
            organization_id=updated.organization_id,
            details={"is_active": updated.is_active, "default_branch": updated.default_branch},
        )
        return updated

    async def list_repositories(
        self,
        organization_id: Optional[str] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[Repository], int]:
        filters = {}
        if organization_id:
            filters["organization_id"] = organization_id
        if is_active is not None:
            filters["is_active"] = is_active
        return await self.repo_repo.list(skip=skip, limit=limit, **filters)

