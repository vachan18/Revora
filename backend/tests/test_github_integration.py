"""Comprehensive Tests for GitHub Integration & Webhooks."""

import hashlib
import hmac
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.integrations.github import github_service
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.repository import Repository


def generate_test_rsa_key() -> str:
    """Generate an ephemeral RSA private key for testing RS256 JWTs."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")


def create_signature(payload_bytes: bytes, secret: str) -> str:
    mac = hmac.new(secret.encode("utf-8"), msg=payload_bytes, digestmod=hashlib.sha256)
    return f"sha256={mac.hexdigest()}"


@pytest.fixture(autouse=True)
def setup_github_test_config():
    original_app_id = settings.GITHUB_APP_ID
    original_secret = settings.GITHUB_WEBHOOK_SECRET
    original_key = settings.GITHUB_APP_PRIVATE_KEY

    test_pem = generate_test_rsa_key()
    settings.GITHUB_APP_ID = 123456
    settings.GITHUB_WEBHOOK_SECRET = "test-webhook-secret-xyz"
    settings.GITHUB_APP_PRIVATE_KEY = test_pem
    github_service.app_id = 123456
    github_service.webhook_secret = "test-webhook-secret-xyz"
    github_service._private_key = test_pem
    github_service._token_cache.clear()

    yield

    settings.GITHUB_APP_ID = original_app_id
    settings.GITHUB_WEBHOOK_SECRET = original_secret
    settings.GITHUB_APP_PRIVATE_KEY = original_key
    github_service.app_id = original_app_id
    github_service.webhook_secret = original_secret
    github_service._private_key = github_service._load_private_key()
    github_service._token_cache.clear()


@pytest.mark.asyncio
async def test_github_app_jwt_generation():
    """Verify GitHub App RS256 JWT generation."""
    token = github_service.get_app_jwt()
    assert token is not None
    assert len(token.split(".")) == 3  # Standard JWT 3 parts


@pytest.mark.asyncio
async def test_installation_access_token_caching():
    """Verify that installation tokens are cached and reused within expiration."""
    mock_response = MagicMock()
    mock_response.status_code = 201
    mock_response.json.return_value = {"token": "ghs_mocked_token_12345"}

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_response) as mock_post:
        token1 = await github_service.get_installation_access_token(999)
        assert token1 == "ghs_mocked_token_12345"
        assert mock_post.call_count == 1

        # Second call should use cache without hitting network
        token2 = await github_service.get_installation_access_token(999)
        assert token2 == "ghs_mocked_token_12345"
        assert mock_post.call_count == 1


@pytest.mark.asyncio
async def test_webhook_signature_verification_success(client: AsyncClient):
    """Test webhook with valid HMAC signature succeeds."""
    payload = {"zen": "Mind over matter.", "timestamp": datetime.now(timezone.utc).isoformat()}
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = create_signature(payload_bytes, settings.GITHUB_WEBHOOK_SECRET)

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "test-delivery-valid-sig-1",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["event"] == "ping"


@pytest.mark.asyncio
async def test_webhook_signature_verification_invalid(client: AsyncClient):
    """Test webhook with invalid HMAC signature is rejected with 401."""
    payload_bytes = b'{"test": "invalid"}'
    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "test-delivery-invalid-sig",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": "sha256=wrongsignature00000000000000000000000000000000000000000000",
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 401
    assert "Invalid or missing GitHub webhook signature" in response.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_idempotency_duplicate_delivery(client: AsyncClient):
    """Test duplicate delivery ID is detected and ignored gracefully."""
    payload = {"zen": "Keep it simple.", "timestamp": datetime.now(timezone.utc).isoformat()}
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = create_signature(payload_bytes, settings.GITHUB_WEBHOOK_SECRET)
    headers = {
        "X-GitHub-Delivery": "test-delivery-dedup-uuid-1",
        "X-GitHub-Event": "ping",
        "X-Hub-Signature-256": sig,
        "Content-Type": "application/json",
    }

    # First call - processed
    res1 = await client.post("/api/v1/webhooks/github", content=payload_bytes, headers=headers)
    assert res1.status_code == 200
    assert res1.json()["status"] == "success"

    # Second call with same delivery ID - ignored as duplicate
    res2 = await client.post("/api/v1/webhooks/github", content=payload_bytes, headers=headers)
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["status"] == "ignored"
    assert data2["reason"] == "duplicate_delivery"


@pytest.mark.asyncio
async def test_webhook_installation_created_and_deleted(client: AsyncClient, db_session: AsyncSession):
    """Test installation.created registers installation/repos and installation.deleted deactivates them."""
    now_ts = datetime.now(timezone.utc).isoformat()
    created_payload = {
        "action": "created",
        "timestamp": now_ts,
        "installation": {
            "id": 881234,
            "account": {"login": "acme-corp", "type": "Organization"},
            "repository_selection": "selected",
        },
        "repositories": [
            {"id": 501, "name": "core-api", "full_name": "acme-corp/core-api", "private": True},
            {"id": 502, "name": "web-client", "full_name": "acme-corp/web-client", "private": False},
        ],
    }
    created_bytes = json.dumps(created_payload).encode("utf-8")
    sig1 = create_signature(created_bytes, settings.GITHUB_WEBHOOK_SECRET)

    res1 = await client.post(
        "/api/v1/webhooks/github",
        content=created_bytes,
        headers={
            "X-GitHub-Delivery": "install-created-uuid",
            "X-GitHub-Event": "installation",
            "X-Hub-Signature-256": sig1,
            "Content-Type": "application/json",
        },
    )
    assert res1.status_code == 200
    assert res1.json()["status"] == "success"
    assert res1.json()["details"]["repositories_synced"] == 2

    # Now test installation.deleted
    deleted_payload = {
        "action": "deleted",
        "timestamp": now_ts,
        "installation": {
            "id": 881234,
            "account": {"login": "acme-corp"},
        },
    }
    deleted_bytes = json.dumps(deleted_payload).encode("utf-8")
    sig2 = create_signature(deleted_bytes, settings.GITHUB_WEBHOOK_SECRET)

    res2 = await client.post(
        "/api/v1/webhooks/github",
        content=deleted_bytes,
        headers={
            "X-GitHub-Delivery": "install-deleted-uuid",
            "X-GitHub-Event": "installation",
            "X-Hub-Signature-256": sig2,
            "Content-Type": "application/json",
        },
    )
    assert res2.status_code == 200
    assert res2.json()["status"] == "success"
    assert res2.json()["details"]["status"] == "deactivated"


@pytest.mark.asyncio
async def test_webhook_pull_request_lifecycle(client: AsyncClient, db_session: AsyncSession):
    """Test pull_request opened, synchronize, and closed events."""
    now_ts = datetime.now(timezone.utc).isoformat()
    opened_payload = {
        "action": "opened",
        "timestamp": now_ts,
        "repository": {
            "id": 9901,
            "name": "revora-test",
            "full_name": "vachan18/revora-test",
            "owner": {"login": "vachan18"},
            "private": False,
            "default_branch": "main",
        },
        "pull_request": {
            "id": 7701,
            "number": 42,
            "title": "Add Auth Feature",
            "user": {"login": "dev1"},
            "head": {"ref": "feature/auth", "sha": "headsha111111111111111111111111111111"},
            "base": {"ref": "main", "sha": "basesha000000000000000000000000000000"},
            "diff_url": "https://github.com/vachan18/revora-test/pull/42.diff",
        },
    }
    opened_bytes = json.dumps(opened_payload).encode("utf-8")
    sig1 = create_signature(opened_bytes, settings.GITHUB_WEBHOOK_SECRET)

    # 1. PR opened
    res1 = await client.post(
        "/api/v1/webhooks/github",
        content=opened_bytes,
        headers={
            "X-GitHub-Delivery": "pr-opened-uuid",
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig1,
            "Content-Type": "application/json",
        },
    )
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["status"] == "success"
    assert data1["details"]["job_enqueued"] is True

    # 2. PR synchronize with new commit SHA
    sync_payload = {
        "action": "synchronize",
        "timestamp": now_ts,
        "repository": opened_payload["repository"],
        "pull_request": {
            **opened_payload["pull_request"],
            "head": {"ref": "feature/auth", "sha": "headsha222222222222222222222222222222"},
        },
    }
    sync_bytes = json.dumps(sync_payload).encode("utf-8")
    sig2 = create_signature(sync_bytes, settings.GITHUB_WEBHOOK_SECRET)

    res2 = await client.post(
        "/api/v1/webhooks/github",
        content=sync_bytes,
        headers={
            "X-GitHub-Delivery": "pr-sync-uuid",
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig2,
            "Content-Type": "application/json",
        },
    )
    assert res2.status_code == 200
    assert res2.json()["details"]["job_enqueued"] is True

    # 3. PR closed
    closed_payload = {
        "action": "closed",
        "timestamp": now_ts,
        "repository": opened_payload["repository"],
        "pull_request": {
            **opened_payload["pull_request"],
            "merged": True,
        },
    }
    closed_bytes = json.dumps(closed_payload).encode("utf-8")
    sig3 = create_signature(closed_bytes, settings.GITHUB_WEBHOOK_SECRET)

    res3 = await client.post(
        "/api/v1/webhooks/github",
        content=closed_bytes,
        headers={
            "X-GitHub-Delivery": "pr-closed-uuid",
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig3,
            "Content-Type": "application/json",
        },
    )
    assert res3.status_code == 200
    assert res3.json()["details"]["state"] == "merged"


@pytest.mark.asyncio
async def test_integration_status_endpoint(client: AsyncClient, auth_headers: dict):
    """Test /api/v1/integrations/github/status returns configuration."""
    response = await client.get("/api/v1/integrations/github/status", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["configured"] is True
    assert data["app_id"] == 123456
    assert data["webhook_configured"] is True


@pytest.mark.asyncio
async def test_integration_sync_endpoint(client: AsyncClient, db_session: AsyncSession, auth_headers: dict):
    """Test /api/v1/integrations/github/sync endpoint with mocked GitHub API."""
    # Pre-populate organization and installation
    # Same tenant as auth_headers; cross-tenant sync is covered in test_audit_security_regressions.py
    org = Organization(id="test-org-id", name="Test Sync Org", slug="test-sync-org", billing_plan="free")
    db_session.add(org)
    await db_session.flush()

    install = GitHubInstallation(
        installation_id=554433,
        organization_id=org.id,
        account_login="test-sync-org",
        is_active=True,
    )
    db_session.add(install)
    await db_session.commit()

    mock_repos = [
        {
            "id": 1001,
            "name": "microservice-auth",
            "full_name": "test-sync-org/microservice-auth",
            "private": True,
            "default_branch": "main",
            "owner": {"login": "test-sync-org"},
        },
        {
            "id": 1002,
            "name": "microservice-billing",
            "full_name": "test-sync-org/microservice-billing",
            "private": False,
            "default_branch": "master",
            "owner": {"login": "test-sync-org"},
        },
    ]

    with patch.object(github_service, "get_installation_repositories", new_callable=AsyncMock) as mock_get_repos:
        mock_get_repos.return_value = mock_repos

        response = await client.post(
            "/api/v1/integrations/github/sync",
            json={"installation_id": 554433},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["synced_count"] == 2
        assert len(data["repositories"]) == 2
        assert data["repositories"][0]["full_name"] == "test-sync-org/microservice-auth"


@pytest.mark.asyncio
async def test_integration_pull_requests_and_diff(client: AsyncClient, db_session: AsyncSession, auth_headers: dict):
    """Test fetching PRs and unified diff via integrations API."""
    # Same tenant as auth_headers; cross-tenant access is covered in test_audit_security_regressions.py
    org = Organization(id="test-org-id", name="Diff Org", slug="diff-org", billing_plan="free")
    db_session.add(org)
    await db_session.flush()

    install = GitHubInstallation(
        installation_id=776655,
        organization_id=org.id,
        account_login="diff-org",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    repo = Repository(
        github_repo_id=98765,
        organization_id=org.id,
        installation_id=install.id,
        name="web-app",
        full_name="diff-org/web-app",
        owner_login="diff-org",
        default_branch="main",
        is_active=True,
    )
    db_session.add(repo)
    await db_session.commit()
    await db_session.refresh(repo)

    mock_prs = [
        {
            "id": 332211,
            "number": 15,
            "title": "Refactor auth middleware",
            "state": "open",
            "user": {"login": "alice"},
            "head": {"ref": "feature/refactor", "sha": "abc123head"},
            "base": {"ref": "main", "sha": "abc123base"},
            "diff_url": "https://github.com/diff-org/web-app/pull/15.diff",
        }
    ]

    mock_diff = "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1,3 +1,4 @@\n+print('hello')"

    with patch.object(github_service, "get_pull_requests", new_callable=AsyncMock) as mock_get_prs, \
         patch.object(github_service, "get_pull_request_diff", new_callable=AsyncMock) as mock_get_diff:

        mock_get_prs.return_value = mock_prs
        mock_get_diff.return_value = mock_diff

        # 1. Fetch & sync PRs
        prs_resp = await client.get(
            f"/api/v1/integrations/github/repositories/{repo.id}/pull-requests",
            headers=auth_headers,
        )
        assert prs_resp.status_code == 200
        prs_data = prs_resp.json()
        assert len(prs_data) == 1
        assert prs_data[0]["pr_number"] == 15

        # 2. Fetch diff
        diff_resp = await client.get(
            f"/api/v1/integrations/github/repositories/{repo.id}/pull-requests/15/diff",
            headers=auth_headers,
        )
        assert diff_resp.status_code == 200
        diff_data = diff_resp.json()
        assert diff_data["pr_number"] == 15
        assert "diff --git a/app.py" in diff_data["diff"]
