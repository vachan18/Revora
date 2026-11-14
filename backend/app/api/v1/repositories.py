"""Repository API."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    PaginationParams,
    check_rate_limit,
    get_current_session,
    require_role,
    verify_repository_access,
)
from app.core.database import get_db
from app.core.security import Role
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.repository import RepositoryCreate, RepositoryRead, RepositoryUpdate
from app.services.repository_service import RepositoryService

router = APIRouter(prefix="/repositories", tags=["Repositories"], dependencies=[Depends(check_rate_limit)])


@router.get("", response_model=PaginatedResponse[RepositoryRead], status_code=status.HTTP_200_OK)
async def list_repositories(
    pagination: PaginationParams = Depends(),
    is_active: Optional[bool] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[RepositoryRead]:
    service = RepositoryService(db)
    items, total = await service.list_repositories(
        organization_id=current_session.organization_id,
        is_active=is_active,
        skip=pagination.skip,
        limit=pagination.limit,
    )
    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 1
    return PaginatedResponse(
        items=[RepositoryRead.model_validate(r) for r in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
async def create_repository(
    payload: RepositoryCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> RepositoryRead:
    if current_session.organization_id:
        payload.organization_id = current_session.organization_id
    service = RepositoryService(db)
    repo = await service.create_repository(payload)
    return RepositoryRead.model_validate(repo)


@router.get("/{repository_id}", response_model=RepositoryRead, status_code=status.HTTP_200_OK)
async def get_repository(
    repository_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> RepositoryRead:
    repo = await verify_repository_access(repository_id, current_session, db)
    return RepositoryRead.model_validate(repo)


@router.patch("/{repository_id}", response_model=RepositoryRead, status_code=status.HTTP_200_OK)
async def update_repository(
    repository_id: str,
    payload: RepositoryUpdate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> RepositoryRead:
    await verify_repository_access(repository_id, current_session, db)
    service = RepositoryService(db)
    repo = await service.update_repository(repository_id, payload)
    return RepositoryRead.model_validate(repo)

