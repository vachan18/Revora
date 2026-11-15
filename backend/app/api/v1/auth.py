"""Authentication API."""

import secrets
import time
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_auth_rate_limit, check_rate_limit, get_current_session, security_scheme
from app.core.config import settings
from app.core.database import get_db
from app.core.security import revoke_token
from app.schemas.auth import (
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserSession,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"], dependencies=[Depends(check_rate_limit)])

# In-memory OAuth state storage for CSRF defense with TTL
_oauth_states: Dict[str, float] = {}
OAUTH_STATE_TTL_SECONDS = 600  # 10 minutes


def _cleanup_expired_states() -> None:
    now = time.time()
    expired = [k for k, exp in _oauth_states.items() if exp < now]
    for k in expired:
        _oauth_states.pop(k, None)


def _generate_oauth_state() -> str:
    _cleanup_expired_states()
    state = secrets.token_urlsafe(32)
    _oauth_states[state] = time.time() + OAUTH_STATE_TTL_SECONDS
    return state


def _verify_and_consume_oauth_state(state: Optional[str]) -> bool:
    if not state:
        return False
    _cleanup_expired_states()
    exp = _oauth_states.pop(state, None)
    if exp is None:
        return False
    return exp >= time.time()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(check_auth_rate_limit)])
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    service = AuthService(db)
    return await service.register(payload)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK, dependencies=[Depends(check_auth_rate_limit)])
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    service = AuthService(db)
    return await service.login(payload)


@router.post("/refresh", response_model=TokenResponse, status_code=status.HTTP_200_OK, dependencies=[Depends(check_auth_rate_limit)])
async def refresh_token_endpoint(
    payload: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Exchange a valid refresh token for a fresh access token."""
    service = AuthService(db)
    return await service.refresh_access_token(payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    credentials=Depends(security_scheme),
) -> Dict[str, str]:
    """Revoke the current access token and invalidate user session."""
    if credentials and credentials.credentials:
        revoke_token(credentials.credentials)
    return {"message": "Successfully logged out and session revoked."}


@router.get("/me", response_model=UserSession, status_code=status.HTTP_200_OK)
async def get_me(
    session: UserSession = Depends(get_current_session),
) -> UserSession:
    return session


@router.get("/github/url")
async def get_github_auth_url() -> Dict[str, Any]:
    """Retrieve GitHub OAuth authorization URL or status."""
    if not settings.GITHUB_CLIENT_ID:
        return {
            "configured": False,
            "url": None,
            "client_id": None,
            "message": "GITHUB_CLIENT_ID is not configured in backend environment.",
        }

    state = _generate_oauth_state()
    redirect_uri = settings.GITHUB_REDIRECT_URI

    is_github_app = settings.GITHUB_CLIENT_ID.startswith("Iv")
    url = f"https://github.com/login/oauth/authorize?client_id={settings.GITHUB_CLIENT_ID}&state={state}"
    if not is_github_app:
        url += "&scope=read:user,user:email"
    if redirect_uri:
        url += f"&redirect_uri={redirect_uri}"

    return {
        "configured": True,
        "url": url,
        "client_id": settings.GITHUB_CLIENT_ID,
        "state": state,
        "redirect_uri": redirect_uri,
        "message": "GitHub OAuth URL generated.",
    }


@router.get("/github/callback")
async def github_callback(
    code: str = Query(...),
    state: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Exchange authorization code with GitHub and authenticate user."""
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GitHub OAuth credentials (CLIENT_ID / CLIENT_SECRET) not configured.",
        )

    # Validate CSRF state if provided
    if state and not _verify_and_consume_oauth_state(state):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or expired OAuth state parameter (CSRF protection).",
        )

    exchange_data: Dict[str, Any] = {
        "client_id": settings.GITHUB_CLIENT_ID,
        "client_secret": settings.GITHUB_CLIENT_SECRET,
        "code": code,
    }
    if settings.GITHUB_REDIRECT_URI:
        exchange_data["redirect_uri"] = settings.GITHUB_REDIRECT_URI

    async with httpx.AsyncClient() as client:
        # 1. Exchange code for access token
        token_resp = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data=exchange_data,
        )
        if token_resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to exchange GitHub authorization code.",
            )

        token_data = token_resp.json()
        gh_access_token = token_data.get("access_token")
        if not gh_access_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"GitHub OAuth error: {token_data.get('error_description', 'No access token returned')}",
            )

        # 2. Fetch user profile
        user_resp = await client.get(
            "https://api.github.com/user",
            headers={
                "Authorization": f"token {gh_access_token}",
                "User-Agent": "revora-app",
            },
        )
        if user_resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to fetch GitHub user profile.",
            )

        gh_user = user_resp.json()
        email = gh_user.get("email")

        # Fallback to user/emails if private
        if not email:
            emails_resp = await client.get(
                "https://api.github.com/user/emails",
                headers={
                    "Authorization": f"token {gh_access_token}",
                    "User-Agent": "revora-app",
                },
            )
            if emails_resp.status_code == 200:
                for em in emails_resp.json():
                    if em.get("primary") and em.get("verified"):
                        email = em.get("email")
                        break

        if not email:
            email = f"{gh_user.get('login', 'unknown')}@users.noreply.github.com"

        service = AuthService(db)
        token_info = await service.get_or_create_github_user(
            email=email,
            full_name=gh_user.get("name") or gh_user.get("login"),
        )

        frontend_url = settings.FRONTEND_URL.rstrip("/")
        return RedirectResponse(url=f"{frontend_url}/auth?token={token_info.access_token}")
