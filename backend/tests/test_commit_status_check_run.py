"""Unit & Integration Tests for GitHub Check Run and Commit Status Reporter (Phase 7.7 / Issue #19)."""

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.github import github_service
from app.models.github_installation import GitHubInstallation
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_job import ReviewJob
from app.review_engine.schemas import EngineFinding, ReviewEngineResult, ReviewSummary, Severity
from app.services.github_review_publisher import GitHubReviewPublisher


@pytest.mark.asyncio
async def test_check_run_and_commit_status_failure_on_critical_findings(db_session: AsyncSession):
    # Setup models
    org = Organization(name="StatusOrg", slug="status-org")
    db_session.add(org)
    await db_session.flush()

    install = GitHubInstallation(
        organization_id=org.id,
        installation_id=556677,
        account_login="status-org",
        account_type="Organization",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="status-repo",
        full_name="status-org/status-repo",
        owner_login="status-org",
        default_branch="main",
        github_repo_id=123987,
        installation_id=install.id,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        repository_id=repo.id,
        pr_number=42,
        title="feat: add dangerous sink",
        author_login="dev",
        source_branch="feature",
        target_branch="main",
        head_sha="head_sha_critical_123",
        base_sha="base_sha_000",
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

    diff_text = """diff --git a/app/vuln.py b/app/vuln.py
--- a/app/vuln.py
+++ b/app/vuln.py
@@ -1,3 +1,4 @@
 def query():
+    eval("insecure_code")
     return True
"""
    critical_finding = EngineFinding(
        file_path="app/vuln.py",
        line_start=2,
        line_end=2,
        severity=Severity.CRITICAL,
        category="security",
        title="Dangerous Eval",
        description="Remote code execution via eval",
        technical_evidence="eval('insecure_code')",
        potential_impact="RCE",
        suggested_remediation="Do not use eval",
        confidence_score=0.95,
    )
    mock_pipeline_result = ReviewEngineResult(
        commit_sha=pr.head_sha,
        findings=[critical_finding],
        summary=ReviewSummary(
            total_findings=1,
            critical_count=1,
            high_count=0,
            medium_count=0,
            low_count=0,
            info_count=0,
            conclusion="changes_requested",
            duration_ms=500,
        ),
    )

    with patch.object(github_service, "get_pull_request_diff", new_callable=AsyncMock, return_value=diff_text), \
         patch.object(github_service, "create_check_run", new_callable=AsyncMock, return_value={"id": 999111}) as mock_create_cr, \
         patch.object(github_service, "update_check_run", new_callable=AsyncMock, return_value={"id": 999111}) as mock_update_cr, \
         patch.object(github_service, "create_commit_status", new_callable=AsyncMock, return_value={}) as mock_commit_status, \
         patch.object(github_service, "get_pull_request_comments", new_callable=AsyncMock, return_value=[]), \
         patch.object(github_service, "create_pull_request_review", new_callable=AsyncMock, return_value={"id": 1}):

        publisher = GitHubReviewPublisher(session=db_session)
        publisher.pipeline.run = AsyncMock(return_value=mock_pipeline_result)

        res = await publisher.execute_review_job(job.id)
        assert res["status"] == "completed"

        # Check check-run initial call
        mock_create_cr.assert_called_once_with(
            installation_id=556677,
            owner="status-org",
            repo="status-repo",
            name="revora/security-review",
            head_sha="head_sha_critical_123",
            status="in_progress",
            output={
                "title": "Review in Progress",
                "summary": "REVORA automated security and code intelligence review in progress.",
            },
        )

        # Check check-run final update: MUST conclude as 'failure' due to critical finding
        mock_update_cr.assert_called_once()
        _, update_kwargs = mock_update_cr.call_args
        assert update_kwargs["check_run_id"] == 999111
        assert update_kwargs["status"] == "completed"
        assert update_kwargs["conclusion"] == "failure"

        # Check commit status calls: first 'pending', then 'failure'
        assert mock_commit_status.call_count == 2
        first_call = mock_commit_status.call_args_list[0][1]
        assert first_call["state"] == "pending"
        second_call = mock_commit_status.call_args_list[1][1]
        assert second_call["state"] == "failure"
        assert "Blocking Critical/High findings" in second_call["description"]
