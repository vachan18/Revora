"""Integration Tests for Application Integration with Notification Intelligence (Issue #94).

Verifies authoritative backend event emission from:
- GitHub Webhook Ingestion (App installed/uninstalled, PR opened/sync, delivery failed)
- PR Review Pipeline (review started, completed, gate blocked, failed)
- Security Findings (secrets exposed, critical/high findings, resolved findings)
- AI Provider Settings (health check failure, quota exceeded)
"""

import json
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_provider import AIProvider
from app.models.github_installation import GitHubInstallation
from app.models.notification import Notification
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_job import ReviewJob
from app.models.user import User
from app.review_engine.schemas import (
    EngineFinding,
    ReviewCategory,
    ReviewEngineResult,
    ReviewSummary,
    SecurityCategory,
    Severity,
)
from app.services.github_review_publisher import GitHubReviewPublisher
from app.services.settings_service import SettingsService
from app.services.webhook_service import WebhookService


@pytest.fixture
async def setup_org_and_user(db_session: AsyncSession):
    org = Organization(id="notif-org-1", name="Acme Corp", slug="acme")
    db_session.add(org)
    await db_session.flush()

    user = User(
        id="notif-user-1",
        email="developer@acme.test",
        hashed_password="fakehash123",
        full_name="Lead Developer",
        organization_id=org.id,
        role="developer",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    return org, user


@pytest.mark.asyncio
async def test_webhook_app_installation_triggers_notification(db_session: AsyncSession, setup_org_and_user):
    org, user = setup_org_and_user
    service = WebhookService(db_session)

    # 1. Created action
    create_payload = {
        "action": "created",
        "installation": {
            "id": 1234567,
            "account": {"login": "acme", "type": "Organization"},
            "repository_selection": "all",
        },
        "repositories": [{"id": 8801, "name": "backend-core", "full_name": "acme/backend-core", "private": True}],
    }
    await service._handle_installation_event("created", create_payload)

    # Verify repo.app_installed notification in DB
    stmt = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "repo.app_installed",
    )
    notif = (await db_session.execute(stmt)).scalars().first()
    assert notif is not None
    assert notif.category == "repository"
    assert notif.severity == "info"
    assert "GitHub App Installed" in notif.title
    assert "acme" in notif.message

    # 2. Deleted action
    delete_payload = {
        "action": "deleted",
        "installation": {"id": 1234567},
    }
    await service._handle_installation_event("deleted", delete_payload)

    stmt_del = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "repo.app_uninstalled",
    )
    notif_del = (await db_session.execute(stmt_del)).scalars().first()
    assert notif_del is not None
    assert notif_del.category == "repository"
    assert notif_del.severity == "warning"
    assert "GitHub App Uninstalled" in notif_del.title


@pytest.mark.asyncio
async def test_webhook_pr_events_trigger_notifications(db_session: AsyncSession, setup_org_and_user):
    org, user = setup_org_and_user
    service = WebhookService(db_session)

    # PR opened
    pr_payload = {
        "action": "opened",
        "repository": {
            "id": 8802,
            "name": "payments-api",
            "full_name": "acme/payments-api",
            "owner": {"login": "acme"},
            "private": True,
            "default_branch": "main",
        },
        "pull_request": {
            "id": 554433,
            "number": 42,
            "title": "Add Stripe Webhook Handler",
            "head": {"sha": "sha_pr_opened_abc", "ref": "feat/stripe"},
            "base": {"sha": "sha_base_001", "ref": "main"},
            "user": {"login": "octocat"},
            "diff_url": "https://github.com/acme/payments-api/pull/42.diff",
        },
    }

    with patch.object(GitHubReviewPublisher, "execute_review_job", new_callable=AsyncMock):
        await service._handle_pull_request_event("opened", pr_payload)

    stmt = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "pr.opened",
    )
    notif = (await db_session.execute(stmt)).scalars().first()
    assert notif is not None
    assert notif.category == "pull_request"
    assert "Pull Request #42" in notif.title
    assert "Stripe Webhook Handler" in notif.message

    # PR synchronize
    pr_payload["action"] = "synchronize"
    pr_payload["pull_request"]["head"]["sha"] = "sha_pr_sync_def"
    with patch.object(GitHubReviewPublisher, "execute_review_job", new_callable=AsyncMock):
        await service._handle_pull_request_event("synchronize", pr_payload)

    stmt_sync = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "pr.synchronized",
    )
    notif_sync = (await db_session.execute(stmt_sync)).scalars().first()
    assert notif_sync is not None
    assert notif_sync.category == "pull_request"
    assert "Pull Request #42 Updated with New Commits" in notif_sync.title


