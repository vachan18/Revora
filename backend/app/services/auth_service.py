"""Authentication Service (Cycle 5, Section 2 Hardened)."""

from typing import Optional
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    get_password_hash,
    verify_password,
)
from app.core.token_manager import token_manager
from app.models.organization import Organization
from app.models.user import User
from app.repositories.org_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.onboarding import GITHUB_LOGIN_PATTERN
from app.services.audit_service import AuditService


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)
        self.org_repo = OrganizationRepository(session)

    async def register(self, data: RegisterRequest) -> TokenResponse:
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise ConflictError(f"User with email '{data.email}' already exists.")

        org_id: Optional[str] = None
        if data.organization_name:
            slug = data.organization_name.lower().replace(" ", "-")
            existing_org = await self.org_repo.get_by_slug(slug)
            if existing_org:
                # Joining an existing organization requires an invitation from one of its admins.
                # Self-registration must never grant membership (let alone admin) in someone else's tenant.
                raise ConflictError(
                    f"Organization '{data.organization_name}' already exists. "
                    "Ask one of its admins to invite you, or choose a different organization name."
                )
            new_org = Organization(name=data.organization_name, slug=slug)
            created_org = await self.org_repo.create(new_org)
            org_id = created_org.id

        user = User(
            email=data.email.lower(),
            hashed_password=get_password_hash(data.password),
            full_name=data.full_name,
            organization_id=org_id,
            role="admin" if org_id else "member",
        )
        created_user = await self.user_repo.create(user)

        family_id = str(uuid4())
        token = create_access_token(
            subject=created_user.id,
            role=created_user.role,
            organization_id=created_user.organization_id,
            email=created_user.email,
            family_id=family_id,
        )
        refresh = create_refresh_token(
            subject=created_user.id,
            role=created_user.role,
            organization_id=created_user.organization_id,
            email=created_user.email,
            family_id=family_id,
        )

        audit = AuditService(self.session)
        await audit.record_event(
            action="AUTH_REGISTER",
            resource_type="user",
            resource_id=created_user.id,
            organization_id=created_user.organization_id,
            user_id=created_user.id,
            details={"email": created_user.email, "role": created_user.role},
        )

        return TokenResponse(
            access_token=token,
            refresh_token=refresh,
            expires_in_seconds=86400,
            user_id=created_user.id,
            email=created_user.email,
            role=created_user.role,
            organization_id=created_user.organization_id,
        )

    async def login(self, data: LoginRequest) -> TokenResponse:
        user = await self.user_repo.get_by_email(data.email)
        if not user or not verify_password(data.password, user.hashed_password):
            raise AuthenticationError("Invalid email or password.")

        if not user.is_active:
            raise AuthenticationError("User account is inactive.")

        family_id = str(uuid4())
        token = create_access_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
            email=user.email,
            family_id=family_id,
        )
        refresh = create_refresh_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
            email=user.email,
            family_id=family_id,
        )

        audit = AuditService(self.session)
        await audit.record_event(
            action="AUTH_LOGIN",
            resource_type="user",
            resource_id=user.id,
            organization_id=user.organization_id,
            user_id=user.id,
            details={"email": user.email, "role": user.role},
        )

        return TokenResponse(
            access_token=token,
            refresh_token=refresh,
            expires_in_seconds=86400,
            user_id=user.id,
            email=user.email,
            role=user.role,
            organization_id=user.organization_id,
        )

    def issue_session(self, user: User) -> TokenResponse:
        """Mint a fresh access/refresh token pair carrying the user's current role and organization."""
        family_id = str(uuid4())
        token = create_access_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
            email=user.email,
            family_id=family_id,
        )
        refresh = create_refresh_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
            email=user.email,
            family_id=family_id,
        )
        return TokenResponse(
            access_token=token,
            refresh_token=refresh,
            expires_in_seconds=86400,
            user_id=user.id,
            email=user.email,
            role=user.role,
            organization_id=user.organization_id,
        )

    async def _link_verified_github_login(self, user: User, github_login: Optional[str]) -> None:
        """Record the GitHub login proven by OAuth, unless another account already holds it (Issue #145)."""
        if not github_login or not GITHUB_LOGIN_PATTERN.fullmatch(github_login):
            return
        login = github_login.lower()
        if user.github_login_verified:
            # A verified link is never replaced implicitly, e.g. by signing in with a different GitHub account.
            return
        holder = (
            await self.session.execute(select(User).where(User.github_login == login, User.id != user.id))
        ).scalar_one_or_none()
        if holder is not None:
            if holder.github_login_verified:
                return
            # OAuth proves ownership; an unverified, typed-in claim by another account must not block it.
            holder.github_login = None
            await self.session.flush()
        user.github_login = login
        user.github_login_verified = True
        await self.session.commit()
        await self.session.refresh(user)

    async def get_or_create_github_user(
        self, email: str, full_name: Optional[str] = None, github_login: Optional[str] = None
    ) -> TokenResponse:
        user = await self.user_repo.get_by_email(email.lower())
        if not user:
            user = User(
                email=email.lower(),
                hashed_password=get_password_hash("github-oauth-managed-account"),
                full_name=full_name or email.split("@")[0],
                role="admin",
                is_active=True,
            )
            user = await self.user_repo.create(user)

        await self._link_verified_github_login(user, github_login)
        token_info = self.issue_session(user)

        audit = AuditService(self.session)
        await audit.record_event(
            action="AUTH_LOGIN",
            resource_type="user",
            resource_id=user.id,
            organization_id=user.organization_id,
            user_id=user.id,
            details={"email": user.email, "role": user.role},
        )

        return token_info

    async def refresh_access_token(self, refresh_token_str: str) -> TokenResponse:
        """Validate refresh token and issue a newly generated access token and refresh token."""
        payload = decode_refresh_token(refresh_token_str)

        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError("Malformed refresh token.")

        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise AuthenticationError("User is inactive or not found.")

        # Single-use rotation and replay detection via token_manager
        family_id, new_refresh_jti = token_manager.rotate_refresh_token(payload)

        new_access = create_access_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
            email=user.email,
            family_id=family_id,
        )
        new_refresh = create_refresh_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
            email=user.email,
            family_id=family_id,
            jti=new_refresh_jti,
        )

        audit = AuditService(self.session)
        await audit.record_event(
            action="AUTH_TOKEN_REFRESH",
            resource_type="user",
            resource_id=user.id,
            organization_id=user.organization_id,
            user_id=user.id,
            details={"email": user.email},
        )

        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            expires_in_seconds=86400,
            user_id=user.id,
            email=user.email,
            role=user.role,
            organization_id=user.organization_id,
        )
