"""Findings API."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import PaginationParams, check_rate_limit, get_current_session, require_role
from app.core.database import get_db
from app.core.security import Role
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.finding import FindingCreate, FindingRead, FindingUpdate
from app.services.finding_service import FindingService

router = APIRouter(prefix="/findings", tags=["Findings"], dependencies=[Depends(check_rate_limit)])


@router.get("", response_model=PaginatedResponse[FindingRead], status_code=status.HTTP_200_OK)
async def list_findings(
    pagination: PaginationParams = Depends(),
    repository_id: Optional[str] = Query(None),
    review_id: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    is_resolved: Optional[bool] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[FindingRead]:
    service = FindingService(db)
    items, total = await service.list_findings(
        repository_id=repository_id,
        review_id=review_id,
        severity=severity,
        category=category,
        is_resolved=is_resolved,
        skip=pagination.skip,
        limit=pagination.limit,
    )
    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 1
    return PaginatedResponse(
        items=[FindingRead.model_validate(f) for f in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=FindingRead, status_code=status.HTTP_201_CREATED)
async def create_finding(
    payload: FindingCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> FindingRead:
    service = FindingService(db)
    finding = await service.create_finding(payload)
    return FindingRead.model_validate(finding)


@router.get("/{finding_id}", response_model=FindingRead, status_code=status.HTTP_200_OK)
async def get_finding(
    finding_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> FindingRead:
    service = FindingService(db)
    finding = await service.get_by_id(finding_id)
    return FindingRead.model_validate(finding)


@router.patch("/{finding_id}", response_model=FindingRead, status_code=status.HTTP_200_OK)
async def update_finding(
    finding_id: str,
    payload: FindingUpdate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> FindingRead:
    service = FindingService(db)
    finding = await service.update_finding(finding_id, payload)
    return FindingRead.model_validate(finding)

