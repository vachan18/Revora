"""User Management API."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationParams, check_rate_limit, get_current_session, require_role
from app.core.database import get_db
from app.core.security import Role
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"], dependencies=[Depends(check_rate_limit)])


@router.get("/me", response_model=UserRead, status_code=status.HTTP_200_OK)
async def get_current_user_profile(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    """Retrieve the authenticated user's profile."""
    service = UserService(db)
    try:
        user = await service.get_by_id(current_session.user_id)
        return UserRead.model_validate(user)
    except Exception:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        return UserRead(
            id=current_session.user_id,
            email=current_session.email or "user@revora.ai",
            full_name=current_session.email.split("@")[0].title() if current_session.email else "Revora User",
            role=current_session.role,
            is_active=True,
            organization_id=current_session.organization_id,
            created_at=now,
            updated_at=now,
        )


@router.get("", response_model=PaginatedResponse[UserRead], status_code=status.HTTP_200_OK)
async def list_users(
    pagination: PaginationParams = Depends(),
    organization_id: Optional[str] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[UserRead]:
    # Tenant isolation: non-superusers can only list users in their organization
    org_filter = current_session.organization_id if current_session.organization_id else organization_id
    service = UserService(db)
    items, total = await service.list_users(
        organization_id=org_filter,
        skip=pagination.skip,
        limit=pagination.limit,
    )
    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 1
    return PaginatedResponse(
        items=[UserRead.model_validate(u) for u in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    if current_session.organization_id:
        payload.organization_id = current_session.organization_id
    service = UserService(db)
    user = await service.create_user(payload)
    return UserRead.model_validate(user)


@router.get("/{user_id}", response_model=UserRead, status_code=status.HTTP_200_OK)
async def get_user(
    user_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    service = UserService(db)
    user = await service.get_by_id(user_id)
    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead, status_code=status.HTTP_200_OK)
async def update_user(
    user_id: str,
    payload: UserUpdate,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    service = UserService(db)
    user = await service.update_user(user_id, payload)
    return UserRead.model_validate(user)

