"""Test Review and Findings Endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_review_and_finding_workflow(client: AsyncClient, auth_headers: dict):
    # Setup Repo & PR
    repo_res = await client.post(
        "/api/v1/repositories",
        json={
            "github_repo_id": 11223344,
            "organization_id": "test-org-id",
            "name": "revora-engine",
            "full_name": "vachan18/revora-engine",
            "owner_login": "vachan18",
        },
        headers=auth_headers,
    )
    repo_id = repo_res.json()["id"]

    pr_res = await client.post(
        "/api/v1/pull-requests",
        json={
            "repository_id": repo_id,
            "pr_number": 7,
            "title": "fix: sanitize sql input",
            "author_login": "vachan18",
            "source_branch": "fix/sql",
            "target_branch": "main",
            "head_sha": "1234567890abcdef1234567890abcdef12345678",
            "base_sha": "abcdef1234567890abcdef1234567890abcdef12",
        },
        headers=auth_headers,
    )
    pr_id = pr_res.json()["id"]

    # 1. Trigger Review (Creates review + review job)
    review_payload = {
        "pull_request_id": pr_id,
        "repository_id": repo_id,
        "commit_sha": "1234567890abcdef1234567890abcdef12345678",
    }
    review_res = await client.post("/api/v1/reviews", json=review_payload, headers=auth_headers)
    assert review_res.status_code == 201
    review_data = review_res.json()
    assert review_data["status"] == "pending"
    review_id = review_data["id"]

    # 2. Get Review
    get_review_res = await client.get(f"/api/v1/reviews/{review_id}", headers=auth_headers)
    assert get_review_res.status_code == 200
    assert get_review_res.json()["id"] == review_id

    # 3. Create a Finding
    finding_payload = {
        "review_id": review_id,
        "repository_id": repo_id,
        "file_path": "backend/app/api/auth.py",
        "line_start": 42,
        "line_end": 45,
        "severity": "critical",
        "category": "security",
        "title": "SQL Injection in User Query",
        "message": "Raw string formatting used in SQL query execution.",
        "remediation_snippet": "Use parameterized query with text(:param).",
        "confidence_score": 0.98,
    }
    finding_res = await client.post("/api/v1/findings", json=finding_payload, headers=auth_headers)
    assert finding_res.status_code == 201
    finding_data = finding_res.json()
    assert finding_data["severity"] == "critical"
    finding_id = finding_data["id"]

    # 4. Resolve Finding
    patch_finding_res = await client.patch(
        f"/api/v1/findings/{finding_id}",
        json={"is_resolved": True},
        headers=auth_headers,
    )
    assert patch_finding_res.status_code == 200
    assert patch_finding_res.json()["is_resolved"] is True
    assert patch_finding_res.json()["resolved_at"] is not None

    # 5. List Findings with filters
    list_findings_res = await client.get(
        f"/api/v1/findings?severity=critical&category=security",
        headers=auth_headers,
    )
    assert list_findings_res.status_code == 200
    assert list_findings_res.json()["total"] >= 1

