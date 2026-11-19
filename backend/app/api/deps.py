"""API Dependencies, Security Guards, and Authorization Checks."""

from typing import Optional

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AuthenticationError, NotFoundError, PermissionDeniedError
from app.core.rate_limiter import (
    check_account_rate_limit,
    check_auth_rate_limit,
    check_rate_limit,
    check_repository_rate_limit,
    check_webhook_rate_limit,
    get_client_ip,
)
from app.core.security import Role, decode_access_token
from app.models.repository import Repository
from app.models.user import User
from app.repositories.repo_repository import RepoRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import UserSession

security_scheme = HTTPBearer(auto_error=False)


async def get_current_session(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> UserSession:
    raw_token = credentials.credentials if credentials and credentials.credentials else request.cookies.get("revora_access_token")
    if not raw_token:
        raise AuthenticationError("Authorization header is missing or invalid.")

    payload = decode_access_token(raw_token)
    user_id = payload.get("sub")
    role = payload.get("role", "member")
    org_id = payload.get("org_id")

    if not user_id:
        raise AuthenticationError("Malformed token.")

    return UserSession(
        user_id=user_id,
        email=payload.get("email", ""),
        role=role,
        organization_id=org_id,
    )


async def get_session_from_header_or_query(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    token: Optional[str] = Query(None),
) -> UserSession:
    """Extract and validate session from Authorization Bearer header, ?token= query parameter, or session cookie."""
    raw_token = credentials.credentials if credentials and credentials.credentials else (token or request.cookies.get("revora_access_token"))
    if not raw_token:
        raise AuthenticationError("Authorization header or token query parameter is required.")

    payload = decode_access_token(raw_token)
    user_id = payload.get("sub")
    role = payload.get("role", "member")
    org_id = payload.get("org_id")

    if not user_id:
        raise AuthenticationError("Malformed token.")

    return UserSession(
        user_id=user_id,
        email=payload.get("email", ""),
        role=role,
        organization_id=org_id,
    )


async def get_current_user(
    session_data: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> User:
    repo = UserRepository(db)
    user = await repo.get_by_id(session_data.user_id)
    if not user or not user.is_active:
        raise AuthenticationError("User is inactive or not found.")
    return user


def require_role(allowed_roles: list[Role]):
    async def role_checker(
        current_session: UserSession = Depends(get_current_session),
    ) -> UserSession:
        if current_session.role not in [r.value for r in allowed_roles]:
            raise PermissionDeniedError(
                f"Requires one of roles: {[r.value for r in allowed_roles]}"
            )
        return current_session

    return role_checker


async def verify_repository_access(
    repo_id: str,
    current_session: UserSession,
    db: AsyncSession,
) -> Repository:
    """Validate that repository exists and current user has access within multi-tenant boundaries (OWASP BOLA Protection)."""
    repo = await RepoRepository(db).get_by_id(repo_id)
    if not repo:
        raise NotFoundError("Repository", repo_id)
    if current_session.organization_id and repo.organization_id != current_session.organization_id:
        raise PermissionDeniedError(f"Access to repository '{repo_id}' in another organization is denied.")
    return repo


class PaginationParams:
    def __init__(
        self,
        page: int = Query(1, ge=1, description="Page number"),
        page_size: int = Query(20, ge=1, le=100, description="Page size"),
    ):
        self.page = page
        self.page_size = page_size
        self.skip = (page - 1) * page_size
        self.limit = page_size


__all__ = [
    "get_current_session",
    "get_current_user",
    "require_role",
    "PaginationParams",
    "check_rate_limit",
    "check_auth_rate_limit",
    "check_webhook_rate_limit",
    "check_account_rate_limit",
    "check_repository_rate_limit",
    "get_client_ip",
    "verify_repository_access",
]
