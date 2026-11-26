"""Repository API."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    PaginationParams,
    check_rate_limit,
    get_current_session,
    require_role,
    verify_repository_access,
)
from app.core.database import get_db
from app.core.exceptions import PermissionDeniedError
from app.core.security import Role
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.repository import RepositoryCreate, RepositoryRead, RepositoryUpdate
from app.schemas.review_policy import (
    EffectivePolicyResponse,
    PolicyAuditHistoryItem,
    ReviewPolicyUpdate,
)
from app.services.repository_service import RepositoryService
from app.services.review_policy_service import ReviewPolicyService

router = APIRouter(prefix="/repositories", tags=["Repositories"], dependencies=[Depends(check_rate_limit)])


@router.get("", response_model=PaginatedResponse[RepositoryRead], status_code=status.HTTP_200_OK)
async def list_repositories(
    pagination: PaginationParams = Depends(),
    is_active: Optional[bool] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[RepositoryRead]:
    # A caller without an organization has no tenant; never fall through to an unscoped listing.
    if not current_session.organization_id:
        return PaginatedResponse(items=[], total=0, page=pagination.page, page_size=pagination.page_size, total_pages=1)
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
    if not current_session.organization_id:
        raise PermissionDeniedError("Creating repositories requires an organization admin.")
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


@router.get("/{repository_id}/effective-policy", response_model=EffectivePolicyResponse, status_code=status.HTTP_200_OK)
async def get_effective_policy(
    repository_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> EffectivePolicyResponse:
    """Retrieve resolved effective review policy with provenance sources and baseline comparison."""
    await verify_repository_access(repository_id, current_session, db)
    policy_service = ReviewPolicyService(db)
    return await policy_service.get_effective_policy(repository_id)


@router.put("/{repository_id}/policy", response_model=EffectivePolicyResponse, status_code=status.HTTP_200_OK)
async def update_repository_policy(
    repository_id: str,
    payload: ReviewPolicyUpdate,
    request: Request,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> EffectivePolicyResponse:
    """Update repository-specific review policy overrides, increment version, and record audit log."""
    await verify_repository_access(repository_id, current_session, db)
    policy_service = ReviewPolicyService(db)
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return await policy_service.update_repository_policy(
        repo_id=repository_id,
        data=payload,
        user_id=current_session.user_id,
        user_email=current_session.email,
        ip_address=client_ip,
        user_agent=user_agent,
    )


@router.post("/{repository_id}/policy/reset", response_model=EffectivePolicyResponse, status_code=status.HTTP_200_OK)
async def reset_repository_policy(
    repository_id: str,
    request: Request,
    current_session: UserSession = Depends(require_role([Role.ADMIN, Role.MEMBER])),
    db: AsyncSession = Depends(get_db),
) -> EffectivePolicyResponse:
    """Reset repository overrides to inherit all organization baseline policies, recording an audit log."""
    await verify_repository_access(repository_id, current_session, db)
    policy_service = ReviewPolicyService(db)
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return await policy_service.reset_repository_policy(
        repo_id=repository_id,
        user_id=current_session.user_id,
        user_email=current_session.email,
        ip_address=client_ip,
        user_agent=user_agent,
    )


@router.get("/{repository_id}/policy/history", response_model=List[PolicyAuditHistoryItem], status_code=status.HTTP_200_OK)
async def get_policy_history(
    repository_id: str,
    limit: int = Query(50, ge=1, le=100),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[PolicyAuditHistoryItem]:
    """Retrieve auditable version history and change diffs for repository review policy."""
    await verify_repository_access(repository_id, current_session, db)
    policy_service = ReviewPolicyService(db)
    return await policy_service.get_policy_history(repo_id=repository_id, limit=limit)


