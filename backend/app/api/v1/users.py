"""User Management API."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationParams, check_rate_limit, get_current_session, require_role
from app.core.database import get_db
from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.core.security import Role
from app.models.user import User
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"], dependencies=[Depends(check_rate_limit)])


def _ensure_user_visible(current_session: UserSession, user: User) -> None:
    """A caller may see themselves and members of their own organization; anything else is reported as missing."""
    if user.id == current_session.user_id:
        return
    if not current_session.organization_id or user.organization_id != current_session.organization_id:
        raise NotFoundError("User", user.id)


@router.get("/me", response_model=UserRead, status_code=status.HTTP_200_OK)
async def get_current_user_profile(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    """Retrieve the authenticated user's profile."""
    user = await UserService(db).get_by_id(current_session.user_id)
    return UserRead.model_validate(user)


@router.get("", response_model=PaginatedResponse[UserRead], status_code=status.HTTP_200_OK)
async def list_users(
    pagination: PaginationParams = Depends(),
    organization_id: Optional[str] = Query(
        None, description="Deprecated and ignored: results are always scoped to the caller's organization."
    ),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[UserRead]:
    # Tenant isolation: always the caller's own organization; a caller without one sees no other users.
    if not current_session.organization_id:
        return PaginatedResponse(items=[], total=0, page=pagination.page, page_size=pagination.page_size, total_pages=1)

    service = UserService(db)
    items, total = await service.list_users(
        organization_id=current_session.organization_id,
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
    if not current_session.organization_id:
        raise PermissionDeniedError("Creating users requires an organization admin.")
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
    _ensure_user_visible(current_session, user)
    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead, status_code=status.HTTP_200_OK)
async def update_user(
    user_id: str,
    payload: UserUpdate,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    service = UserService(db)
    target = await service.get_by_id(user_id)
    _ensure_user_visible(current_session, target)

    is_self = target.id == current_session.user_id
    if not is_self and current_session.role != Role.ADMIN.value:
        raise PermissionDeniedError("Only organization admins can update other users.")

    if payload.role is not None or payload.is_active is not None:
        if current_session.role != Role.ADMIN.value:
            raise PermissionDeniedError("Only organization admins can change roles or activation status.")
        if is_self:
            raise PermissionDeniedError("Admins cannot change their own role or activation status.")

    user = await service.update_user(user_id, payload)
    return UserRead.model_validate(user)
