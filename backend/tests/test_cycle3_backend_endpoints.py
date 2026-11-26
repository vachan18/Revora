"""Cycle 3 Backend Endpoints Verification: User Profile, SSE Review Streaming, AI Provider Management."""

import pytest
from httpx import AsyncClient

from app.models.ai_provider import AIProvider
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review


@pytest.mark.asyncio
async def test_get_current_user_me(client: AsyncClient, auth_headers: dict, db_session):
    """Verify GET /api/v1/users/me returns the stored profile of the authenticated user."""
    from app.models.user import User

    db_session.add(
        User(
            id="test-admin-user-id",
            email="admin@test-org.dev",
            hashed_password="x",
            full_name="Test Admin",
            role="admin",
            organization_id="test-org-id",
        )
    )
    await db_session.commit()

    response = await client.get("/api/v1/users/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "test-admin-user-id"
    assert data["email"] == "admin@test-org.dev"
    assert data["role"] == "admin"


@pytest.mark.asyncio
async def test_review_sse_stream_endpoint(client: AsyncClient, auth_headers: dict, db_session):
    """Verify GET /api/v1/reviews/{review_id}/stream returns SSE events with proper structure."""
    token = auth_headers["Authorization"].split(" ")[1]

    repo = Repository(
        id="test-stream-repo-id",
        github_repo_id=98765432,
        name="stream-test-repo",
        full_name="revora/stream-test-repo",
        owner_login="revora",
        organization_id="test-org-id",
        is_active=True,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        id="test-stream-pr-id",
        repository_id=repo.id,
        pr_number=101,
        title="SSE Stream PR",
        head_sha="sha123456",
        base_sha="sha000000",
        source_branch="feature/sse",
        target_branch="main",
        author_login="developer",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        id="test-stream-review-id",
        repository_id=repo.id,
        pull_request_id=pr.id,
        commit_sha=pr.head_sha,
        status="completed",
        conclusion="approved",
        total_findings=2,
        critical_findings=0,
        high_findings=1,
        summary="All tests passed with flying colors.",
        duration_ms=1250,
    )
    db_session.add(review)
    await db_session.commit()

    # Test with Bearer header
    response = await client.get(
        f"/api/v1/reviews/{review.id}/stream",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    content = response.text
    assert "event: progress" in content
    assert "diff_parsed" in content
    assert "static_scan_progress" in content
    assert "ai_evaluating" in content
    assert "findings_discovered" in content
    assert "event: review_completed" in content

    # Test with HttpOnly session cookie (Primary SSE auth mechanism)
    cookie_resp = await client.get(
        f"/api/v1/reviews/{review.id}/stream",
        cookies={"revora_access_token": token},
    )
    assert cookie_resp.status_code == 200
    assert "text/event-stream" in cookie_resp.headers["content-type"]

    # Test with one-time stream ticket
    ticket_resp = await client.post(
        f"/api/v1/reviews/{review.id}/stream-ticket",
        headers=auth_headers,
    )
    assert ticket_resp.status_code == 200
    ticket = ticket_resp.json()["ticket"]

    ticket_stream_resp = await client.get(
        f"/api/v1/reviews/{review.id}/stream?ticket={ticket}",
    )
    assert ticket_stream_resp.status_code == 200
    assert "text/event-stream" in ticket_stream_resp.headers["content-type"]

    # Test that raw JWT in URL query string (?token=...) is strictly REJECTED (Issue #107)
    rejected_param_resp = await client.get(
        f"/api/v1/reviews/{review.id}/stream?token={token}"
    )
    assert rejected_param_resp.status_code == 401


@pytest.mark.asyncio
async def test_ai_provider_delete_and_toggle(client: AsyncClient, auth_headers: dict, db_session):
    """Verify DELETE and PATCH /settings/ai-providers/{id}."""
    provider = AIProvider(
        organization_id="test-org-id",
        provider_name="custom",
        model_name="custom-deepseek-v3",
        api_base_url="https://api.together.xyz/v1",
        encrypted_api_key="test_provider_key",
        is_active=True,
        is_default=False,
    )
    db_session.add(provider)
    await db_session.commit()
    await db_session.refresh(provider)

    # Toggle provider active state
    toggle_resp = await client.patch(
        f"/api/v1/settings/ai-providers/{provider.id}/toggle",
        headers=auth_headers,
    )
    assert toggle_resp.status_code == 200
    assert toggle_resp.json()["is_active"] is False

    # Delete provider
    del_resp = await client.delete(
        f"/api/v1/settings/ai-providers/{provider.id}",
        headers=auth_headers,
    )
    assert del_resp.status_code == 204
