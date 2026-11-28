"""Post-sign-in onboarding: progress, workspace setup, GitHub linking and the demo review (Issue #145)."""

import json
from typing import Any, List, Optional

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, PermissionDeniedError, ValidationError
from app.core.security import Role
from app.models.ai_provider import AIProvider
from app.models.github_installation import GitHubInstallation
from app.models.repository import Repository
from app.models.user import User
from app.review_engine.static_scan import run_static_scan
from app.schemas.onboarding import (
    ADMIN_TOTAL_STEPS,
    MEMBER_TOTAL_STEPS,
    DemoReviewResult,
    OnboardingChecklistItem,
    OnboardingFlow,
    OnboardingStatus,
    ReviewPreset,
    WorkspaceSetup,
)
from app.schemas.organization import OrganizationCreate, OrganizationUpdate
from app.services.audit_service import AuditService
from app.services.onboarding_demo import SAMPLE_DIFF, SAMPLE_FILENAME, SAMPLE_FIX
from app.services.organization_service import OrganizationService
from app.services.review_policy_service import ReviewPolicyService

# Review preset -> (rules_profile, strictness_level) on the organization's baseline review configuration.
PRESET_POLICY: dict[str, tuple[str, str]] = {
    "strict_security": ("strict", "strict"),
    "standard": ("balanced", "balanced"),
    "high_speed": ("relaxed", "lenient"),
}


def onboarding_flow(role: str) -> OnboardingFlow:
    """Admins get the setup wizard; members and viewers get the welcome tour."""
    return "admin" if role == Role.ADMIN.value else "member"


def total_steps(flow: OnboardingFlow) -> int:
    return ADMIN_TOTAL_STEPS if flow == "admin" else MEMBER_TOTAL_STEPS


def slugify(name: str) -> str:
    # Same rule as AuthService.register, so both paths collide on the same organization names.
    return name.lower().replace(" ", "-")


