"""Webhook and Review Automation Endpoint Integration Tests."""

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.github import github_service
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_job import ReviewJob
from app.services.github_review_publisher import GitHubReviewPublisher

SAMPLE_DIFF = """diff --git a/app/service.py b/app/service.py
--- a/app/service.py
+++ b/app/service.py
@@ -1,3 +1,5 @@
 def handle():
+    x = 10
+    eval("2 + 2")
     return True
"""


@pytest.mark.asyncio
async def test_webhook_pr_opened_dispatches_review_publisher(client: AsyncClient, db_session: AsyncSession):
    payload = {
        "action": "opened",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "repository": {
            "id": 998811,
            "name": "auto-repo",
            "full_name": "org/auto-repo",
            "owner": {"login": "org"},
            "private": False,
            "default_branch": "main",
        },
        "pull_request": {
            "id": 112233,
            "number": 7,
            "title": "feat: test webhook pr",
            "head": {"sha": "sha_pr_opened_123", "ref": "feat/opened"},
            "base": {"sha": "sha_base_000", "ref": "main"},
            "user": {"login": "dev1"},
        },
    }
    body_bytes = json.dumps(payload).encode("utf-8")

    with patch.object(github_service, "verify_webhook_signature", return_value=True), \
         patch.object(GitHubReviewPublisher, "execute_review_job", new_callable=AsyncMock):

        headers = {
            "X-GitHub-Event": "pull_request",
            "X-GitHub-Delivery": "delivery_opened_12345",
            "X-Hub-Signature-256": "sha256=mocked",
            "Content-Type": "application/json",
        }

        resp = await client.post("/api/v1/webhooks/github", content=body_bytes, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert data["details"]["job_enqueued"] is True


@pytest.mark.asyncio
async def test_review_job_endpoints(client: AsyncClient, db_session: AsyncSession, auth_headers: dict):
    # Setup PR and ReviewJob matching user's org session
    org = Organization(id="test-org-id", name="TestOrg", slug="testorg")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="job-repo",
        full_name="testorg/job-repo",
        owner_login="testorg",
        default_branch="main",
        github_repo_id=654321,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        repository_id=repo.id,
        pr_number=12,
        title="PR for Job Test",
        author_login="author",
        source_branch="head-branch",
        target_branch="main",
        head_sha="head_sha_99",
        base_sha="base_sha_88",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        pull_request_id=pr.id,
        repository_id=repo.id,
        commit_sha=pr.head_sha,
        status="pending",
    )
    db_session.add(review)
    await db_session.flush()

    job = ReviewJob(
        repository_id=repo.id,
        pull_request_id=pr.id,
        review_id=review.id,
        status="queued",
    )
    db_session.add(job)
    await db_session.commit()

    # 1. GET /api/v1/reviews/jobs/{id}/status
    status_resp = await client.get(f"/api/v1/reviews/jobs/{job.id}/status", headers=auth_headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "queued"

    # 2. POST /api/v1/reviews/jobs/{id}/execute
    with patch.object(github_service, "get_pull_request_diff", new_callable=AsyncMock) as mock_diff, \
         patch.object(github_service, "get_pull_request_comments", new_callable=AsyncMock) as mock_comments, \
         patch.object(github_service, "create_pull_request_review", new_callable=AsyncMock) as mock_review:

        mock_diff.return_value = SAMPLE_DIFF
        mock_comments.return_value = []
        mock_review.return_value = {"id": 887766, "state": "COMMENTED"}

        exec_resp = await client.post(f"/api/v1/reviews/jobs/{job.id}/execute", headers=auth_headers)
        assert exec_resp.status_code == 200
        assert exec_resp.json()["status"] == "completed"

    # Verify status endpoint shows completed
    status_resp2 = await client.get(f"/api/v1/reviews/jobs/{job.id}/status", headers=auth_headers)
    assert status_resp2.status_code == 200
    assert status_resp2.json()["status"] == "completed"
