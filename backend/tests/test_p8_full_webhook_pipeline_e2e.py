"""Comprehensive End-to-End Webhook-to-Review Automated Pipeline Integration Tests (Phase 8 / Issue #20).

Validates the full review lifecycle:
Webhook Ingestion -> HMAC Verification -> Event Dispatch -> Diff Parser ->
Static Security Scanners -> AI Review -> Validation & Deduplication ->
Database Persistence -> GitHub Comments & Check Runs -> Re-review on synchronize ->
Resolution Tracking.
"""

import hashlib
import hmac
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.integrations.github import github_service
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.review_job import ReviewJob
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.mock_provider import MockAIProvider
from app.services.github_review_publisher import GitHubReviewPublisher


def make_hmac_signature(payload_bytes: bytes, secret: str) -> str:
    mac = hmac.new(secret.encode("utf-8"), msg=payload_bytes, digestmod=hashlib.sha256)
    return f"sha256={mac.hexdigest()}"


VULNERABLE_DIFF_COMMIT_1 = """diff --git a/backend/app/auth.py b/backend/app/auth.py
--- a/backend/app/auth.py
+++ b/backend/app/auth.py
@@ -1,4 +1,7 @@
 import subprocess
 
 def authenticate_user(token):
+    # Dangerous shell injection vulnerability
+    subprocess.Popen(f"echo {token}", shell=True)
+    api_key = "AKIAIOSFODNN7EXAMPLE1"
     return True
"""

FIXED_DIFF_COMMIT_2 = """diff --git a/backend/app/auth.py b/backend/app/auth.py
--- a/backend/app/auth.py
+++ b/backend/app/auth.py
@@ -1,7 +1,6 @@
-import subprocess
+import shlex
 
 def authenticate_user(token):
-    subprocess.Popen(f"echo {token}", shell=True)
+    # Sanitized and fixed
     return True
"""


