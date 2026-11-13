"""Test Authentication Endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_and_login_flow(client: AsyncClient):
    # 1. Register a new user
    register_payload = {
        "email": "architect@revora.ai",
        "password": "Password123!Secure",
        "full_name": "Lead Architect",
        "organization_name": "Revora Core",
    }
    reg_response = await client.post("/api/v1/auth/register", json=register_payload)
    assert reg_response.status_code == 201
    reg_data = reg_response.json()
    assert "access_token" in reg_data
    assert reg_data["email"] == "architect@revora.ai"
    assert reg_data["role"] == "admin"
    assert reg_data["organization_id"] is not None

    token = reg_data["access_token"]

    # 2. Check /auth/me with token
    me_response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_response.status_code == 200
    me_data = me_response.json()
    assert me_data["user_id"] == reg_data["user_id"]
    assert me_data["role"] == "admin"

    # 3. Duplicate registration should return 409 Conflict
    dup_response = await client.post("/api/v1/auth/register", json=register_payload)
    assert dup_response.status_code == 409
    assert dup_response.json()["error"]["code"] == "CONFLICT"

    # 4. Login with valid credentials
    login_payload = {
        "email": "architect@revora.ai",
        "password": "Password123!Secure",
    }
    login_response = await client.post("/api/v1/auth/login", json=login_payload)
    assert login_response.status_code == 200
    assert "access_token" in login_response.json()

    # 5. Login with invalid password returns 401
    bad_login_response = await client.post(
        "/api/v1/auth/login",
        json={"email": "architect@revora.ai", "password": "WrongPassword!"},
    )
    assert bad_login_response.status_code == 401