@pytest.mark.asyncio
async def test_webhook_delivery_failure_triggers_notification(db_session: AsyncSession, setup_org_and_user):
    org, user = setup_org_and_user
    service = WebhookService(db_session)

    # Intentionally malformed payload to trigger failure
    bad_payload = {
        "repository": {"owner": {"login": "acme"}},
        "pull_request": "not-a-dict",  # will fail validation
    }
    payload_bytes = json.dumps(bad_payload).encode("utf-8")

    with patch("app.integrations.github.github_service.verify_webhook_signature", return_value=True):
        with pytest.raises(Exception):
            await service.process_webhook(
                event_type="pull_request",
                payload_bytes=payload_bytes,
                signature_header="sha256=mocked",
                delivery_id="deliv-fail-9988",
            )

    stmt = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "webhook.delivery_failed",
    )
    notif = (await db_session.execute(stmt)).scalars().first()
    assert notif is not None
    assert notif.category == "webhook"
    assert notif.severity == "high"
    assert "Webhook Processing Failed" in notif.title


@pytest.mark.asyncio
async def test_review_pipeline_lifecycle_and_finding_notifications(db_session: AsyncSession, setup_org_and_user):
    org, user = setup_org_and_user

    install = GitHubInstallation(
        id="inst-rev-1",
        installation_id=98765,
        organization_id=org.id,
        account_login="acme",
        account_type="Organization",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    # Setup Repo, PR, Review, and ReviewJob
    repo = Repository(
        id="repo-rev-1",
        organization_id=org.id,
        installation_id=install.id,
        name="crypto-service",
        full_name="acme/crypto-service",
        owner_login="acme",
        default_branch="main",
        github_repo_id=778899,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        id="pr-rev-1",
        repository_id=repo.id,
        pr_number=101,
        title="feat: add crypto vault",
        author_login="crypto_dev",
        source_branch="feat/vault",
        target_branch="main",
        head_sha="sha_vault_111",
        base_sha="sha_vault_000",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        id="review-rev-1",
        pull_request_id=pr.id,
        repository_id=repo.id,
        commit_sha=pr.head_sha,
        status="pending",
    )
    db_session.add(review)
    await db_session.flush()

    job = ReviewJob(
        id="job-rev-1",
        repository_id=repo.id,
        pull_request_id=pr.id,
        review_id=review.id,
        status="queued",
    )
    db_session.add(job)
    await db_session.commit()

    # Mock ReviewPipeline findings
    findings = [
        EngineFinding(
            category=ReviewCategory.SECURITY,
            severity=Severity.CRITICAL,
            security_category=SecurityCategory.SENSITIVE_DATA,
            file_path="src/config.py",
            line_start=15,
            line_end=15,
            title="Exposed Secret Key",
            description="Hardcoded secret key found in source code",
            technical_evidence="EXAMPLE_KEY = 'redacted'",
            potential_impact="Cloud infrastructure compromise",
            suggested_remediation="Store secrets in AWS Secrets Manager",
        ),
        EngineFinding(
            category=ReviewCategory.SECURITY,
            severity=Severity.HIGH,
            security_category=SecurityCategory.INJECTION,
            file_path="src/queries.py",
            line_start=45,
            line_end=45,
            title="SQL Injection Vulnerability",
            description="Raw string formatting in SQL query",
            technical_evidence="cursor.execute(f'SELECT * FROM users WHERE id = {user_id}')",
            potential_impact="Database exfiltration",
            suggested_remediation="Use parameterized queries",
        ),
    ]

    mock_summary = ReviewSummary(
        total_findings=2,
        critical_count=1,
        high_count=1,
        conclusion="changes_requested",
        summary_markdown="Security review flagged 2 high/critical issues.",
    )

    mock_engine_result = ReviewEngineResult(
        commit_sha=pr.head_sha,
        findings=findings,
        summary=mock_summary,
    )

    publisher = GitHubReviewPublisher(db_session)

    with (
        patch.object(publisher.pipeline, "run", new_callable=AsyncMock, return_value=mock_engine_result),
        patch(
            "app.integrations.github.github_service.get_pull_request_diff",
            new_callable=AsyncMock,
            return_value="diff --git a/src/config.py b/src/config.py\n+MOCK_TOKEN_VAL=123",
        ),
        patch(
            "app.integrations.github.github_service.create_pull_request_review",
            new_callable=AsyncMock,
            return_value={"id": 4242},
        ),
    ):
        result = await publisher.execute_review_job(job.id)
        assert result["status"] == "completed"

    # 1. Verify pr.review_started notification
    stmt_start = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "pr.review_started",
    )
    notif_start = (await db_session.execute(stmt_start)).scalars().first()
    assert notif_start is not None
    assert "PR #101" in notif_start.title

    # 2. Verify security.gate_blocked notification (because Critical/High findings exist)
    stmt_gate = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "security.gate_blocked",
    )
    notif_gate = (await db_session.execute(stmt_gate)).scalars().first()
    assert notif_gate is not None
    assert notif_gate.severity == "critical"
    assert "Security Gate Blocked" in notif_gate.title

    # 3. Verify security.secret_exposed notification
    stmt_secret = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "security.secret_exposed",
    )
    notif_secret = (await db_session.execute(stmt_secret)).scalars().first()
    assert notif_secret is not None
    assert notif_secret.severity == "critical"
    assert "Secret Exposed" in notif_secret.title
    assert "src/config.py" in notif_secret.message

    # 4. Verify security.high_finding notification
    stmt_high = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "security.high_finding",
    )
    notif_high = (await db_session.execute(stmt_high)).scalars().first()
    assert notif_high is not None
    assert notif_high.severity == "high"
    assert "High Security Finding" in notif_high.title