@pytest.mark.asyncio
async def test_full_webhook_to_review_pipeline_e2e(client: AsyncClient, db_session: AsyncSession):
    # ─────────────────────────────────────────────────────────────
    # 1. Base Setup: Organization, Repository & GitHub Installation
    # ─────────────────────────────────────────────────────────────
    org = Organization(name="PipelineOrg", slug="pipeline-org")
    db_session.add(org)
    await db_session.flush()

    install = GitHubInstallation(
        organization_id=org.id,
        installation_id=778899,
        account_login="pipeline-org",
        account_type="Organization",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="secure-api",
        full_name="pipeline-org/secure-api",
        owner_login="pipeline-org",
        default_branch="main",
        github_repo_id=987123,
        installation_id=install.id,
    )
    db_session.add(repo)
    await db_session.commit()

    webhook_secret = settings.GITHUB_WEBHOOK_SECRET or "pipeline-test-secret"
    settings.GITHUB_WEBHOOK_SECRET = webhook_secret
    github_service.webhook_secret = webhook_secret

    # ─────────────────────────────────────────────────────────────
    # 2. Ingest Webhook: pull_request.opened
    # ─────────────────────────────────────────────────────────────
    now_ts = datetime.now(timezone.utc).isoformat()
    pr_opened_payload = {
        "action": "opened",
        "timestamp": now_ts,
        "repository": {
            "id": 987123,
            "name": "secure-api",
            "full_name": "pipeline-org/secure-api",
            "owner": {"login": "pipeline-org"},
            "private": True,
            "default_branch": "main",
        },
        "pull_request": {
            "id": 110022,
            "number": 55,
            "title": "feat: add user auth handler",
            "user": {"login": "dev-engineer"},
            "head": {"ref": "feature/auth", "sha": "commit_sha_vuln_001"},
            "base": {"ref": "main", "sha": "commit_sha_base_000"},
            "diff_url": "https://github.com/pipeline-org/secure-api/pull/55.diff",
        },
        "installation": {"id": 778899},
    }
    payload_bytes = json.dumps(pr_opened_payload).encode("utf-8")
    sig = make_hmac_signature(payload_bytes, webhook_secret)

    headers = {
        "X-GitHub-Event": "pull_request",
        "X-GitHub-Delivery": "delivery-pipeline-01",
        "X-Hub-Signature-256": sig,
        "Content-Type": "application/json",
    }

    # Post webhook with background auto-runner mocked so test can synchronously execute and assert
    with patch.object(GitHubReviewPublisher, "execute_review_job", new_callable=AsyncMock):
        resp = await client.post("/api/v1/webhooks/github", content=payload_bytes, headers=headers)
        assert resp.status_code == 200, f"Webhook ingestion failed: {resp.text}"
        assert resp.json()["status"] == "success"
        assert resp.json()["details"]["job_enqueued"] is True

    # ─────────────────────────────────────────────────────────────
    # 3. Assert Database State after Webhook Ingestion
    # ─────────────────────────────────────────────────────────────
    pr_stmt = select(PullRequest).where(PullRequest.repository_id == repo.id, PullRequest.pr_number == 55)
    pr = (await db_session.execute(pr_stmt)).scalar_one_or_none()
    assert pr is not None
    assert pr.head_sha == "commit_sha_vuln_001"
    assert pr.state == "open"

    job_stmt = select(ReviewJob).where(ReviewJob.pull_request_id == pr.id)
    job = (await db_session.execute(job_stmt)).scalar_one_or_none()
    assert job is not None
    assert job.status == "queued"

    # ─────────────────────────────────────────────────────────────
    # 4. Execute Review Pipeline & GitHub Feedback Loop
    # ─────────────────────────────────────────────────────────────
    mock_gh_review = {"id": 123456, "state": "COMMENTED"}
    mock_check_run = {"id": 654321, "status": "in_progress"}

    with patch.object(github_service, "get_pull_request_diff", new_callable=AsyncMock, return_value=VULNERABLE_DIFF_COMMIT_1) as mock_diff, \
         patch.object(github_service, "get_pull_request_comments", new_callable=AsyncMock, return_value=[]), \
         patch.object(github_service, "create_pull_request_review", new_callable=AsyncMock, return_value=mock_gh_review) as mock_pub_review, \
         patch.object(github_service, "create_check_run", new_callable=AsyncMock, return_value=mock_check_run) as mock_cr, \
         patch.object(github_service, "update_check_run", new_callable=AsyncMock, return_value=mock_check_run) as mock_update_cr, \
         patch.object(github_service, "create_commit_status", new_callable=AsyncMock, return_value={}) as mock_cs:

        # Use live ReviewPipeline configured with MockAIProvider
        mock_provider = MockAIProvider()
        pipeline = ReviewPipeline(provider=mock_provider)
        publisher = GitHubReviewPublisher(session=db_session, pipeline=pipeline)

        exec_result = await publisher.execute_review_job(job.id)

        # 4a. Verify publisher execution output
        assert exec_result["status"] == "completed"
        assert exec_result["total_findings"] >= 1
        assert exec_result["published_to_github"] is True
        assert exec_result["github_review_id"] == 123456

        # 4b. Verify GitHub API calls were made
        mock_diff.assert_called_once()
        mock_pub_review.assert_called_once()
        mock_cr.assert_called_once()
        mock_update_cr.assert_called_once()
        assert mock_cs.call_count == 2  # pending, then failure

    # ─────────────────────────────────────────────────────────────
    # 5. Assert Review Findings Persistence in Database
    # ─────────────────────────────────────────────────────────────
    review_stmt = select(Review).where(Review.id == job.review_id)
    review = (await db_session.execute(review_stmt)).scalar_one()
    assert review.status == "completed"
    assert review.github_review_id == 123456

    findings_stmt = select(ReviewFinding).where(ReviewFinding.review_id == review.id)
    findings = (await db_session.execute(findings_stmt)).scalars().all()
    assert len(findings) >= 1
    # Check that security scanning identified the injection or credential
    assert any("subprocess" in f.message or "Popen" in f.message or "shell" in f.message or "injection" in f.title.lower() for f in findings)
    assert all(not f.is_resolved for f in findings)

    # ─────────────────────────────────────────────────────────────
    # 6. Re-Review Handling: pull_request.synchronize
    # ─────────────────────────────────────────────────────────────
    pr_sync_payload = {
        "action": "synchronize",
        "timestamp": now_ts,
        "repository": pr_opened_payload["repository"],
        "pull_request": {
            **pr_opened_payload["pull_request"],
            "head": {"ref": "feature/auth", "sha": "commit_sha_clean_002"},
        },
        "installation": {"id": 778899},
    }
    sync_bytes = json.dumps(pr_sync_payload).encode("utf-8")
    sync_sig = make_hmac_signature(sync_bytes, webhook_secret)

    headers_sync = {
        "X-GitHub-Event": "pull_request",
        "X-GitHub-Delivery": "delivery-pipeline-02",
        "X-Hub-Signature-256": sync_sig,
        "Content-Type": "application/json",
    }

    with patch.object(GitHubReviewPublisher, "execute_review_job", new_callable=AsyncMock):
        resp_sync = await client.post("/api/v1/webhooks/github", content=sync_bytes, headers=headers_sync)
        assert resp_sync.status_code == 200
        assert resp_sync.json()["details"]["job_enqueued"] is True

    # 6a. Execute the second review job on clean commit
    job_sync_stmt = (
        select(ReviewJob)
        .where(ReviewJob.pull_request_id == pr.id)
        .order_by(ReviewJob.created_at.desc())
    )
    job_sync = (await db_session.execute(job_sync_stmt)).scalars().first()
    assert job_sync.id != job.id

    with patch.object(github_service, "get_pull_request_diff", new_callable=AsyncMock, return_value=FIXED_DIFF_COMMIT_2), \
         patch.object(github_service, "get_pull_request_comments", new_callable=AsyncMock, return_value=[]), \
         patch.object(github_service, "create_pull_request_review", new_callable=AsyncMock, return_value={"id": 654321}), \
         patch.object(github_service, "create_check_run", new_callable=AsyncMock, return_value={"id": 777}), \
         patch.object(github_service, "update_check_run", new_callable=AsyncMock, return_value={"id": 777}) as mock_sync_cr, \
         patch.object(github_service, "create_commit_status", new_callable=AsyncMock, return_value={}) as mock_sync_cs:

        publisher_sync = GitHubReviewPublisher(session=db_session, pipeline=ReviewPipeline(provider=MockAIProvider()))
        sync_result = await publisher_sync.execute_review_job(job_sync.id)

        assert sync_result["status"] == "completed"
        # The fixed code has resolved findings!
        assert sync_result["resolved_findings_count"] >= 1

        # Check run conclusion must be SUCCESS on clean commit
        _, sync_cr_kwargs = mock_sync_cr.call_args
        assert sync_cr_kwargs["conclusion"] == "success"

        # Final commit status must be SUCCESS
        final_cs = mock_sync_cs.call_args_list[-1][1]
        assert final_cs["state"] == "success"
        assert "checks passed" in final_cs["description"]

    # ─────────────────────────────────────────────────────────────
    # 7. Verify Resolved Status Persisted in Database
    # ─────────────────────────────────────────────────────────────
    all_repo_findings_stmt = select(ReviewFinding).where(ReviewFinding.repository_id == repo.id)
    updated_findings = (await db_session.execute(all_repo_findings_stmt)).scalars().all()
    # At least the fixed command injection finding is now marked resolved
    assert any(f.is_resolved for f in updated_findings)
