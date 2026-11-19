"""Comprehensive End-to-End System Test Suite across Phase 1, 2, and 3."""

import hashlib
import hmac
import json
from datetime import datetime, timezone

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.integrations.github import github_service


def generate_test_rsa_key() -> str:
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
def setup_test_environment():
    orig_app_id = settings.GITHUB_APP_ID
    orig_secret = settings.GITHUB_WEBHOOK_SECRET
    orig_key = settings.GITHUB_APP_PRIVATE_KEY

    pem = generate_test_rsa_key()
    settings.GITHUB_APP_ID = 987654
    settings.GITHUB_WEBHOOK_SECRET = "e2e-webhook-secret-999"
    settings.GITHUB_APP_PRIVATE_KEY = pem
    github_service.app_id = 987654
    github_service.webhook_secret = "e2e-webhook-secret-999"
    github_service._private_key = pem
    github_service._token_cache.clear()

    yield

    settings.GITHUB_APP_ID = orig_app_id
    settings.GITHUB_WEBHOOK_SECRET = orig_secret
    settings.GITHUB_APP_PRIVATE_KEY = orig_key
    github_service.app_id = orig_app_id
    github_service.webhook_secret = orig_secret
    github_service._private_key = github_service._load_private_key()
    github_service._token_cache.clear()