class OnboardingService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _count(self, stmt: Select[Any]) -> int:
        return (await self.session.execute(stmt)).scalar_one() or 0

    async def _admin_checklist(self, user: User) -> List[OnboardingChecklistItem]:
        org_id = user.organization_id
        providers = installs = repos = 0
        if org_id:
            providers = await self._count(
                select(func.count(AIProvider.id)).where(
                    AIProvider.organization_id == org_id, AIProvider.is_active.is_(True)
                )
            )
            installs = await self._count(
                select(func.count(GitHubInstallation.id)).where(
                    GitHubInstallation.organization_id == org_id, GitHubInstallation.is_active.is_(True)
                )
            )
            repos = await self._count(
                select(func.count(Repository.id)).where(
                    Repository.organization_id == org_id, Repository.is_active.is_(True)
                )
            )
        return [
            OnboardingChecklistItem(id="workspace", label="Create your workspace", done=bool(org_id), href="/onboarding"),
            OnboardingChecklistItem(
                id="ai_provider", label="Connect an AI provider", done=providers > 0, href="/settings/ai"
            ),
            OnboardingChecklistItem(
                id="github_app", label="Install the GitHub App", done=installs > 0, href="/onboarding?step=3"
            ),
            OnboardingChecklistItem(id="repositories", label="Monitor a repository", done=repos > 0, href="/repositories"),
        ]

    def _member_checklist(self, user: User) -> List[OnboardingChecklistItem]:
        return [
            OnboardingChecklistItem(
                id="github_link", label="Link your GitHub account", done=bool(user.github_login), href="/welcome?step=2"
            ),
            OnboardingChecklistItem(
                id="tour",
                label="Take the 60-second review tour",
                done=user.onboarding_step >= MEMBER_TOTAL_STEPS,
                href="/welcome?step=3",
            ),
        ]

    async def get_status(self, user: User) -> OnboardingStatus:
        flow = onboarding_flow(user.role)
        checklist = await self._admin_checklist(user) if flow == "admin" else self._member_checklist(user)
        return OnboardingStatus(
            flow=flow,
            completed=user.onboarding_completed,
            current_step=user.onboarding_step,
            total_steps=total_steps(flow),
            needs_workspace=flow == "admin" and user.organization_id is None,
            checklist=checklist,
            checklist_complete=all(item.done for item in checklist),
        )

    async def save_step(self, user: User, step: int) -> OnboardingStatus:
        limit = total_steps(onboarding_flow(user.role))
        if step > limit:
            raise ValidationError(f"Step must be between 0 and {limit}.")
        user.onboarding_step = step
        await self.session.commit()
        await self.session.refresh(user)
        return await self.get_status(user)

    async def complete(self, user: User, skipped: bool) -> OnboardingStatus:
        flow = onboarding_flow(user.role)
        if flow == "admin" and user.organization_id is None:
            # Without a workspace every admin page is empty, so the workspace step is the one mandatory step.
            raise ValidationError("Create your workspace before leaving setup.")
        user.onboarding_completed = True
        if not skipped:
            user.onboarding_step = total_steps(flow)
        await self.session.commit()
        await self.session.refresh(user)
        await AuditService(self.session).record_event(
            action="ONBOARDING_SKIPPED" if skipped else "ONBOARDING_COMPLETED",
            resource_type="user",
            resource_id=user.id,
            organization_id=user.organization_id,
            user_id=user.id,
            details={"flow": flow, "step": user.onboarding_step},
        )
        return await self.get_status(user)

    async def setup_workspace(self, user: User, payload: WorkspaceSetup) -> bool:
        """Create or rename the admin's organization and set its baseline review policy.

        Returns True when an organization was created, so the caller re-issues session tokens
        (the organization id is carried in the JWT).
        """
        if user.role != Role.ADMIN.value:
            raise PermissionDeniedError("Only organization admins can set up the workspace.")

        orgs = OrganizationService(self.session)
        created = False
        if user.organization_id is None:
            org = await orgs.create_organization(
                OrganizationCreate(name=payload.organization_name, slug=slugify(payload.organization_name))
            )
            user.organization_id = org.id
            await self.session.commit()
            created = True
        else:
            org = await orgs.get_by_id(user.organization_id)
            if org.name != payload.organization_name:
                await orgs.update_organization(org.id, OrganizationUpdate(name=payload.organization_name))

        await self._apply_preset(org.id, user.id, payload.review_preset, [s.value for s in payload.tech_stack])
        await self.session.refresh(user)
        return created

    async def _apply_preset(self, org_id: str, user_id: str, preset: ReviewPreset, tech_stack: List[str]) -> None:
        config = await ReviewPolicyService(self.session).get_or_create_org_baseline(org_id)
        rules_profile, strictness = PRESET_POLICY[preset]
        config.rules_profile = rules_profile
        config.strictness_level = strictness
        config.language_rules = json.dumps({"tech_stack": tech_stack, "preset": preset})
        config.last_updated_by_user_id = user_id
        await self.session.commit()
        await AuditService(self.session).record_event(
            action="ORG_REVIEW_PRESET_SET",
            resource_type="organization",
            resource_id=org_id,
            organization_id=org_id,
            user_id=user_id,
            details={"preset": preset, "tech_stack": tech_stack},
        )

    async def get_login_owner(self, login: str) -> Optional[User]:
        stmt = select(User).where(User.github_login == login.lower())
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def link_github(self, user: User, login: str) -> User:
        """Link a GitHub username typed by the user. It stays unverified until confirmed through GitHub sign-in."""
        login = login.lower()
        if user.github_login == login:
            return user
        if user.github_login_verified:
            raise ConflictError("Your GitHub account is verified through GitHub sign-in and cannot be changed here.")
        owner = await self.get_login_owner(login)
        if owner and owner.id != user.id:
            raise ConflictError("That GitHub username is already linked to another REVORA account.")
        user.github_login = login
        user.github_login_verified = False
        try:
            await self.session.commit()
        except IntegrityError as exc:
            # Lost a race with another account linking the same login at the same moment.
            await self.session.rollback()
            raise ConflictError("That GitHub username is already linked to another REVORA account.") from exc
        await self.session.refresh(user)
        await AuditService(self.session).record_event(
            action="USER_GITHUB_LINKED",
            resource_type="user",
            resource_id=user.id,
            organization_id=user.organization_id,
            user_id=user.id,
            details={"github_login": login, "verified": False},
        )
        return user

    async def demo_review(self) -> DemoReviewResult:
        result = await run_static_scan(SAMPLE_DIFF, commit_sha="sample")
        return DemoReviewResult(filename=SAMPLE_FILENAME, diff_text=SAMPLE_DIFF, result=result, suggested_fix=SAMPLE_FIX)
