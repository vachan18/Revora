"""Tests for Email Provider Abstraction, Digest Engine, and Retention Policies (Issue #96)."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.audit_log import AuditLog
from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.user import User
from app.services.digest_service import DigestService
from app.services.email.factory import get_default_mock_provider, get_email_provider
from app.services.email.interface import EmailMessage
from app.services.email.mock_provider import ConsoleEmailProvider, MockEmailProvider
from app.services.email.smtp_provider import SmtpEmailProvider
from app.services.email.templates import render_critical_security_alert, render_review_digest
from app.workers.notification_cleanup import NotificationRetentionManager


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@pytest.fixture
def mock_provider():
    provider = get_default_mock_provider()
    provider.clear()
    provider.simulate_failure = False
    return provider


@pytest.fixture
async def sample_organization(db_session: AsyncSession) -> Organization:
    org = Organization(
        id=str(uuid.uuid4()),
        name="revora-enterprise",
        slug=f"org-{uuid.uuid4().hex[:8]}",
        billing_plan="enterprise",
    )
    db_session.add(org)
    await db_session.commit()
    await db_session.refresh(org)
    return org


@pytest.fixture
async def sample_user(db_session: AsyncSession, sample_organization: Organization) -> User:
    user = User(
        id=str(uuid.uuid4()),
        email=f"dev-{uuid.uuid4().hex[:6]}@example.com",
        hashed_password="fakehashedpassword123",
        full_name="Alex Developer",
        organization_id=sample_organization.id,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# ── 1. Email Provider Abstraction Tests ──

def test_mock_email_provider_dispatch_and_inspection(mock_provider):
    """Verify MockEmailProvider records outgoing emails in-memory with correct metadata."""
    msg = EmailMessage(
        to="dev@example.com",
        subject="Test Review Notification",
        html_content="<p>Review passed</p>",
        text_content="Review passed",
        category="security_alert",
        severity="critical",
    )

    import asyncio
    result = asyncio.run(mock_provider.send_email(msg))

    assert result.success is True
    assert result.provider == "mock"
    assert result.message_id.startswith("mock-")
    assert result.recipient_count == 1
    assert len(mock_provider.sent_emails) == 1

    last = mock_provider.get_last_email()
    assert last is not None
    assert last.subject == "Test Review Notification"
    assert "dev@example.com" in last.recipients

    found = mock_provider.find_emails_by_recipient("dev@example.com")
    assert len(found) == 1

    mock_provider.clear()
    assert len(mock_provider.sent_emails) == 0


def test_console_email_provider_subclass(capsys):
    """Verify ConsoleEmailProvider logs cleanly without crashing."""
    console = ConsoleEmailProvider()
    msg = EmailMessage(
        to=["ops@example.com"],
        subject="Console Alert",
        html_content="<p>Alert Body</p>",
        text_content="Alert Body",
    )
    import asyncio
    result = asyncio.run(console.send_email(msg))
    assert result.success is True
    captured = capsys.readouterr()
    assert "DEV CONSOLE EMAIL" in captured.out
    assert "ops@example.com" in captured.out


def test_unconfigured_smtp_gracefully_falls_back_to_mock(monkeypatch):
    """Verify factory returns MockEmailProvider when SMTP is unconfigured rather than raising exceptions."""
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", None)

    provider = get_email_provider()
    assert isinstance(provider, MockEmailProvider)
    assert provider.provider_name == "mock"


def test_smtp_provider_unconfigured_returns_safe_failure():
    """Verify SmtpEmailProvider without host returns structured failure without crashing."""
    smtp = SmtpEmailProvider(host=None)
    assert smtp.is_configured() is False

    msg = EmailMessage(to="user@example.com", subject="Test", html_content="<p>Test</p>")
    import asyncio
    result = asyncio.run(smtp.send_email(msg))
    assert result.success is False
    assert "SMTP provider is not configured" in result.error_message


# ── 2. Enterprise Template Rendering Tests ──

def test_critical_security_alert_template_rendering():
    """Verify critical security alert renders rich HTML and text fallback with technical proof."""
    findings = [
        {
            "title": "SQL Injection in User Accessor",
            "file_path": "backend/app/db.py",
            "line_start": 42,
            "technical_evidence": "query = f'SELECT * FROM users WHERE id = {user_id}'",
            "suggested_remediation": "Use parameterized queries or ORM filter.",
            "severity": "critical",
        }
    ]

    html_body, text_body = render_critical_security_alert(
        repository_name="revora/core",
        pull_request_title="Add user query endpoint",
        pull_request_number=101,
        findings=findings,
        action_url="https://revora.dev/pull-requests/101",
    )

    # HTML checks
    assert "CRITICAL SECURITY ALERT" in html_body
    assert "revora/core" in html_body
    assert "#101" in html_body
    assert "SQL Injection in User Accessor" in html_body
    assert "backend/app/db.py:42" in html_body
    assert "Remediation:" in html_body
    assert "https://revora.dev/pull-requests/101" in html_body

    # Text checks
    assert "REVORA CRITICAL SECURITY ALERT" in text_body
    assert "backend/app/db.py:42" in text_body
    assert "Remediation: Use parameterized queries or ORM filter." in text_body


def test_review_digest_template_rendering():
    """Verify review summary digest renders key metrics, findings breakdown, and recent activity."""
    highlights = [
        {"repo": "revora/backend", "pr_number": 42, "pr_title": "Fix Auth Bug", "status": "approved"},
        {"repo": "revora/frontend", "pr_number": 15, "pr_title": "Add Nav Bell", "status": "changes_requested"},
    ]
    findings_summary = {"critical": 1, "high": 2, "medium": 3, "low": 4}

    html_body, text_body = render_review_digest(
        user_name="Sarah Connor",
        period_label="Daily Summary",
        total_prs=2,
        passed_prs=1,
        blocked_prs=1,
        findings_summary=findings_summary,
        highlights=highlights,
        action_url="https://revora.dev/dashboard",
    )

    assert "REVORA Review Summary Digest (Daily Summary)" in html_body
    assert "Sarah Connor" in html_body
    assert "PRs Reviewed" in html_body
    assert "Passed Gates" in html_body
    assert "Critical: <strong>1</strong>" in html_body
    assert "revora/backend #42" in html_body

    assert "Total PRs Reviewed: 2" in text_body
    assert "Critical: 1" in text_body


# ── 3. Digest Engine Integration Tests ──

@pytest.mark.asyncio
async def test_digest_service_compilation_and_dispatch(
    db_session: AsyncSession,
    sample_organization: Organization,
    sample_user: User,
    mock_provider,
):
    """Verify DigestService compiles PR reviews and findings, and dispatches email with audit log."""
    # Seed repository and PR
    repo = Repository(
        id=str(uuid.uuid4()),
        organization_id=sample_organization.id,
        github_repo_id=99901,
        name="revora-api",
        full_name=f"{sample_organization.slug}/revora-api",
        owner_login=sample_organization.slug,
        default_branch="main",
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        id=str(uuid.uuid4()),
        repository_id=repo.id,
        pr_number=7,
        title="Upgrade auth subsystem",
        author_login="developer",
        source_branch="feat/auth",
        target_branch="main",
        state="open",
        head_sha="abcdef123456",
        base_sha="123456abcdef",
    )
    db_session.add(pr)
    await db_session.flush()

    # Seed review
    review = Review(
        id=str(uuid.uuid4()),
        pull_request_id=pr.id,
        repository_id=repo.id,
        commit_sha="abcdef123456",
        status="completed",
        conclusion="approved",
        total_findings=1,
        triggered_by_user_id=sample_user.id,
    )
    db_session.add(review)
    await db_session.flush()

    # Seed finding
    finding = ReviewFinding(
        id=str(uuid.uuid4()),
        review_id=review.id,
        repository_id=repo.id,
        category="security",
        severity="high",
        file_path="src/auth.py",
        line_start=15,
        line_end=15,
        title="Insecure Token Validation",
        message="Token expiration not checked.",
        remediation_snippet="token_exp > now",
    )
    db_session.add(finding)
    await db_session.commit()

    service = DigestService(db_session, email_provider=mock_provider)
    result = await service.send_user_digest(sample_user, period_label="Daily Test Digest", days_window=1)

    assert result["status"] == "delivered"
    assert len(mock_provider.sent_emails) == 1
    sent = mock_provider.sent_emails[0]
    assert sample_user.email in sent.recipients
    assert "Daily Test Digest" in sent.subject

    # Verify audit event was logged
    audit_stmt = select(AuditLog).where(
        AuditLog.action == "notification.digest_dispatched",
        AuditLog.user_id == sample_user.id,
    )
    audit = (await db_session.execute(audit_stmt)).scalar_one_or_none()
    assert audit is not None
    assert "revora-api" in audit.details or "total_prs" in audit.details


@pytest.mark.asyncio
async def test_digest_service_respects_user_preferences_disabled(
    db_session: AsyncSession,
    sample_user: User,
    mock_provider,
):
    """Verify digest is skipped when user has disabled email digests."""
    pref = NotificationPreference(
        user_id=sample_user.id,
        email_notifications_enabled=True,
        email_daily_digest=False,  # Disabled
    )
    db_session.add(pref)
    await db_session.commit()

    service = DigestService(db_session, email_provider=mock_provider)
    result = await service.send_user_digest(sample_user)

    assert result["status"] == "skipped"
    assert result["reason"] == "preferences_disabled"
    assert len(mock_provider.sent_emails) == 0


@pytest.mark.asyncio
async def test_digest_service_dead_letter_logging_on_failure(
    db_session: AsyncSession,
    sample_user: User,
):
    """Verify dead-letter audit event is logged when email delivery fails without aborting transaction."""
    failing_provider = MockEmailProvider(simulate_failure=True, failure_error="Network timeout to mail gateway")
    service = DigestService(db_session, email_provider=failing_provider)

    result = await service.send_user_digest(sample_user)
    assert result["status"] == "failed"
    assert "Network timeout" in result["error"]

    # Verify failure audit log exists
    audit_stmt = select(AuditLog).where(
        AuditLog.action == "notification.email_delivery_failed",
        AuditLog.user_id == sample_user.id,
    )
    audit = (await db_session.execute(audit_stmt)).scalar_one_or_none()
    assert audit is not None
    assert "Network timeout" in audit.details


# ── 4. Notification Retention & Archival Policy Tests ──

@pytest.mark.asyncio
async def test_notification_retention_preserves_critical_security_records(
    db_session: AsyncSession,
    sample_organization: Organization,
    sample_user: User,
):
    """Verify soft-archival moves aged non-security rows while critical security findings are strictly preserved."""
    now = utc_now()
    aged_100_days = now - timedelta(days=100)
    aged_200_days = now - timedelta(days=200)

    # 1. Aged Read Informational Notification (>90 days old) -> Should be soft-archived
    n_info_read = Notification(
        id=str(uuid.uuid4()),
        recipient_user_id=sample_user.id,
        organization_id=sample_organization.id,
        event_type="pr.review_completed",
        category="pull_request",
        severity="info",
        title="Review Completed",
        message="All checks passed.",
        is_read=True,
        is_archived=False,
        created_at=aged_100_days,
        updated_at=aged_100_days,
    )

    # 2. Aged Unread Informational Notification (>90 days old) -> Should NOT be archived (remains active for user)
    n_info_unread = Notification(
        id=str(uuid.uuid4()),
        recipient_user_id=sample_user.id,
        organization_id=sample_organization.id,
        event_type="pr.opened",
        category="pull_request",
        severity="low",
        title="New PR Opened",
        message="PR requires review.",
        is_read=False,
        is_archived=False,
        created_at=aged_100_days,
        updated_at=aged_100_days,
    )

    # 3. Critical Security Notification (200 days old, read) -> MUST BE PRESERVED FOR COMPLIANCE!
    n_sec_crit = Notification(
        id=str(uuid.uuid4()),
        recipient_user_id=sample_user.id,
        organization_id=sample_organization.id,
        event_type="security.critical_finding",
        category="security",
        severity="critical",
        title="Remote Code Execution",
        message="Critical RCE defect found.",
        is_read=True,
        is_archived=False,
        created_at=aged_200_days,
        updated_at=aged_200_days,
    )

    # 4. Old Soft-Archived Non-Security Notification (>180 days old) -> Should be hard-pruned
    n_old_archived = Notification(
        id=str(uuid.uuid4()),
        recipient_user_id=sample_user.id,
        organization_id=sample_organization.id,
        event_type="repository.synced",
        category="repository",
        severity="info",
        title="Sync Completed",
        message="Repository tree synced.",
        is_read=True,
        is_archived=True,
        archived_at=aged_200_days,
        created_at=aged_200_days,
        updated_at=aged_200_days,
    )

    db_session.add_all([n_info_read, n_info_unread, n_sec_crit, n_old_archived])
    await db_session.commit()

    manager = NotificationRetentionManager(db_session)
    metrics = await manager.execute_retention_cycle(retention_days=90, prune_days=180)

    assert metrics["soft_archived_count"] >= 1
    assert metrics["hard_pruned_count"] >= 1

    # Verify n_info_read is now archived
    await db_session.refresh(n_info_read)
    assert n_info_read.is_archived is True
    assert n_info_read.archived_at is not None

    # Verify n_info_unread remains unarchived
    await db_session.refresh(n_info_unread)
    assert n_info_unread.is_archived is False

    # Verify critical security notification is NEVER deleted or modified by informational retention!
    await db_session.refresh(n_sec_crit)
    assert n_sec_crit.is_archived is False
    assert n_sec_crit.severity == "critical"

    # Verify n_old_archived was hard-pruned (deleted)
    deleted_check = await db_session.get(Notification, n_old_archived.id)
    assert deleted_check is None

    # Verify retention audit log was written
    audit_stmt = select(AuditLog).where(AuditLog.action == "notification.retention_prune_executed")
    audit = (await db_session.execute(audit_stmt)).scalars().first()
    assert audit is not None
    assert "soft_archived_count" in audit.details


def test_celery_retention_and_digest_worker_tasks(db_session: AsyncSession):
    """Verify Celery task functions execute cleanly against session."""
    from unittest.mock import patch

    from app.workers.tasks import (
        dispatch_daily_review_digests_task,
        prune_expired_notifications_task,
    )

    class MockAsyncSessionContext:
        async def __aenter__(self):
            return db_session

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            pass

    with patch("app.core.database.AsyncSessionLocal", side_effect=lambda: MockAsyncSessionContext()), patch.object(
        settings, "DIGEST_DISPATCH_ENABLED", True
    ):
        retention_res = prune_expired_notifications_task(retention_days=90, prune_days=180)
        assert isinstance(retention_res, dict)
        assert "soft_archived_count" in retention_res

        digest_res = dispatch_daily_review_digests_task()
        assert isinstance(digest_res, dict)
        assert "total_users" in digest_res
