"""Comprehensive Test Suite for SSE Stream Authentication and Ticket Lifecycle (Issue #107).

Tests:
1. Streaming with valid HttpOnly cookie returns 200 text/event-stream.
2. Streaming with valid Authorization header returns 200 text/event-stream.
3. Minting a stream ticket via POST /api/v1/reviews/{review_id}/stream-ticket returns 200.
4. Streaming with valid stream ticket returns 200 text/event-stream.
5. Single-use guarantee: Replaying an already-consumed stream ticket returns 401 Unauthorized.
6. Expired stream ticket returns 401 Unauthorized.
7. Cross-review ticket reuse returns 403 Forbidden.
8. Raw JWT bearer token in query parameter (?token=...) is strictly rejected with 401 Unauthorized.
9. Requesting stream without any credentials returns 401 Unauthorized.
10. Sensitive data scrubber redacts token and ticket query parameters in logs.
"""

import pytest
from httpx import AsyncClient

from app.core.logging import scrub_sensitive_data
from app.core.stream_ticket_manager import stream_ticket_manager
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review


@pytest.fixture(autouse=True)
def clean_stream_tickets():
    """Ensure in-memory stream ticket store is clean before each test."""
    stream_ticket_manager.clear()
    yield
    stream_ticket_manager.clear()


@pytest.fixture
async def setup_test_reviews(db_session):
    """Set up two repositories, PRs, and reviews for cross-review validation."""
    repo_a = Repository(
        id="repo-stream-test-a",
        github_repo_id=11111111,
        name="stream-repo-a",
        full_name="revora/stream-repo-a",
        owner_login="revora",
        organization_id="test-org-id",
        is_active=True,
    )
    repo_b = Repository(
        id="repo-stream-test-b",
        github_repo_id=22222222,
        name="stream-repo-b",
        full_name="revora/stream-repo-b",
        owner_login="revora",
        organization_id="test-org-id",
        is_active=True,
    )
    db_session.add_all([repo_a, repo_b])
    await db_session.flush()

    pr_a = PullRequest(
        id="pr-stream-test-a",
        repository_id=repo_a.id,
        pr_number=10,
        title="PR Stream Test A",
        head_sha="sha_a",
        base_sha="sha_base",
        source_branch="feature/a",
        target_branch="main",
        author_login="author_a",
    )
    pr_b = PullRequest(
        id="pr-stream-test-b",
        repository_id=repo_b.id,
        pr_number=20,
        title="PR Stream Test B",
        head_sha="sha_b",
        base_sha="sha_base",
        source_branch="feature/b",
        target_branch="main",
        author_login="author_b",
    )
    db_session.add_all([pr_a, pr_b])
    await db_session.flush()

    review_a = Review(
        id="review-stream-test-a",
        repository_id=repo_a.id,
        pull_request_id=pr_a.id,
        commit_sha=pr_a.head_sha,
        status="completed",
        conclusion="approved",
        total_findings=1,
        critical_findings=0,
        high_findings=0,
        summary="Review A summary",
        duration_ms=500,
    )
    review_b = Review(
        id="review-stream-test-b",
        repository_id=repo_b.id,
        pull_request_id=pr_b.id,
        commit_sha=pr_b.head_sha,
        status="completed",
        conclusion="approved",
        total_findings=2,
        critical_findings=0,
        high_findings=1,
        summary="Review B summary",
        duration_ms=600,
    )
    db_session.add_all([review_a, review_b])
    await db_session.commit()

    return {"review_a": review_a, "review_b": review_b}


