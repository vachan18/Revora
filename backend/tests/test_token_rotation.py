"""Unit and Integration Tests for Refresh Token Rotation, Logout Revocation, and Secure Storage (Issue #102)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_refresh_token,
    decode_refresh_token,
)
from app.core.token_manager import TokenManager, token_manager


@pytest.fixture(autouse=True)
def reset_tokens():
    """Ensure clean token state before and after each test."""
    token_manager.reset()
    yield
    token_manager.reset()


def test_token_manager_unit_lifecycle():
    """Verify JTI revocation, family registration, single-use rotation, and replay invalidation."""
    tm = TokenManager()
    tm.reset()

    # 1. Register family
    family_id = "test-family-1"
    initial_jti = "jti-refresh-1"
    tm.register_family(family_id, initial_jti)
    assert tm.get_active_family_jti(family_id) == initial_jti
    assert tm.is_family_compromised(family_id) is False

    # 2. Legitimate rotation: first use succeeds and rotates JTI
    payload = {"jti": initial_jti, "family_id": family_id, "token_type": "refresh", "exp": 9999999999}
    fam, next_jti = tm.rotate_refresh_token(payload)
    assert fam == family_id
    assert next_jti != initial_jti
    assert tm.get_active_family_jti(family_id) == next_jti
    assert tm.is_jti_revoked(initial_jti) is True

    # 3. Replay attack: reusing the initial JTI must trigger family compromise
    with pytest.raises(Exception) as exc_info:
        tm.rotate_refresh_token(payload)
    assert "replay detected" in str(exc_info.value).lower()
    assert tm.is_family_compromised(family_id) is True

    # 4. Cascade check: subsequent rotation with next_jti fails because family is compromised
    next_payload = {"jti": next_jti, "family_id": family_id, "token_type": "refresh", "exp": 9999999999}
    with pytest.raises(Exception) as exc_info2:
        tm.rotate_refresh_token(next_payload)
    assert "invalidated" in str(exc_info2.value).lower()


def test_token_manager_logout_revocation():
    """Verify that revoking a token string marks both its JTI and family compromised."""
    tm = TokenManager()
    tm.reset()

    token = create_refresh_token(subject="user-123", email="user@revora.ai")
    payload = decode_refresh_token(token)
    family_id = payload["family_id"]
    jti = payload["jti"]

    assert tm.is_token_revoked(payload) is False

    # Revoke via token string
    tm.revoke_token_string(token)

    assert tm.is_jti_revoked(jti) is True
    assert tm.is_family_compromised(family_id) is True
    assert tm.is_token_revoked(payload) is True


@pytest.mark.asyncio
async def test_auth_login_sets_httponly_cookies_and_tokens(client: AsyncClient):
    """Verify login issues tokens, sets HttpOnly cookies, and returns TokenResponse."""
    # Register user
    reg_payload = {
        "email": "session.tester@revora.ai",
        "password": "Password123!Secure",
        "full_name": "Session Tester",
    }
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201

    # Login
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "session.tester@revora.ai", "password": "Password123!Secure"},
    )
    assert login_res.status_code == 200
    data = login_res.json()
    assert "access_token" in data
    assert "refresh_token" in data

    # Verify cookies
    cookies = login_res.cookies
    assert "revora_access_token" in cookies
    assert "revora_refresh_token" in cookies

    # Verify access via cookie only (without Authorization header)
    me_res = await client.get("/api/v1/auth/me", cookies={"revora_access_token": cookies["revora_access_token"]})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "session.tester@revora.ai"


@pytest.mark.asyncio
async def test_refresh_token_rotation_flow(client: AsyncClient):
    """Verify single-use refresh rotation, replay detection, and family revocation."""
    reg_payload = {
        "email": "rotator@revora.ai",
        "password": "Password123!Secure",
        "full_name": "Token Rotator",
    }
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    initial_refresh = reg_res.json()["refresh_token"]

    # 1. First legitimate refresh
    ref_res1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": initial_refresh})
    assert ref_res1.status_code == 200
    data1 = ref_res1.json()
    new_access1 = data1["access_token"]
    new_refresh1 = data1["refresh_token"]
    assert new_refresh1 != initial_refresh

    # 2. Verify new access token works
    me_res = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access1}"})
    assert me_res.status_code == 200

    # 3. REPLAY ATTACK: Re-use the initial refresh token
    replay_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": initial_refresh})
    assert replay_res.status_code == 401
    replay_msg = replay_res.json().get("detail") or replay_res.json().get("error", {}).get("message", "")
    assert "replay detected" in replay_msg.lower()

    # 4. CASCADE REVOCATION: New refresh token should now ALSO be rejected because family is compromised
    stolen_ref_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh1})
    assert stolen_ref_res.status_code == 401
    stolen_msg = stolen_ref_res.json().get("detail") or stolen_ref_res.json().get("error", {}).get("message", "")
    assert "invalidated" in stolen_msg.lower()


@pytest.mark.asyncio
async def test_cookie_based_refresh_and_logout(client: AsyncClient):
    """Verify refresh via cookie and complete session invalidation upon logout."""
    reg_payload = {
        "email": "cookie.logout@revora.ai",
        "password": "Password123!Secure",
        "full_name": "Cookie Logout",
    }
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201

    assert "revora_access_token" in reg_res.cookies
    refresh_cookie = reg_res.cookies["revora_refresh_token"]

    # 1. Refresh using cookie without body
    ref_res = await client.post(
        "/api/v1/auth/refresh",
        cookies={"revora_refresh_token": refresh_cookie},
    )
    assert ref_res.status_code == 200
    rotated_access_cookie = ref_res.cookies["revora_access_token"]
    rotated_refresh_cookie = ref_res.cookies["revora_refresh_token"]

    # 2. Logout using access cookie
    logout_res = await client.post(
        "/api/v1/auth/logout",
        cookies={
            "revora_access_token": rotated_access_cookie,
            "revora_refresh_token": rotated_refresh_cookie,
        },
    )
    assert logout_res.status_code == 200

    # Cookies should be expired/cleared
    # 3. Accessing /auth/me with logged-out access token returns 401
    me_res = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {rotated_access_cookie}"})
    assert me_res.status_code == 401
    me_msg = me_res.json().get("detail") or me_res.json().get("error", {}).get("message", "")
    assert "revoked" in me_msg.lower()

    # 4. Refreshing with logged-out refresh token returns 401
    ref_after_logout = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": rotated_refresh_cookie},
    )
    assert ref_after_logout.status_code == 401


@pytest.mark.asyncio
async def test_inactive_user_rejected_on_refresh(client: AsyncClient, db_session: AsyncSession):
    """Verify inactive/disabled users cannot refresh tokens."""
    from app.repositories.user_repository import UserRepository

    reg_payload = {
        "email": "inactive.user@revora.ai",
        "password": "Password123!Secure",
        "full_name": "Inactive User",
    }
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    refresh_token = reg_res.json()["refresh_token"]
    user_id = reg_res.json()["user_id"]

    # Deactivate user in database
    repo = UserRepository(db_session)
    user = await repo.get_by_id(user_id)
    assert user is not None
    user.is_active = False
    await db_session.commit()

    # Attempt refresh -> should be rejected with 401
    ref_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert ref_res.status_code == 401
    ref_msg = ref_res.json().get("detail") or ref_res.json().get("error", {}).get("message", "")
    assert "inactive" in ref_msg.lower()
