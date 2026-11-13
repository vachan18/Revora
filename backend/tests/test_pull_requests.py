m"""Test Pull Request Endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_pull_request_flow(client: AsyncClient, auth_headers: dict):
    # 1. First ensure a repository exists
    repo_payload = {
        "github_repo_id": 55443322,
        "organization_id": "test-org-id",
        "name": "revora-api",
        "full_name": "vachan18/revora-api",
        "owner_login": "vachan18",
        "is_private": False,
        "default_branch": "main",
    }
    repo_res = await client.post("/api/v1/repositories", json=repo_payload, headers=auth_headers)
    repo_id = repo_res.json()["id"]

    # 2. Create PR
    pr_payload = {
        "repository_id": repo_id,
        "pr_number": 42,
        "title": "feat: add neural diff analysis engine",
        "author_login": "vachan18",
        "source_branch": "feature/neural-diff",
        "target_branch": "main",
        "head_sha": "a1b2c3d4e5f67890123456789012345678901234",
        "base_sha": "0987654321098765432109876543210987654321",
        "diff_url": "https://github.com/vachan18/revora-api/pull/42.diff",
    }
    pr_res = await client.post("/api/v1/pull-requests", json=pr_payload, headers=auth_headers)
    assert pr_res.status_code == 201
    pr_data = pr_res.json()
    assert pr_data["pr_number"] == 42
    pr_id = pr_data["id"]

    # 3. Duplicate PR (same repo and pr_number) should fail with 409
    dup_res = await client.post("/api/v1/pull-requests", json=pr_payload, headers=auth_headers)
    assert dup_res.status_code == 409

    # 4. Get PR by ID
    get_res = await client.get(f"/api/v1/pull-requests/{pr_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == pr_id

    # 5. Patch PR
    patch_res = await client.patch(
        f"/api/v1/pull-requests/{pr_id}",
        json={"title": "feat: add neural diff analysis engine (updated)"},
        headers=auth_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "feat: add neural diff analysis engine (updated)"

    # 6. List PRs
    list_res = await client.get(f"/api/v1/pull-requests?repository_id={repo_id}", headers=auth_headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] >= 1

