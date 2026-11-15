"""Pull Request API."""

from typing import List, Optional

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
from app.schemas.pull_request import (
    PullRequestCreate,
    PullRequestFileRead,
    PullRequestRead,
    PullRequestUpdate,
)
from app.services.pull_request_service import PullRequestService

router = APIRouter(prefix="/pull-requests", tags=["Pull Requests"], dependencies=[Depends(check_rate_limit)])


@router.get("", response_model=PaginatedResponse[PullRequestRead], status_code=status.HTTP_200_OK)
async def list_pull_requests(
    pagination: PaginationParams = Depends(),
    repository_id: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[PullRequestRead]:
    if repository_id:
        await verify_repository_access(repository_id, current_session, db)

    service = PullRequestService(db)
    items, total = await service.list_pull_requests(
        repository_id=repository_id,
        organization_id=current_session.organization_id,
        state=state,
        skip=pagination.skip,
        limit=pagination.limit,
    )
    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 1
    return PaginatedResponse(
        items=[PullRequestRead.model_validate(pr) for pr in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=PullRequestRead, status_code=status.HTTP_201_CREATED)
async def create_pull_request(
    payload: PullRequestCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> PullRequestRead:
    await verify_repository_access(payload.repository_id, current_session, db)
    service = PullRequestService(db)
    pr = await service.create_pull_request(payload)
    return PullRequestRead.model_validate(pr)


@router.get("/{pull_request_id}", response_model=PullRequestRead, status_code=status.HTTP_200_OK)
async def get_pull_request(
    pull_request_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PullRequestRead:
    service = PullRequestService(db)
    pr = await service.get_by_id(pull_request_id)
    await verify_repository_access(pr.repository_id, current_session, db)
    return PullRequestRead.model_validate(pr)


@router.patch("/{pull_request_id}", response_model=PullRequestRead, status_code=status.HTTP_200_OK)
async def update_pull_request(
    pull_request_id: str,
    payload: PullRequestUpdate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> PullRequestRead:
    service = PullRequestService(db)
    pr = await service.get_by_id(pull_request_id)
    await verify_repository_access(pr.repository_id, current_session, db)
    pr = await service.update_pull_request(pull_request_id, payload)
    return PullRequestRead.model_validate(pr)


@router.get("/{pull_request_id}/files", response_model=List[PullRequestFileRead], status_code=status.HTTP_200_OK)
async def list_pull_request_files(
    pull_request_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[PullRequestFileRead]:
    service = PullRequestService(db)
    pr = await service.get_by_id(pull_request_id)
    await verify_repository_access(pr.repository_id, current_session, db)
    files = await service.list_files_for_pr(pull_request_id)
    return [PullRequestFileRead.model_validate(f) for f in files]