@pytest.mark.asyncio
async def test_full_system_lifecycle_e2e(client: AsyncClient, db_session: AsyncSession):
    """Full lifecycle: Register -> Login -> Create Repo -> Ingest Webhooks -> Review -> Findings -> Analytics."""

    # ─────────────────────────────────────────────────────────────
    # STEP 1: Registration & Login Flow
    # ─────────────────────────────────────────────────────────────
    reg_payload = {
        "email": "lead.architect@revora.ai",
        "password": "SecurePassword123!",
        "full_name": "Lead Architect",
        "organization_name": "Revora Core Systems",
    }
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201, f"Registration failed: {reg_res.text}"
    auth_data = reg_res.json()
    token = auth_data["access_token"]
    org_id = auth_data["organization_id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Verify /me endpoint
    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["user_id"] == auth_data["user_id"]
    assert me_res.json()["role"] == "admin"

    # ─────────────────────────────────────────────────────────────
    # STEP 2: Repository Management (Phase 2 & Phase 3)
    # ─────────────────────────────────────────────────────────────
    repo_payload = {
        "name": "revora-engine",
        "full_name": "revora-core/revora-engine",
        "owner_login": "revora-core",
        "github_repo_id": 1002003,
        "organization_id": org_id,
        "is_private": True,
        "default_branch": "main",
    }
    repo_res = await client.post("/api/v1/repositories", json=repo_payload, headers=headers)
    assert repo_res.status_code == 201, f"Repo creation failed: {repo_res.text}"
    repo = repo_res.json()
    repo_id = repo["id"]
    assert repo["full_name"] == "revora-core/revora-engine"

    # List repositories
    list_repos_res = await client.get("/api/v1/repositories", headers=headers)
    assert list_repos_res.status_code == 200
    assert list_repos_res.json()["total"] >= 1

    # ─────────────────────────────────────────────────────────────
    # STEP 3: Webhook Ingestion & Idempotency (Phase 3)
    # ─────────────────────────────────────────────────────────────
    # 3a. installation.created event
    inst_payload = {
        "action": "created",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "installation": {
            "id": 445566,
            "account": {"login": "revora-core", "type": "Organization"},
            "repository_selection": "selected",
        },
        "repositories": [
            {
                "id": 1002003,
                "name": "revora-engine",
                "full_name": "revora-core/revora-engine",
                "private": True,
            }
        ],
    }
    inst_bytes = json.dumps(inst_payload).encode("utf-8")
    inst_sig = create_signature(inst_bytes, settings.GITHUB_WEBHOOK_SECRET)

    wh_inst_res = await client.post(
        "/api/v1/webhooks/github",
        content=inst_bytes,
        headers={
            "X-GitHub-Delivery": "e2e-delivery-install-01",
            "X-GitHub-Event": "installation",
            "X-Hub-Signature-256": inst_sig,
            "Content-Type": "application/json",
        },
    )
    assert wh_inst_res.status_code == 200
    assert wh_inst_res.json()["status"] == "success"

    # 3b. Webhook deduplication test (same delivery ID)
    dup_res = await client.post(
        "/api/v1/webhooks/github",
        content=inst_bytes,
        headers={
            "X-GitHub-Delivery": "e2e-delivery-install-01",
            "X-GitHub-Event": "installation",
            "X-Hub-Signature-256": inst_sig,
            "Content-Type": "application/json",
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["status"] == "ignored"
    assert dup_res.json()["reason"] == "duplicate_delivery"

    # 3c. Webhook signature rejection test
    bad_sig_res = await client.post(
        "/api/v1/webhooks/github",
        content=b'{"test": "unauthorized"}',
        headers={
            "X-GitHub-Delivery": "e2e-delivery-invalid-sig",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": "sha256=0000000000000000000000000000000000000000000000000000000000000000",
            "Content-Type": "application/json",
        },
    )
    assert bad_sig_res.status_code == 401

    # 3d. pull_request.opened event
    pr_opened_payload = {
        "action": "opened",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "repository": {
            "id": 1002003,
            "name": "revora-engine",
            "full_name": "revora-core/revora-engine",
            "owner": {"login": "revora-core"},
            "private": True,
            "default_branch": "main",
        },
        "pull_request": {
            "id": 999111,
            "number": 101,
            "title": "feat: security sanitizer and jwt validation",
            "user": {"login": "security-dev"},
            "head": {"ref": "feature/sanitizer", "sha": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2"},
            "base": {"ref": "main", "sha": "0000000000000000000000000000000000000000"},
            "diff_url": "https://github.com/revora-core/revora-engine/pull/101.diff",
        },
    }
    pr_bytes = json.dumps(pr_opened_payload).encode("utf-8")
    pr_sig = create_signature(pr_bytes, settings.GITHUB_WEBHOOK_SECRET)

    wh_pr_res = await client.post(
        "/api/v1/webhooks/github",
        content=pr_bytes,
        headers={
            "X-GitHub-Delivery": "e2e-delivery-pr-opened-01",
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": pr_sig,
            "Content-Type": "application/json",
        },
    )
    assert wh_pr_res.status_code == 200
    assert wh_pr_res.json()["details"]["job_enqueued"] is True

    # 3e. Verify PR exists in PullRequest API
    prs_list_res = await client.get(f"/api/v1/pull-requests?repository_id={repo_id}", headers=headers)
    assert prs_list_res.status_code == 200
    pr_items = prs_list_res.json()["items"]
    assert len(pr_items) >= 1
    target_pr = pr_items[0]
    pr_id = target_pr["id"]
    assert target_pr["pr_number"] == 101
    assert target_pr["state"] == "open"

    # ─────────────────────────────────────────────────────────────
    # STEP 4: Review & Findings Workflow (Phase 2 Domain)
    # ─────────────────────────────────────────────────────────────
    # Check Review created by webhook
    reviews_res = await client.get(f"/api/v1/reviews?pull_request_id={pr_id}", headers=headers)
    assert reviews_res.status_code == 200
    reviews = reviews_res.json()["items"]
    assert len(reviews) >= 1
    review_id = reviews[0]["id"]
    assert reviews[0]["commit_sha"] == "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2"

    # Create Review Finding
    finding_payload = {
        "review_id": review_id,
        "repository_id": repo_id,
        "file_path": "backend/app/core/security.py",
        "line_start": 42,
        "line_end": 45,
        "category": "security",
        "severity": "critical",
        "title": "Potential timing attack in signature comparison",
        "message": "Use hmac.compare_digest instead of standard equality comparison.",
        "remediation_snippet": "if hmac.compare_digest(signature, expected_signature):",
    }
    create_finding_res = await client.post("/api/v1/findings", json=finding_payload, headers=headers)
    assert create_finding_res.status_code == 201, f"Finding creation failed: {create_finding_res.text}"
    finding = create_finding_res.json()
    finding_id = finding["id"]
    assert finding["severity"] == "critical"
    assert finding["is_resolved"] is False

    # Resolve Finding
    update_finding_res = await client.patch(
        f"/api/v1/findings/{finding_id}",
        json={"is_resolved": True},
        headers=headers,
    )
    assert update_finding_res.status_code == 200
    assert update_finding_res.json()["is_resolved"] is True

    # ─────────────────────────────────────────────────────────────
    # STEP 5: Webhook PR Closed / Merged Transition
    # ─────────────────────────────────────────────────────────────
    pr_closed_payload = {
        "action": "closed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "repository": pr_opened_payload["repository"],
        "pull_request": {
            **pr_opened_payload["pull_request"],
            "merged": True,
        },
    }
    pr_closed_bytes = json.dumps(pr_closed_payload).encode("utf-8")
    pr_closed_sig = create_signature(pr_closed_bytes, settings.GITHUB_WEBHOOK_SECRET)

    wh_closed_res = await client.post(
        "/api/v1/webhooks/github",
        content=pr_closed_bytes,
        headers={
            "X-GitHub-Delivery": "e2e-delivery-pr-closed-01",
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": pr_closed_sig,
            "Content-Type": "application/json",
        },
    )
    assert wh_closed_res.status_code == 200
    assert wh_closed_res.json()["details"]["state"] == "merged"

    # Verify PR state is merged in API
    get_pr_res = await client.get(f"/api/v1/pull-requests/{pr_id}", headers=headers)
    assert get_pr_res.status_code == 200
    assert get_pr_res.json()["state"] == "merged"

    # ─────────────────────────────────────────────────────────────
    # STEP 6: Analytics Dashboard Verification
    # ─────────────────────────────────────────────────────────────
    analytics_res = await client.get("/api/v1/analytics/dashboard", headers=headers)
    assert analytics_res.status_code == 200
    analytics_data = analytics_res.json()
    assert analytics_data["active_repositories"] >= 1
    assert analytics_data["total_reviews"] >= 1
    assert analytics_data["severities"]["critical"] >= 1

    # ─────────────────────────────────────────────────────────────
    # STEP 7: Health & Root Redirect
    # ─────────────────────────────────────────────────────────────
    health_res = await client.get("/api/v1/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "healthy"

    root_res = await client.get("/", follow_redirects=False)
    assert root_res.status_code in (302, 307)
    assert root_res.headers["location"] == "/docs"
