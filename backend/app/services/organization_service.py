"""Organization & Workspace Management Service (Cycle 5, Section 1)."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, PermissionDeniedError, ValidationError
from app.models.organization import Organization
from app.models.organization_invitation import OrganizationInvitation
from app.models.repository import Repository
from app.models.review import Review
from app.models.user import User
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationInvitationCreate,
    OrganizationInvitationRead,
    OrganizationMemberRead,
    OrganizationMemberUpdate,
    OrganizationPolicyRead,
    OrganizationPolicyUpdate,
    OrganizationRead,
    OrganizationUpdate,
    OrganizationUsageRead,
)
from app.services.audit_service import AuditService

PLAN_LIMITS = {
    "free": {"repos": 5, "seats": 3, "monthly_reviews": 100},
    "team": {"repos": 20, "seats": 10, "monthly_reviews": 1000},
    "pro": {"repos": 50, "seats": 25, "monthly_reviews": 5000},
    "enterprise": {"repos": 10000, "seats": 10000, "monthly_reviews": 100000},
}


class OrganizationService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, org_id: str) -> Organization:
        stmt = select(Organization).where(Organization.id == org_id)
        org = (await self.session.execute(stmt)).scalar_one_or_none()
        if not org:
            raise NotFoundError("Organization", org_id)
        return org

    async def get_by_slug(self, slug: str) -> Optional[Organization]:
        stmt = select(Organization).where(Organization.slug == slug)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create_organization(self, payload: OrganizationCreate) -> Organization:
        existing = await self.get_by_slug(payload.slug)
        if existing:
            raise ConflictError(f"Organization slug '{payload.slug}' is already taken.")

        org = Organization(
            name=payload.name,
            slug=payload.slug,
            billing_plan=payload.billing_plan,
            is_active=payload.is_active,
        )
        self.session.add(org)
        await self.session.commit()
        await self.session.refresh(org)

        audit = AuditService(self.session)
        await audit.record_event(
            action="ORG_CREATED",
            resource_type="organization",
            resource_id=org.id,
            organization_id=org.id,
            details={"name": org.name, "slug": org.slug},
        )
        return org

    async def update_organization(self, org_id: str, payload: OrganizationUpdate) -> Organization:
        org = await self.get_by_id(org_id)
        update_data = payload.model_dump(exclude_unset=True)
        for key, val in update_data.items():
            setattr(org, key, val)
        await self.session.commit()
        await self.session.refresh(org)

        audit = AuditService(self.session)
        await audit.record_event(
            action="ORG_UPDATED",
            resource_type="organization",
            resource_id=org.id,
            organization_id=org.id,
            details=update_data,
        )
        return org

    async def get_usage(self, org_id: str) -> OrganizationUsageRead:
        org = await self.get_by_id(org_id)
        limits = PLAN_LIMITS.get(org.billing_plan.lower(), PLAN_LIMITS["free"])

        # Count active repositories
        repo_stmt = select(func.count(Repository.id)).where(
            Repository.organization_id == org_id,
            Repository.is_active.is_(True),
        )
        repos_count = (await self.session.execute(repo_stmt)).scalar_one() or 0

        # Count active users / seats
        users_stmt = select(func.count(User.id)).where(
            User.organization_id == org_id,
            User.is_active.is_(True),
        )
        seats_count = (await self.session.execute(users_stmt)).scalar_one() or 0

        # Count reviews total
        rev_total_stmt = select(func.count(Review.id)).join(
            Repository, Review.repository_id == Repository.id
        ).where(Repository.organization_id == org_id)
        total_reviews = (await self.session.execute(rev_total_stmt)).scalar_one() or 0

        # Count reviews this month
        now = datetime.now(timezone.utc)
        first_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        rev_month_stmt = rev_total_stmt.where(Review.created_at >= first_of_month)
        month_reviews = (await self.session.execute(rev_month_stmt)).scalar_one() or 0

        quota_exceeded = (
            repos_count > limits["repos"]
            or seats_count > limits["seats"]
            or month_reviews >= limits["monthly_reviews"]
        )

        return OrganizationUsageRead(
            organization_id=org_id,
            billing_plan=org.billing_plan,
            active_repositories_count=repos_count,
            repository_limit=limits["repos"],
            seats_used=seats_count,
            seats_limit=limits["seats"],
            reviews_count_total=total_reviews,
            reviews_count_this_month=month_reviews,
            monthly_review_quota=limits["monthly_reviews"],
            quota_exceeded=quota_exceeded,
        )

    async def list_members(self, org_id: str) -> List[OrganizationMemberRead]:
        await self.get_by_id(org_id)
        stmt = select(User).where(User.organization_id == org_id).order_by(User.created_at.desc())
        users = (await self.session.execute(stmt)).scalars().all()
        return [OrganizationMemberRead.model_validate(u) for u in users]

    async def update_member_role(self, org_id: str, user_id: str, payload: OrganizationMemberUpdate) -> OrganizationMemberRead:
        await self.get_by_id(org_id)
        stmt = select(User).where(User.id == user_id, User.organization_id == org_id)
        user = (await self.session.execute(stmt)).scalar_one_or_none()
        if not user:
            raise NotFoundError("User in Organization", user_id)

        user.role = payload.role
        await self.session.commit()
        await self.session.refresh(user)

        audit = AuditService(self.session)
        await audit.record_event(
            action="ORG_MEMBER_ROLE_CHANGED",
            resource_type="user",
            resource_id=user.id,
            organization_id=org_id,
            details={"email": user.email, "new_role": payload.role},
        )
        return OrganizationMemberRead.model_validate(user)

    async def remove_member(self, org_id: str, user_id: str, actor_id: str) -> None:
        if user_id == actor_id:
            raise ValidationError("Users cannot remove themselves from the organization.")

        await self.get_by_id(org_id)
        stmt = select(User).where(User.id == user_id, User.organization_id == org_id)
        user = (await self.session.execute(stmt)).scalar_one_or_none()
        if not user:
            raise NotFoundError("User in Organization", user_id)

        user.organization_id = None
        await self.session.commit()

        audit = AuditService(self.session)
        await audit.record_event(
            action="ORG_MEMBER_REMOVED",
            resource_type="user",
            resource_id=user.id,
            organization_id=org_id,
            user_id=actor_id,
            details={"removed_user_email": user.email},
        )

    async def create_invitation(
        self,
        org_id: str,
        invited_by_user_id: Optional[str],
        payload: OrganizationInvitationCreate,
    ) -> OrganizationInvitationRead:
        await self.get_by_id(org_id)

        # Check existing member
        existing_user = (
            await self.session.execute(select(User).where(User.email == payload.email, User.organization_id == org_id))
        ).scalar_one_or_none()
        if existing_user:
            raise ConflictError(f"User with email '{payload.email}' is already a member of this organization.")

        # Check pending invitation
        existing_inv = (
            await self.session.execute(
                select(OrganizationInvitation).where(
                    OrganizationInvitation.organization_id == org_id,
                    OrganizationInvitation.email == payload.email,
                    OrganizationInvitation.status == "pending",
                )
            )
        ).scalar_one_or_none()
        if existing_inv:
            raise ConflictError(f"A pending invitation already exists for '{payload.email}'.")

        token = secrets.token_urlsafe(48)
        now = datetime.now(timezone.utc)
        invitation = OrganizationInvitation(
            organization_id=org_id,
            email=payload.email,
            role=payload.role,
            invited_by_user_id=invited_by_user_id,
            token=token,
            status="pending",
            expires_at=now + timedelta(days=7),
        )
        self.session.add(invitation)
        await self.session.commit()
        await self.session.refresh(invitation)

        audit = AuditService(self.session)
        await audit.record_event(
            action="ORG_MEMBER_INVITED",
            resource_type="organization_invitation",
            resource_id=invitation.id,
            organization_id=org_id,
            user_id=invited_by_user_id,
            details={"invited_email": payload.email, "role": payload.role},
        )
        return OrganizationInvitationRead.model_validate(invitation)

    async def list_invitations(self, org_id: str) -> List[OrganizationInvitationRead]:
        await self.get_by_id(org_id)
        stmt = (
            select(OrganizationInvitation)
            .where(OrganizationInvitation.organization_id == org_id)
            .order_by(OrganizationInvitation.created_at.desc())
        )
        invs = (await self.session.execute(stmt)).scalars().all()
        return [OrganizationInvitationRead.model_validate(i) for i in invs]

    async def revoke_invitation(self, org_id: str, invitation_id: str) -> None:
        await self.get_by_id(org_id)
        stmt = select(OrganizationInvitation).where(
            OrganizationInvitation.id == invitation_id,
            OrganizationInvitation.organization_id == org_id,
        )
        inv = (await self.session.execute(stmt)).scalar_one_or_none()
        if not inv:
            raise NotFoundError("OrganizationInvitation", invitation_id)
        inv.status = "revoked"
        await self.session.commit()

    async def accept_invitation(self, token: str, user_id: str) -> OrganizationRead:
        stmt = select(OrganizationInvitation).where(
            OrganizationInvitation.token == token,
            OrganizationInvitation.status == "pending",
        )
        inv = (await self.session.execute(stmt)).scalar_one_or_none()
        if not inv:
            raise NotFoundError("Pending Invitation with specified token not found.")

        now = datetime.now(timezone.utc)
        expires_at = inv.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < now:
            inv.status = "expired"
            await self.session.commit()
            raise ValidationError("This invitation has expired.")

        stmt_user = select(User).where(User.id == user_id)
        user = (await self.session.execute(stmt_user)).scalar_one_or_none()
        if not user:
            raise NotFoundError("User", user_id)

        user.organization_id = inv.organization_id
        user.role = inv.role
        inv.status = "accepted"

        await self.session.commit()
        org = await self.get_by_id(inv.organization_id)
        return OrganizationRead.model_validate(org)