@pytest.mark.asyncio
async def test_review_pipeline_failure_triggers_notification(db_session: AsyncSession, setup_org_and_user):
    org, user = setup_org_and_user

    install = GitHubInstallation(
        id="inst-fail-1",
        installation_id=98766,
        organization_id=org.id,
        account_login="acme",
        account_type="Organization",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    repo = Repository(
        id="repo-fail-1",
        organization_id=org.id,
        installation_id=install.id,
        name="failing-repo",
        full_name="acme/failing-repo",
        owner_login="acme",
        default_branch="main",
        github_repo_id=990011,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        id="pr-fail-1",
        repository_id=repo.id,
        pr_number=505,
        title="failing pr",
        author_login="dev",
        source_branch="bug",
        target_branch="main",
        head_sha="sha_fail_1",
        base_sha="sha_fail_0",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        id="review-fail-1",
        pull_request_id=pr.id,
        repository_id=repo.id,
        commit_sha=pr.head_sha,
        status="pending",
    )
    db_session.add(review)
    await db_session.flush()

    job = ReviewJob(
        id="job-fail-1",
        repository_id=repo.id,
        pull_request_id=pr.id,
        review_id=review.id,
        status="queued",
        max_attempts=1,  # first failure is terminal, so the failure notification is emitted
    )
    db_session.add(job)
    await db_session.commit()

    publisher = GitHubReviewPublisher(db_session)

    # Simulate unexpected review engine pipeline crash
    with patch.object(publisher.pipeline, "run", side_effect=RuntimeError("AI Engine model connection timed out")):
        with patch(
            "app.integrations.github.github_service.get_pull_request_diff",
            new_callable=AsyncMock,
            return_value="some diff",
        ):
            with pytest.raises(RuntimeError):
                await publisher.execute_review_job(job.id)

    stmt = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "pr.review_failed",
    )
    notif = (await db_session.execute(stmt)).scalars().first()
    assert notif is not None
    assert notif.category == "pull_request"
    assert notif.severity == "high"
    assert "Review Failed: PR #505" in notif.title
    # Raw exception text must never leak into notifications (Issue #113).
    assert "AI Engine model connection timed out" not in notif.message
    assert "internal error" in notif.message.lower()


