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
from app.core.stream_ticket_manager import stream_ticket_manager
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


async def get_stream_session(
    request: Request,
    review_id: str = "",
    ticket: Optional[str] = Query(None, description="One-time short-lived stream ticket"),
    token: Optional[str] = Query(None, description="Deprecated query parameter for tokens"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> UserSession:
    """Validate SSE stream authentication via HttpOnly cookie, Authorization header, or one-time stream ticket.

    SECURITY (Issue #107):
    - Raw JWT bearer tokens in URL query strings (?token=...) are explicitly REJECTED with 401 Unauthorized.
    - HttpOnly cookie `revora_access_token` is the primary mechanism for browser SSE clients.
    - One-time stream ticket (?ticket=st_...) is consumed atomically on first use for non-cookie clients and bound strictly to review_id.
    - Authorization Bearer header is supported for direct API/proxy streaming clients.
    """
    if token:
        raise AuthenticationError(
            "Bearer tokens in URL query strings are disabled for security. "
            "Use HttpOnly session cookies or request a one-time stream ticket via POST /api/v1/reviews/{review_id}/stream-ticket."
        )

    # 1. Bearer header or HttpOnly cookie
    raw_token = credentials.credentials if credentials and credentials.credentials else request.cookies.get("revora_access_token")
    if raw_token:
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

    # 2. One-time stream ticket (single-use, bound to review_id)
    if ticket:
        ticket_data = stream_ticket_manager.consume_stream_ticket(ticket, expected_review_id=review_id)
        return UserSession(
            user_id=ticket_data["user_id"],
            email=ticket_data.get("email", ""),
            role=ticket_data.get("role", "member"),
            organization_id=ticket_data.get("organization_id"),
        )

    raise AuthenticationError(
        "Authentication required for SSE stream. Use HttpOnly session cookies or a one-time stream ticket."
    )


async def get_session_from_header_or_query(
    request: Request,
    review_id: str = "",
    ticket: Optional[str] = Query(None),
    token: Optional[str] = Query(None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> UserSession:
    """Backward-compatible alias for get_stream_session."""
    return await get_stream_session(
        request=request,
        review_id=review_id,
        ticket=ticket,
        token=token,
        credentials=credentials,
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
    # Fail closed: a session without an organization has no tenant and may not read any tenant's data.
    if not current_session.organization_id or repo.organization_id != current_session.organization_id:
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
    "get_stream_session",
    "get_session_from_header_or_query",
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
