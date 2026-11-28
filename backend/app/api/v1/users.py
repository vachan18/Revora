"""User Management API."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationParams, check_rate_limit, get_current_session, get_current_user, require_role
from app.core.database import get_db
from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.core.security import Role, set_auth_cookies
from app.models.user import User
from app.schemas.auth import UserSession
from app.schemas.common import PaginatedResponse
from app.schemas.onboarding import (
    DemoReviewResult,
    GithubLinkRequest,
    OnboardingComplete,
    OnboardingStatus,
    OnboardingStepUpdate,
    WorkspaceSetup,
    WorkspaceSetupResult,
)
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.auth_service import AuthService
from app.services.onboarding_service import OnboardingService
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


# --- Onboarding (Issue #145). Declared before "/{user_id}" routes; deeper paths never match them anyway. ---


@router.get("/me/onboarding", response_model=OnboardingStatus, status_code=status.HTTP_200_OK)
async def get_onboarding_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OnboardingStatus:
    """Onboarding flow, progress and the Getting Started checklist for the signed-in user."""
    return await OnboardingService(db).get_status(user)


@router.post("/me/onboarding/step", response_model=OnboardingStatus, status_code=status.HTTP_200_OK)
async def save_onboarding_step(
    payload: OnboardingStepUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OnboardingStatus:
    return await OnboardingService(db).save_step(user, payload.step)


@router.post("/me/onboarding/complete", response_model=OnboardingStatus, status_code=status.HTTP_200_OK)
async def complete_onboarding(
    payload: OnboardingComplete,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OnboardingStatus:
    """Finish or skip onboarding. Either way the user is no longer redirected into it."""
    return await OnboardingService(db).complete(user, payload.skipped)


@router.post("/me/onboarding/workspace", response_model=WorkspaceSetupResult, status_code=status.HTTP_200_OK)
async def setup_onboarding_workspace(
    payload: WorkspaceSetup,
    response: Response,
    _admin: UserSession = Depends(require_role([Role.ADMIN])),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceSetupResult:
    """Admin wizard step 1: create or rename the organization and set its baseline review preset."""
    created = await OnboardingService(db).setup_workspace(user, payload)
    session = None
    if created:
        session = AuthService(db).issue_session(user)
        set_auth_cookies(response, session.access_token, session.refresh_token)
    if user.organization_id is None:  # setup_workspace always leaves the admin in an organization
        raise NotFoundError("Organization", "me")
    return WorkspaceSetupResult(
        organization_id=user.organization_id,
        organization_name=payload.organization_name,
        review_preset=payload.review_preset,
        tech_stack=payload.tech_stack,
        organization_created=created,
        session=session,
    )


@router.post("/me/onboarding/demo-review", response_model=DemoReviewResult, status_code=status.HTTP_200_OK)
async def run_onboarding_demo_review(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DemoReviewResult:
    """Review a fixed sample pull request with the deterministic static engine. No AI provider or tokens are used."""
    return await OnboardingService(db).demo_review()


@router.patch("/me/github-link", response_model=UserRead, status_code=status.HTTP_200_OK)
async def link_github_account(
    payload: GithubLinkRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserRead:
    """Link a GitHub username for pull request attribution. Typed-in logins stay unverified."""
    linked = await OnboardingService(db).link_github(user, payload.github_login)
    return UserRead.model_validate(linked)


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