@pytest.mark.asyncio
async def test_ai_provider_test_failure_triggers_notification(db_session: AsyncSession, setup_org_and_user):
    org, user = setup_org_and_user

    provider = AIProvider(
        id="ai-prov-test-1",
        organization_id=org.id,
        provider_name="openai",
        model_name="gpt-4o",
        encrypted_api_key="enc_key_123",
        is_active=True,
    )
    db_session.add(provider)
    await db_session.commit()

    service = SettingsService(db_session)

    # 1. Health check returns False
    with patch("app.review_engine.providers.factory.get_ai_provider") as mock_factory:
        mock_p = AsyncMock()
        mock_p.check_health.return_value = False
        mock_factory.return_value = mock_p

        res = await service.test_ai_provider(provider.id, org_id=org.id)
        assert res["healthy"] is False

    stmt = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "ai.provider_failed",
    )
    notif = (await db_session.execute(stmt)).scalars().first()
    assert notif is not None
    assert notif.category == "ai"
    assert notif.severity == "high"
    assert "AI Provider Issue: openai" in notif.title

    # 2. Provider exception with quota exceeded
    with patch("app.review_engine.providers.factory.get_ai_provider") as mock_factory:
        mock_p = AsyncMock()
        mock_p.check_health.side_effect = Exception("429 Insufficient Quota: model quota depleted")
        mock_factory.return_value = mock_p

        res2 = await service.test_ai_provider(provider.id, org_id=org.id)
        assert res2["healthy"] is False

    stmt_quota = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "ai.quota_exceeded",
    )
    notif_quota = (await db_session.execute(stmt_quota)).scalars().first()
    assert notif_quota is not None
    assert notif_quota.category == "ai"
    assert "Quota" in notif_quota.message or "quota" in notif_quota.message.lower()


@pytest.mark.asyncio
async def test_clean_review_and_resolved_findings_notifications(db_session: AsyncSession, setup_org_and_user):
    org, user = setup_org_and_user

    install = GitHubInstallation(
        id="inst-clean-1",
        installation_id=98767,
        organization_id=org.id,
        account_login="acme",
        account_type="Organization",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    repo = Repository(
        id="repo-clean-1",
        organization_id=org.id,
        installation_id=install.id,
        name="clean-repo",
        full_name="acme/clean-repo",
        owner_login="acme",
        default_branch="main",
        github_repo_id=778811,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        id="pr-clean-1",
        repository_id=repo.id,
        pr_number=202,
        title="refactor: clean up logging",
        author_login="clean_coder",
        source_branch="refactor/clean",
        target_branch="main",
        head_sha="sha_clean_1",
        base_sha="sha_clean_0",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        id="review-clean-1",
        pull_request_id=pr.id,
        repository_id=repo.id,
        commit_sha=pr.head_sha,
        status="pending",
    )
    db_session.add(review)
    await db_session.flush()

    job = ReviewJob(
        id="job-clean-1",
        repository_id=repo.id,
        pull_request_id=pr.id,
        review_id=review.id,
        status="queued",
    )
    db_session.add(job)
    await db_session.commit()

    # Clean engine findings (zero critical/high)
    mock_summary = ReviewSummary(
        total_findings=0,
        conclusion="approved",
        summary_markdown="All automated checks passed with flying colors.",
    )

    mock_engine_result = ReviewEngineResult(
        commit_sha=pr.head_sha,
        findings=[],
        summary=mock_summary,
    )

    publisher = GitHubReviewPublisher(db_session)

    # An open finding from an earlier push that the clean review no longer detects (Issue #115).
    from app.models.finding_identity import FindingIdentity

    db_session.add(
        FindingIdentity(
            pull_request_id=pr.id,
            repository_id=pr.repository_id,
            fingerprint="f" * 64,
            status="open",
            file_path="src/old_bug.py",
            line_start=10,
            line_end=10,
            category="security",
            severity="medium",
            title="Old bug",
        )
    )
    await db_session.commit()

    with (
        patch.object(publisher.pipeline, "run", new_callable=AsyncMock, return_value=mock_engine_result),
        patch(
            "app.integrations.github.github_service.get_pull_request_diff",
            new_callable=AsyncMock,
            return_value="diff --git a/src/clean.py b/src/clean.py\n+log('ok')",
        ),
        patch(
            "app.integrations.github.github_service.create_pull_request_review",
            new_callable=AsyncMock,
            return_value={"id": 4242},
        ),
    ):
        result = await publisher.execute_review_job(job.id)
        assert result["status"] == "completed"

    # Verify pr.review_completed was emitted
    stmt_comp = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "pr.review_completed",
    )
    notif_comp = (await db_session.execute(stmt_comp)).scalars().first()
    assert notif_comp is not None
    assert "Review Completed: PR #202" in notif_comp.title

    # Verify security.finding_resolved was emitted
    stmt_res = select(Notification).where(
        Notification.recipient_user_id == user.id,
        Notification.event_type == "security.finding_resolved",
    )
    notif_res = (await db_session.execute(stmt_res)).scalars().first()
    assert notif_res is not None
    assert "src/old_bug.py:10" in notif_res.title


