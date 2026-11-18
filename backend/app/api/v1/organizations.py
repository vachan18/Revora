"""Organization & Workspace API (Cycle 5, Section 1)."""

from typing import List

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_rate_limit, get_current_session, require_role
from app.core.database import get_db
from app.core.exceptions import PermissionDeniedError
from app.core.security import Role
from app.schemas.auth import UserSession
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationInvitationCreate,
    OrganizationInvitationRead,
    OrganizationMemberRead,
    OrganizationMemberUpdate,
    OrganizationRead,
    OrganizationUpdate,
    OrganizationUsageRead,
)
from app.services.organization_service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["Organizations"], dependencies=[Depends(check_rate_limit)])


@router.get("/me", response_model=OrganizationRead, status_code=status.HTTP_200_OK)
async def get_current_organization(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> OrganizationRead:
    if not current_session.organization_id:
        raise PermissionDeniedError("Current user does not belong to any organization.")
    service = OrganizationService(db)
    org = await service.get_by_id(current_session.organization_id)
    return OrganizationRead.model_validate(org)


@router.patch("/me", response_model=OrganizationRead, status_code=status.HTTP_200_OK)
async def update_current_organization(
    payload: OrganizationUpdate,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> OrganizationRead:
    if not current_session.organization_id:
        raise PermissionDeniedError("Current user does not belong to any organization.")
    service = OrganizationService(db)
    org = await service.update_organization(current_session.organization_id, payload)
    return OrganizationRead.model_validate(org)


@router.get("/me/usage", response_model=OrganizationUsageRead, status_code=status.HTTP_200_OK)
async def get_organization_usage_and_quota(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> OrganizationUsageRead:
    if not current_session.organization_id:
        raise PermissionDeniedError("Current user does not belong to any organization.")
    service = OrganizationService(db)
    return await service.get_usage(current_session.organization_id)


@router.get("/me/members", response_model=List[OrganizationMemberRead], status_code=status.HTTP_200_OK)
async def list_organization_members(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[OrganizationMemberRead]:
    if not current_session.organization_id:
        raise PermissionDeniedError("Current user does not belong to any organization.")
    service = OrganizationService(db)
    return await service.list_members(current_session.organization_id)


@router.patch("/me/members/{user_id}", response_model=OrganizationMemberRead, status_code=status.HTTP_200_OK)
async def update_member_role(
    user_id: str,
    payload: OrganizationMemberUpdate,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> OrganizationMemberRead:
    service = OrganizationService(db)
    return await service.update_member_role(current_session.organization_id, user_id, payload)


@router.delete("/me/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member_from_organization(
    user_id: str,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> None:
    service = OrganizationService(db)
    await service.remove_member(
        org_id=current_session.organization_id,
        user_id=user_id,
        actor_id=current_session.user_id,
    )


@router.post("/me/invitations", response_model=OrganizationInvitationRead, status_code=status.HTTP_201_CREATED)
async def invite_team_member(
    payload: OrganizationInvitationCreate,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> OrganizationInvitationRead:
    service = OrganizationService(db)
    return await service.create_invitation(
        org_id=current_session.organization_id,
        invited_by_user_id=current_session.user_id,
        payload=payload,
    )


@router.get("/me/invitations", response_model=List[OrganizationInvitationRead], status_code=status.HTTP_200_OK)
async def list_invitations(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[OrganizationInvitationRead]:
    service = OrganizationService(db)
    return await service.list_invitations(current_session.organization_id)


@router.delete("/me/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invitation(
    invitation_id: str,
    current_session: UserSession = Depends(require_role([Role.ADMIN])),
    db: AsyncSession = Depends(get_db),
) -> None:
    service = OrganizationService(db)
    await service.revoke_invitation(current_session.organization_id, invitation_id)


@router.post("/invitations/accept", response_model=OrganizationRead, status_code=status.HTTP_200_OK)
async def accept_invitation(
    token: str = Body(..., embed=True),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> OrganizationRead:
    service = OrganizationService(db)
    return await service.accept_invitation(token=token, user_id=current_session.user_id)
