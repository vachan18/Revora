"""Unit and Integration Tests for Hardened GitHub OAuth Flow (Issue #101)."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient, Response

from app.core.config import settings
from app.core.oauth_manager import OAuthStateManager, oauth_state_manager


@pytest.fixture(autouse=True)
def reset_oauth_manager():
    """Ensure clean OAuth state before and after each test."""
    oauth_state_manager.reset()
    yield
    oauth_state_manager.reset()


def test_oauth_state_manager_unit_lifecycle():
    """Verify state creation, session nonce binding, and single-use atomic consumption."""
    manager = OAuthStateManager()
    nonce = manager.generate_session_nonce()

    # 1. State verified with wrong session nonce fails and is not validated
    state_wrong = manager.create_state(session_nonce=nonce)
    assert manager.verify_and_consume_state(state=state_wrong, session_nonce="wrong_nonce") is False

    # 2. State verified with matching session nonce succeeds
    state_right = manager.create_state(session_nonce=nonce)
    assert manager.verify_and_consume_state(state=state_right, session_nonce=nonce) is True

    # 3. Replay attack: verifying the same state a second time MUST fail
    assert manager.verify_and_consume_state(state=state_right, session_nonce=nonce) is False


def test_oauth_state_manager_handoff_lifecycle():
    """Verify handoff code creation and single-use atomic consumption."""
    manager = OAuthStateManager()
    token_payload = {
        "access_token": "mock-access-token-xyz",
        "refresh_token": "mock-refresh-token-xyz",
        "user_id": "usr-123",
        "email": "dev@revora.ai",
        "role": "admin",
    }

    # 1. Create handoff code
    code = manager.create_handoff(token_payload)
    assert len(code) >= 32

    # 2. Consume handoff code returns the stored payload
    consumed = manager.consume_handoff(code)
    assert consumed == token_payload

    # 3. Replay attack: consuming the same code a second time MUST return None
    assert manager.consume_handoff(code) is None


@pytest.mark.asyncio
async def test_callback_missing_state_rejected_with_403(client: AsyncClient, monkeypatch):
    """Ensure omitting the state parameter returns 403 Forbidden (prevent state-less bypass)."""
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "mock_client_id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "mock_secret")

    response = await client.get("/api/v1/auth/github/callback?code=mock_code")
    assert response.status_code == 403
    assert "OAuth state parameter is required" in response.json()["detail"]


@pytest.mark.asyncio
async def test_callback_empty_state_rejected_with_403(client: AsyncClient, monkeypatch):
    """Ensure blank or empty state parameter returns 403 Forbidden."""
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "mock_client_id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "mock_secret")

    response = await client.get("/api/v1/auth/github/callback?code=mock_code&state=")
    assert response.status_code == 403
    assert "OAuth state parameter is required" in response.json()["detail"]


@pytest.mark.asyncio
async def test_callback_session_nonce_mismatch_rejected(client: AsyncClient, monkeypatch):
    """Ensure callback fails if browser session nonce does not match state binding."""
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "mock_client_id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "mock_secret")

    # Generate state with nonce_1
    nonce_1 = oauth_state_manager.generate_session_nonce()
    state = oauth_state_manager.create_state(session_nonce=nonce_1)

    # Client presents mismatched cookie nonce_2
    client.cookies.set("revora_oauth_nonce", "tampered_nonce_2")
    response = await client.get(f"/api/v1/auth/github/callback?code=mock_code&state={state}")
    assert response.status_code == 403
    assert "Invalid or expired OAuth state parameter" in response.json()["detail"]


@pytest.mark.asyncio
async def test_callback_replayed_state_rejected(client: AsyncClient, monkeypatch):
    """Ensure state cannot be replayed even with matching cookie nonce."""
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "mock_client_id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "mock_secret")

    nonce = oauth_state_manager.generate_session_nonce()
    state = oauth_state_manager.create_state(session_nonce=nonce)

    # First consumption succeeds at manager level
    assert oauth_state_manager.verify_and_consume_state(state=state, session_nonce=nonce) is True

    # Replay through callback endpoint
    client.cookies.set("revora_oauth_nonce", nonce)
    response = await client.get(f"/api/v1/auth/github/callback?code=mock_code&state={state}")
    assert response.status_code == 403
    assert "Invalid or expired OAuth state parameter" in response.json()["detail"]


@pytest.mark.asyncio
async def test_full_github_oauth_handoff_and_exchange_flow(client: AsyncClient, monkeypatch):
    """Verify that credentials are NEVER in the callback redirect URL, and exchange works cleanly."""
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "mock_client_id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "mock_secret")
    monkeypatch.setattr(settings, "FRONTEND_URL", "http://localhost:5173")

    # 1. Request OAuth URL -> sets revora_oauth_nonce cookie and returns state
    url_response = await client.get("/api/v1/auth/github/url")
    assert url_response.status_code == 200
    url_data = url_response.json()
    assert url_data["configured"] is True
    state = url_data["state"]

    # Verify cookie was set on client
    assert "revora_oauth_nonce" in client.cookies

    # 2. Mock external GitHub API calls by patching the client inside app.api.v1.auth
    mock_token_resp = Response(
        status_code=200,
        json={"access_token": "gho_mock_github_token_999", "token_type": "bearer"},
    )
    mock_user_resp = Response(
        status_code=200,
        json={"login": "octocat", "name": "Mona Lisa Octocat", "email": "octocat@github.com"},
    )

    with patch("app.api.v1.auth.get_ssrf_safe_client") as mock_client_cls:
        mock_instance = AsyncMock()
        mock_client_cls.return_value.__aenter__.return_value = mock_instance
        mock_instance.post.return_value = mock_token_resp
        mock_instance.get.return_value = mock_user_resp

        # 3. Call callback endpoint with valid code and state
        callback_response = await client.get(
            f"/api/v1/auth/github/callback?code=gh_auth_code_123&state={state}",
            follow_redirects=False,
        )
        assert callback_response.status_code == 302
        redirect_url = callback_response.headers.get("location")
        assert redirect_url is not None

        # CRITICAL SECURITY ASSERTION: Access/Refresh Tokens MUST NOT be in the URL!
        assert "access_token" not in redirect_url
        assert "token=" not in redirect_url
        assert "refresh_token" not in redirect_url
        assert "?code=" in redirect_url

        # Extract the short-lived handoff code from redirect URL
        handoff_code = redirect_url.split("?code=")[1]
        assert len(handoff_code) >= 32

    # 4. Exchange handoff code via POST /api/v1/auth/github/exchange
    exchange_response = await client.post(
        "/api/v1/auth/github/exchange",
        json={"code": handoff_code},
    )
    assert exchange_response.status_code == 200
    token_data = exchange_response.json()
    assert "access_token" in token_data
    assert token_data["email"] == "octocat@github.com"
    assert token_data["role"] == "admin"

    # 5. Replay attack: attempting to exchange the same handoff code again MUST fail
    replay_exchange = await client.post(
        "/api/v1/auth/github/exchange",
        json={"code": handoff_code},
    )
    assert replay_exchange.status_code == 403
    assert "Invalid, expired, or previously consumed" in replay_exchange.json()["detail"]