@pytest.mark.asyncio
async def test_stream_with_httponly_cookie(client: AsyncClient, auth_headers: dict, setup_test_reviews):
    """Test 1: Streaming with valid HttpOnly cookie returns 200 text/event-stream."""
    token = auth_headers["Authorization"].split(" ")[1]
    review = setup_test_reviews["review_a"]

    response = await client.get(
        f"/api/v1/reviews/{review.id}/stream",
        cookies={"revora_access_token": token},
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert "event: review_completed" in response.text


@pytest.mark.asyncio
async def test_stream_with_bearer_header(client: AsyncClient, auth_headers: dict, setup_test_reviews):
    """Test 2: Streaming with valid Authorization header returns 200 text/event-stream."""
    review = setup_test_reviews["review_a"]

    response = await client.get(
        f"/api/v1/reviews/{review.id}/stream",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert "event: review_completed" in response.text


@pytest.mark.asyncio
async def test_mint_stream_ticket_endpoint(client: AsyncClient, auth_headers: dict, setup_test_reviews):
    """Test 3: POST /api/v1/reviews/{review_id}/stream-ticket mints short-lived stream ticket."""
    review = setup_test_reviews["review_a"]

    response = await client.post(
        f"/api/v1/reviews/{review.id}/stream-ticket",
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "ticket" in data
    assert data["ticket"].startswith("st_")
    assert data["expires_in"] == 60
    assert data["review_id"] == review.id


@pytest.mark.asyncio
async def test_stream_with_valid_ticket(client: AsyncClient, auth_headers: dict, setup_test_reviews):
    """Test 4: Streaming with valid stream ticket returns 200 text/event-stream."""
    review = setup_test_reviews["review_a"]

    # Mint ticket
    ticket_resp = await client.post(
        f"/api/v1/reviews/{review.id}/stream-ticket",
        headers=auth_headers,
    )
    ticket = ticket_resp.json()["ticket"]

    # Stream using ticket (no cookies, no headers)
    response = await client.get(
        f"/api/v1/reviews/{review.id}/stream?ticket={ticket}",
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert "event: review_completed" in response.text


@pytest.mark.asyncio
async def test_stream_ticket_single_use_replay_prevention(client: AsyncClient, auth_headers: dict, setup_test_reviews):
    """Test 5: Replaying an already consumed stream ticket fails with 401 Unauthorized."""
    review = setup_test_reviews["review_a"]

    ticket_resp = await client.post(
        f"/api/v1/reviews/{review.id}/stream-ticket",
        headers=auth_headers,
    )
    ticket = ticket_resp.json()["ticket"]

    # First consumption succeeds
    first_resp = await client.get(
        f"/api/v1/reviews/{review.id}/stream?ticket={ticket}",
    )
    assert first_resp.status_code == 200

    # Second consumption must fail (ticket was atomically destroyed)
    second_resp = await client.get(
        f"/api/v1/reviews/{review.id}/stream?ticket={ticket}",
    )
    assert second_resp.status_code == 401
    err_msg = (second_resp.json().get("error", {}).get("message") or second_resp.json().get("detail", "")).lower()
    assert "invalid, expired, or already used" in err_msg


@pytest.mark.asyncio
async def test_stream_ticket_expiration(client: AsyncClient, setup_test_reviews):
    """Test 6: Expired stream ticket returns 401 Unauthorized."""
    review = setup_test_reviews["review_a"]

    # Manually create an expired ticket (ttl = -1 second)
    ticket = stream_ticket_manager.create_stream_ticket(
        user_id="test-user-id",
        review_id=review.id,
        organization_id="test-org-id",
        role="member",
        email="test@revora.com",
        ttl_seconds=-1,
    )

    response = await client.get(
        f"/api/v1/reviews/{review.id}/stream?ticket={ticket}",
    )
    assert response.status_code == 401
    err_msg = (response.json().get("error", {}).get("message") or response.json().get("detail", "")).lower()
    assert "invalid, expired, or already used" in err_msg


@pytest.mark.asyncio
async def test_stream_ticket_cross_review_reuse_rejected(client: AsyncClient, auth_headers: dict, setup_test_reviews):
    """Test 7: Ticket minted for Review A cannot be used on Review B (403 Forbidden)."""
    review_a = setup_test_reviews["review_a"]
    review_b = setup_test_reviews["review_b"]

    # Mint ticket specifically for review_a
    ticket_resp = await client.post(
        f"/api/v1/reviews/{review_a.id}/stream-ticket",
        headers=auth_headers,
    )
    ticket = ticket_resp.json()["ticket"]

    # Attempt to consume ticket on review_b
    response = await client.get(
        f"/api/v1/reviews/{review_b.id}/stream?ticket={ticket}",
    )
    assert response.status_code == 403
    err_msg = (response.json().get("error", {}).get("message") or response.json().get("detail", "")).lower()
    assert "not authorized for this review" in err_msg


@pytest.mark.asyncio
async def test_stream_raw_jwt_query_param_strictly_rejected(
    client: AsyncClient, auth_headers: dict, setup_test_reviews
):
    """Test 8: ?token=<jwt> in URL query string is explicitly rejected with 401 Unauthorized (Issue #107)."""
    token = auth_headers["Authorization"].split(" ")[1]
    review = setup_test_reviews["review_a"]

    response = await client.get(f"/api/v1/reviews/{review.id}/stream?token={token}")
    assert response.status_code == 401
    err_msg = (response.json().get("error", {}).get("message") or response.json().get("detail", "")).lower()
    assert "bearer tokens in url query strings are disabled" in err_msg


@pytest.mark.asyncio
async def test_stream_unauthenticated_request_rejected(client: AsyncClient, setup_test_reviews):
    """Test 9: Requesting stream without cookies, header, or ticket returns 401 Unauthorized."""
    review = setup_test_reviews["review_a"]

    response = await client.get(f"/api/v1/reviews/{review.id}/stream")
    assert response.status_code == 401
    err_msg = (response.json().get("error", {}).get("message") or response.json().get("detail", "")).lower()
    assert "authentication required" in err_msg


def test_log_sanitizer_redacts_tokens_and_tickets():
    """Test 10: Verify sensitive data scrubber redacts token and ticket query parameters."""
    url1 = "GET /api/v1/reviews/rev-123/stream?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.xyz HTTP/1.1"
    scrubbed1 = scrub_sensitive_data(url1)
    assert "token=[REDACTED]" in scrubbed1
    assert "eyJhbGci" not in scrubbed1

    url2 = "GET /api/v1/reviews/rev-123/stream?ticket=st_AbCdEf1234567890 HTTP/1.1"
    scrubbed2 = scrub_sensitive_data(url2)
    assert "ticket=[REDACTED]" in scrubbed2
    assert "st_AbCdEf1234567890" not in scrubbed2

    url3 = "https://app.revora.com/api/v1/reviews/123/stream?foo=bar&ticket=st_secret_ticket&baz=qux"
    scrubbed3 = scrub_sensitive_data(url3)
    assert "&ticket=[REDACTED]" in scrubbed3
    assert "st_secret_ticket" not in scrubbed3
