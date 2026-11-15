"""Tests for Cycle 5 Organization & Team Management (Section 1)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.organization import Organization
from app.models.repository import Repository
from app.models.user import User
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationInvitationCreate,
    OrganizationMemberUpdate,
    OrganizationUpdate,
)
from app.services.organization_service import OrganizationService


@pytest.mark.asyncio
async def test_create_and_get_organization(db_session: AsyncSession):
    service = OrganizationService(db_session)
    create_dto = OrganizationCreate(
        name="Acme Enterprise",
        slug="acme-enterprise",
        billing_plan="pro",
        is_active=True,
    )

    org = await service.create_organization(create_dto)
    assert org.id is not None
    assert org.slug == "acme-enterprise"
    assert org.billing_plan == "pro"

    fetched = await service.get_by_id(org.id)
    assert fetched.name == "Acme Enterprise"

    # Verify duplicate slug rejection
    with pytest.raises(ConflictError):
        await service.create_organization(create_dto)


@pytest.mark.asyncio
async def test_organization_usage_and_quota_calculation(db_session: AsyncSession):
    service = OrganizationService(db_session)
    org = await service.create_organization(
        OrganizationCreate(name="Quota Org", slug="quota-org", billing_plan="free")
    )

    # Attach dummy repositories
    repo1 = Repository(
        github_repo_id=90001,
        owner_login="quota-org",
        organization_id=org.id,
        name="repo-1",
        full_name="quota-org/repo-1",
        is_active=True,
    )
    repo2 = Repository(
        github_repo_id=90002,
        owner_login="quota-org",
        organization_id=org.id,
        name="repo-2",
        full_name="quota-org/repo-2",
        is_active=True,
    )
    db_session.add_all([repo1, repo2])
    await db_session.commit()

    usage = await service.get_usage(org.id)
    assert usage.organization_id == org.id
    assert usage.billing_plan == "free"
    assert usage.active_repositories_count == 2
    assert usage.repository_limit == 5
    assert usage.quota_exceeded is False


@pytest.mark.asyncio
async def test_organization_member_management(db_session: AsyncSession):
    service = OrganizationService(db_session)
    org = await service.create_organization(
        OrganizationCreate(name="Team Org", slug="team-org", billing_plan="team")
    )

    admin_user = User(
        email="admin@teamorg.com",
        hashed_password="dummy",
        organization_id=org.id,
        role="admin",
    )
    member_user = User(
        email="dev@teamorg.com",
        hashed_password="dummy",
        organization_id=org.id,
        role="member",
    )
    db_session.add_all([admin_user, member_user])
    await db_session.commit()

    members = await service.list_members(org.id)
    assert len(members) == 2

    # Promote member to admin
    updated = await service.update_member_role(
        org_id=org.id,
        user_id=member_user.id,
        payload=OrganizationMemberUpdate(role="admin"),
    )
    assert updated.role == "admin"

    # Self-removal rejection
    with pytest.raises(ValidationError):
        await service.remove_member(org_id=org.id, user_id=admin_user.id, actor_id=admin_user.id)

    # Clean member removal
    await service.remove_member(org_id=org.id, user_id=member_user.id, actor_id=admin_user.id)
    remaining_members = await service.list_members(org.id)
    assert len(remaining_members) == 1


@pytest.mark.asyncio
async def test_organization_invitation_lifecycle(db_session: AsyncSession):
    service = OrganizationService(db_session)
    org = await service.create_organization(
        OrganizationCreate(name="Invite Org", slug="invite-org", billing_plan="team")
    )

    inviter = User(
        email="founder@inviteorg.com",
        hashed_password="dummy",
        organization_id=org.id,
        role="admin",
    )
    new_user = User(
        email="invitee@inviteorg.com",
        hashed_password="dummy",
        role="member",
    )
    db_session.add_all([inviter, new_user])
    await db_session.commit()

    # Create invitation
    inv = await service.create_invitation(
        org_id=org.id,
        invited_by_user_id=inviter.id,
        payload=OrganizationInvitationCreate(email="invitee@inviteorg.com", role="member"),
    )
    assert inv.status == "pending"
    assert len(inv.token) > 20

    # Accept invitation
    accepted_org = await service.accept_invitation(token=inv.token, user_id=new_user.id)
    assert accepted_org.id == org.id

    # Verify user joined organization
    await db_session.refresh(new_user)
    assert new_user.organization_id == org.id
    assert new_user.role == "member"
