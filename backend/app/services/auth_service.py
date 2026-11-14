"""Authentication Service."""

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.organization import Organization
from app.models.user import User
from app.repositories.org_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse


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
                org_id = existing_org.id
            else:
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

        token = create_access_token(
            subject=created_user.id,
            role=created_user.role,
            organization_id=created_user.organization_id,
        )
        return TokenResponse(
            access_token=token,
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

        token = create_access_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
        )
        return TokenResponse(
            access_token=token,
            expires_in_seconds=86400,
            user_id=user.id,
            email=user.email,
            role=user.role,
            organization_id=user.organization_id,
        )

    async def get_or_create_github_user(self, email: str, full_name: Optional[str] = None) -> TokenResponse:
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

        token = create_access_token(
            subject=user.id,
            role=user.role,
            organization_id=user.organization_id,
        )
        return TokenResponse(
            access_token=token,
            expires_in_seconds=86400,
            user_id=user.id,
            email=user.email,
            role=user.role,
            organization_id=user.organization_id,
        )

