"""Audit Trail API (Cycle 5, Section 2)."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationParams, check_rate_limit, get_current_session, require_role
from app.core.database import get_db
from app.core.security import Role
from app.schemas.audit_log import AuditLogRead
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"], dependencies=[Depends(check_rate_limit)])


@router.get("", response_model=PaginatedResponse[AuditLogRead], status_code=status.HTTP_200_OK)
async def list_audit_logs(
    action: Optional[str] = Query(None, description="Filter by event action"),
    resource_type: Optional[str] = Query(None, description="Filter by resource type"),
    date_from: Optional[datetime] = Query(None, description="Start date timestamp"),
    date_to: Optional[datetime] = Query(None, description="End date timestamp"),
    pagination: PaginationParams = Depends(),
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AuditLogRead]:
    """Retrieve compliance audit log entries within tenant boundaries."""
    service = AuditService(db)
    items, total = await service.list_logs(
        organization_id=current_session.organization_id,
        action=action,
        resource_type=resource_type,
        date_from=date_from,
        date_to=date_to,
        skip=pagination.skip,
        limit=pagination.limit,
    )

    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 1
    return PaginatedResponse(
        items=[AuditLogRead.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )
