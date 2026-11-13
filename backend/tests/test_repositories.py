"""Test Repository Endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_repository_lifecycle(client: AsyncClient, auth_headers: dict):
    # 1. Create a repository
    repo_payload = {
        "github_repo_id": 99887766,
        "organization_id": "test-org-id",
        "name": "revora-core",
        "full_name": "vachan18/revora-core",
        "owner_login": "vachan18",
        "is_private": True,
        "default_branch": "main",
    }
    create_res = await client.post("/api/v1/repositories", json=repo_payload, headers=auth_headers)
    assert create_res.status_code == 201
    repo_data = create_res.json()
    assert repo_data["name"] == "revora-core"
    repo_id = repo_data["id"]

    # 2. Get repository by ID
    get_res = await client.get(f"/api/v1/repositories/{repo_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == repo_id

    # 3. Duplicate full_name should return 409 Conflict
    dup_res = await client.post("/api/v1/repositories", json=repo_payload, headers=auth_headers)
    assert dup_res.status_code == 409

    # 4. Patch repository
    patch_res = await client.patch(
        f"/api/v1/repositories/{repo_id}",
        json={"default_branch": "develop"},
        headers=auth_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["default_branch"] == "develop"

    # 5. List repositories
    list_res = await client.get("/api/v1/repositories", headers=auth_headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] >= 1

