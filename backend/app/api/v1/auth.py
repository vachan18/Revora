"""Authentication API."""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_auth_rate_limit, check_rate_limit, get_current_session, security_scheme
from app.core.config import settings
from app.core.database import get_db
from app.core.network import get_ssrf_safe_client
from app.core.oauth_manager import oauth_state_manager
from app.core.security import clear_auth_cookies, revoke_token, set_auth_cookies
from app.schemas.auth import (
    LoginRequest,
    OAuthExchangeRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserSession,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"], dependencies=[Depends(check_rate_limit)])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(check_auth_rate_limit)])
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    service = AuthService(db)
    token_resp = await service.register(payload)
    set_auth_cookies(response, token_resp.access_token, token_resp.refresh_token)
    return token_resp


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK, dependencies=[Depends(check_auth_rate_limit)])
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    service = AuthService(db)
    token_resp = await service.login(payload)
    set_auth_cookies(response, token_resp.access_token, token_resp.refresh_token)
    return token_resp


@router.post("/refresh", response_model=TokenResponse, status_code=status.HTTP_200_OK, dependencies=[Depends(check_auth_rate_limit)])
async def refresh_token_endpoint(
    request: Request,
    response: Response,
    payload: Optional[RefreshTokenRequest] = None,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Exchange a valid refresh token for a fresh access token."""
    raw_token = (payload.refresh_token if payload and payload.refresh_token else None) or request.cookies.get("revora_refresh_token")
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is missing from request body and cookies.",
        )
    service = AuthService(db)
    token_resp = await service.refresh_access_token(raw_token)
    set_auth_cookies(response, token_resp.access_token, token_resp.refresh_token)
    return token_resp


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    response: Response,
    credentials=Depends(security_scheme),
) -> Dict[str, str]:
    """Revoke the current access token and refresh token family and invalidate user session."""
    token = credentials.credentials if credentials and credentials.credentials else request.cookies.get("revora_access_token")
    refresh_token = request.cookies.get("revora_refresh_token")
    if token:
        revoke_token(token)
    if refresh_token:
        revoke_token(refresh_token)
    clear_auth_cookies(response)
    return {"message": "Successfully logged out and session revoked."}


@router.get("/me", response_model=UserSession, status_code=status.HTTP_200_OK)
async def get_me(
    session: UserSession = Depends(get_current_session),
) -> UserSession:
    return session


@router.get("/github/url")
async def get_github_auth_url(
    request: Request,
    response: Response,
) -> Dict[str, Any]:
    """Retrieve GitHub OAuth authorization URL bound to a secure session nonce (Issue #101)."""
    if not settings.GITHUB_CLIENT_ID:
        return {
            "configured": False,
            "url": None,
            "client_id": None,
            "message": "GITHUB_CLIENT_ID is not configured in backend environment.",
        }

    # Generate or reuse session nonce for browser binding
    session_nonce = request.cookies.get("revora_oauth_nonce") or oauth_state_manager.generate_session_nonce()
    state = oauth_state_manager.create_state(session_nonce=session_nonce)
    redirect_uri = settings.GITHUB_REDIRECT_URI

    # Securely bind the initiating browser context via HttpOnly Lax cookie
    response.set_cookie(
        key="revora_oauth_nonce",
        value=session_nonce,
        httponly=True,
        samesite="lax",
        secure=bool(settings.ENVIRONMENT in ("production", "uat")),
        max_age=600,
        path="/",
    )

    url = f"https://github.com/login/oauth/authorize?client_id={settings.GITHUB_CLIENT_ID}&scope=read:user,user:email&state={state}"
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
    request: Request,
    code: str = Query(...),
    state: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Exchange authorization code with GitHub and redirect with single-use handoff code (Issue #101)."""
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GitHub OAuth credentials (CLIENT_ID / CLIENT_SECRET) not configured.",
        )

    # 1. Reject missing, empty, or blank OAuth state (mandatory state enforcement)
    if not state or not state.strip():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="OAuth state parameter is required and cannot be empty.",
        )

    # 2. Validate and atomically consume state bound to initiating browser context
    session_nonce = request.cookies.get("revora_oauth_nonce")
    if not oauth_state_manager.verify_and_consume_state(state=state, session_nonce=session_nonce):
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

    async with get_ssrf_safe_client() as client:
        # 3. Exchange code for access token with GitHub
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

        # 4. Fetch user profile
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
            github_login=gh_user.get("login"),
        )

        # 5. Create secure, short-lived (60s) single-use handoff code (prevents JWT in URL)
        handoff_code = oauth_state_manager.create_handoff(token_info.model_dump())

        frontend_url = settings.FRONTEND_URL.rstrip("/")
        redirect_response = RedirectResponse(
            url=f"{frontend_url}/auth?code={handoff_code}",
            status_code=status.HTTP_302_FOUND,
        )
        redirect_response.delete_cookie(key="revora_oauth_nonce", path="/")
        return redirect_response


@router.post("/github/exchange", response_model=TokenResponse, status_code=status.HTTP_200_OK, dependencies=[Depends(check_auth_rate_limit)])
async def exchange_github_oauth_code(
    payload: OAuthExchangeRequest,
    response: Response,
) -> TokenResponse:
    """Exchange a short-lived single-use handoff code for access and refresh tokens (Issue #101)."""
    token_data = oauth_state_manager.consume_handoff(payload.code)
    if not token_data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid, expired, or previously consumed OAuth handoff code.",
        )
    token_response = TokenResponse(**token_data)
    set_auth_cookies(response, token_response.access_token, token_response.refresh_token)
    return token_response