@pytest.mark.asyncio
async def test_notifications_non_blocking_on_error(db_session: AsyncSession, setup_org_and_user):
    """Verify that notification dispatch errors never crash or block review publisher."""
    org, user = setup_org_and_user

    install = GitHubInstallation(
        id="inst-nb-1",
        installation_id=98768,
        organization_id=org.id,
        account_login="acme",
        account_type="Organization",
        is_active=True,
    )
    db_session.add(install)
    await db_session.flush()

    repo = Repository(
        id="repo-nb-1",
        organization_id=org.id,
        installation_id=install.id,
        name="nb-repo",
        full_name="acme/nb-repo",
        owner_login="acme",
        default_branch="main",
        github_repo_id=778822,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        id="pr-nb-1",
        repository_id=repo.id,
        pr_number=303,
        title="feat: test non blocking notifications",
        author_login="dev",
        source_branch="feat/nb",
        target_branch="main",
        head_sha="sha_nb_1",
        base_sha="sha_nb_0",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        id="review-nb-1",
        pull_request_id=pr.id,
        repository_id=repo.id,
        commit_sha=pr.head_sha,
        status="pending",
    )
    db_session.add(review)
    await db_session.flush()

    job = ReviewJob(
        id="job-nb-1",
        repository_id=repo.id,
        pull_request_id=pr.id,
        review_id=review.id,
        status="queued",
    )
    db_session.add(job)
    await db_session.commit()

    mock_summary = ReviewSummary(
        total_findings=0,
        conclusion="approved",
        summary_markdown="All checks passed.",
    )

    mock_engine_result = ReviewEngineResult(
        commit_sha=pr.head_sha,
        findings=[],
        summary=mock_summary,
    )

    publisher = GitHubReviewPublisher(db_session)

    # Simulate NotificationService throwing an unexpected database or network exception
    with (
        patch(
        "app.services.notification_service.NotificationService.notify_organization_members",
        side_effect=RuntimeError("Redis connection failure"),
    ), patch.object(publisher.pipeline, "run", new_callable=AsyncMock, return_value=mock_engine_result),
        patch(
            "app.integrations.github.github_service.get_pull_request_diff",
            new_callable=AsyncMock,
            return_value="diff --git a/a.py b/a.py\n+x=1",
        ),
        patch(
            "app.integrations.github.github_service.create_pull_request_review",
            new_callable=AsyncMock,
            return_value={"id": 4242},
        ),
    ):
        # execute_review_job must still succeed!
        result = await publisher.execute_review_job(job.id)
        assert result["status"] == "completed"

    await db_session.refresh(job)
    assert job.status == "completed"
