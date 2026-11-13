"""Test Users Endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_users_crud_and_rbac(client: AsyncClient, auth_headers: dict):
    # 1. Create a user via Admin API
    user_payload = {
        "email": "developer@revora.ai",
        "password": "DevPassword123!",
        "full_name": "Dev User",
        "role": "member",
        "is_active": True,
    }
    create_res = await client.post("/api/v1/users", json=user_payload, headers=auth_headers)
    assert create_res.status_code == 201
    created_data = create_res.json()
    assert created_data["email"] == "developer@revora.ai"
    assert "hashed_password" not in created_data  # Secret redaction check
    user_id = created_data["id"]

    # 2. Get user by ID
    get_res = await client.get(f"/api/v1/users/{user_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == user_id

    # 3. Patch user
    patch_res = await client.patch(
        f"/api/v1/users/{user_id}",
        json={"full_name": "Senior Dev User"},
        headers=auth_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["full_name"] == "Senior Dev User"

    # 4. List users
    list_res = await client.get("/api/v1/users", headers=auth_headers)
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total"] >= 1
    assert "items" in list_data

