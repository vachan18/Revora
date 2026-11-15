"""Findings API."""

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
from app.review_engine.static.manager import StaticAnalysisManager
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.finding import FindingCreate, FindingDismissRequest, FindingRead, FindingUpdate
from app.services.finding_service import FindingService

router = APIRouter(prefix="/findings", tags=["Findings"], dependencies=[Depends(check_rate_limit)])


@router.get("/security/metrics", status_code=status.HTTP_200_OK)
async def get_security_metrics(
    repository_id: Optional[str] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Aggregated security metrics, CWE breakdown, and scanner detection metrics."""
    if repository_id:
        await verify_repository_access(repository_id, current_session, db)
    service = FindingService(db)
    return await service.get_security_telemetry(
        repository_id=repository_id, organization_id=current_session.organization_id
    )


@router.get("/scanners/status", status_code=status.HTTP_200_OK)
async def get_scanners_status(
    current_session: UserSession = Depends(get_current_session),
) -> dict:
    """List all registered static analysis scanners, tools, and language coverage."""
    mgr = StaticAnalysisManager()
    return {
        "status": "active",
        "scanners": mgr.get_scanner_status(),
    }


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
    if repository_id:
        await verify_repository_access(repository_id, current_session, db)
    if review_id:
        from app.core.exceptions import NotFoundError
        from app.models.review import Review
        review = await db.get(Review, review_id)
        if not review:
            raise NotFoundError("Review", review_id)
        await verify_repository_access(review.repository_id, current_session, db)

    service = FindingService(db)
    items, total = await service.list_findings(
        repository_id=repository_id,
        organization_id=current_session.organization_id,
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
    await verify_repository_access(payload.repository_id, current_session, db)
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
    await verify_repository_access(finding.repository_id, current_session, db)
    return FindingRead.model_validate(finding)


@router.patch("/{finding_id}", response_model=FindingRead, status_code=status.HTTP_200_OK)
async def update_finding(
    finding_id: str,
    payload: FindingUpdate,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> FindingRead:
    service = FindingService(db)
    finding = await service.get_by_id(finding_id)
    await verify_repository_access(finding.repository_id, current_session, db)
    finding = await service.update_finding(finding_id, payload)
    return FindingRead.model_validate(finding)


@router.post("/{finding_id}/dismiss", response_model=FindingRead, status_code=status.HTTP_200_OK)
async def dismiss_finding(
    finding_id: str,
    payload: FindingDismissRequest,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> FindingRead:
    """Dismiss a finding as a false positive or accepted risk with required explanation."""
    service = FindingService(db)
    finding = await service.get_by_id(finding_id)
    await verify_repository_access(finding.repository_id, current_session, db)
    finding = await service.dismiss_finding(finding_id, payload.dismissal_reason)
    return FindingRead.model_validate(finding)


@router.post("/{finding_id}/confirm", response_model=FindingRead, status_code=status.HTTP_200_OK)
async def confirm_finding(
    finding_id: str,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> FindingRead:
    """Confirm a static or AI finding as an active verified security flaw."""
    service = FindingService(db)
    finding = await service.get_by_id(finding_id)
    await verify_repository_access(finding.repository_id, current_session, db)
    finding = await service.confirm_finding(finding_id)
    return FindingRead.model_validate(finding)

