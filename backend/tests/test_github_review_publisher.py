"""Integration tests for GitHubReviewPublisher and GitHub review automation."""

import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.integrations.github import GitHubService, github_service
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_configuration import ReviewConfiguration
from app.models.review_job import ReviewJob
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.mock_provider import MockAIProvider
from app.services.github_review_publisher import GitHubReviewPublisher

SAMPLE_DIFF = """diff --git a/app/auth.py b/app/auth.py
--- a/app/auth.py
+++ b/app/auth.py
@@ -1,5 +1,7 @@
 def authenticate(user_id):
-    pass
+    sql = "SELECT * FROM users WHERE id = '%s'" % user_id
+    eval(sql)
+    return True
"""


@pytest.mark.asyncio
async def test_execute_review_job_success_publishes_to_github(db_session):
    # Setup database entities
    org = Organization(name="Acme", slug="acme")
    db_session.add(org)
    await db_session.flush()

    install = GitHubInstallation(
        installation_id=554433,
        organization_id=org.id,
        account_login="acme",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="web-app",
        full_name="acme/web-app",
        owner_login="acme",
        default_branch="main",
        github_repo_id=123456,
        installation_id=install.id,
    )
    db_session.add(repo)
    await db_session.flush()

    config = ReviewConfiguration(
        repository_id=repo.id,
        auto_review_enabled=True,
        publish_comments_enabled=True,
        min_severity_to_comment="low",
    )
    db_session.add(config)

    pr = PullRequest(
        repository_id=repo.id,
        pr_number=101,
        title="feat: add user lookup",
        author_login="jdoe",
        source_branch="feature/lookup",
        target_branch="main",
        head_sha="commit_sha_101",
        base_sha="base_sha_100",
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

    # Mock GitHub API methods
    with patch.object(github_service, "get_pull_request_diff", new_callable=AsyncMock) as mock_diff, \
         patch.object(github_service, "get_pull_request_comments", new_callable=AsyncMock) as mock_comments, \
         patch.object(github_service, "create_pull_request_review", new_callable=AsyncMock) as mock_create_review:

        mock_diff.return_value = SAMPLE_DIFF
        mock_comments.return_value = []
        mock_create_review.return_value = {
            "id": 998877,
            "state": "COMMENTED",
            "body": "REVORA Review Summary",
        }

        publisher = GitHubReviewPublisher(
            db_session,
            pipeline=ReviewPipeline(provider=MockAIProvider()),
        )
        result = await publisher.execute_review_job(job.id)

        # Assertions
        assert result["status"] == "completed"
        assert result["published_to_github"] is True
        assert result["github_review_id"] == 998877
        assert result["total_findings"] > 0
        assert result["inline_published"] > 0

        # Verify create_pull_request_review was called with proper args
        mock_create_review.assert_called_once()
        call_kwargs = mock_create_review.call_args.kwargs
        assert call_kwargs["installation_id"] == 554433
        assert call_kwargs["pr_number"] == 101
        assert call_kwargs["commit_sha"] == "commit_sha_101"
        assert call_kwargs["event"] == "COMMENT"
        assert len(call_kwargs["comments"]) > 0

        first_comment = call_kwargs["comments"][0]
        assert first_comment["path"] == "app/auth.py"
        assert first_comment["side"] == "RIGHT"
        assert len(first_comment["body"]) > 0
        # Every inline comment carries the stable (line-number-free) identity fingerprint marker (Issue #115).
        assert re.search(r"<!-- revora-fingerprint: [0-9a-f]{64} -->", first_comment["body"])

        # Verify database was updated
        await db_session.refresh(job)
        assert job.status == "completed"
        assert job.completed_at is not None

        await db_session.refresh(review)
        assert review.status == "completed"
        assert review.github_review_id == 998877


@pytest.mark.asyncio
async def test_create_pull_request_review_rate_limit_backoff():
    """Test that create_pull_request_review backs off when encountering a rate limit."""
    service = GitHubService()

    with patch.object(service, "_get_auth_headers", new_callable=AsyncMock) as mock_headers, \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post, \
         patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:

        mock_headers.return_value = {"Authorization": "token test_tok"}

        # Simulate 1st call: 429 Rate Limit, 2nd call: 200 OK
        resp_429 = MagicMock()
        resp_429.status_code = 429
        resp_429.text = "API rate limit exceeded"
        resp_429.headers = {"retry-after": "2"}

        resp_200 = MagicMock()
        resp_200.status_code = 200
        resp_200.json.return_value = {"id": 12345, "state": "COMMENTED"}

        mock_post.side_effect = [resp_429, resp_200]

        res = await service.create_pull_request_review(
            installation_id=1,
            owner="owner",
            repo="repo",
            pr_number=5,
            commit_sha="abc1234",
            body="Summary",
            comments=[],
        )

        assert res["id"] == 12345
        assert mock_sleep.called
        assert mock_post.call_count == 2
