"""Unit & Integration Tests for Developer Intelligence & Labeled Analytics (Phase 7.7)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.services.analytics_service import AnalyticsService


@pytest.mark.asyncio
async def test_developer_intelligence_metrics_calculation(db_session: AsyncSession):
    org = Organization(name="DevIntelOrg", slug="dev-intel-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="intel-repo",
        full_name="DevIntelOrg/intel-repo",
        owner_login="DevIntelOrg",
        default_branch="main",
        github_repo_id=887766,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        repository_id=repo.id,
        pr_number=101,
        title="Test PR",
        author_login="octocat",
        source_branch="feature",
        target_branch="main",
        head_sha="c12345",
        base_sha="b00000",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        repository_id=repo.id,
        pull_request_id=pr.id,
        commit_sha="c12345",
        status="completed",
        duration_ms=4500,  # 4.5 seconds
    )
    db_session.add(review)
    await db_session.flush()

    # Create findings with labeled statuses
    # 2 confirmed, 1 dismissed as false positive, 1 open (unlabeled)
    f1 = ReviewFinding(
        review_id=review.id,
        repository_id=repo.id,
        file_path="app/auth.py",
        line_start=10,
        line_end=10,
        severity="critical",
        category="security",
        title="SQL Injection",
        message="sql injection detected",
        finding_status="confirmed",
        source="bandit",
    )
    f2 = ReviewFinding(
        review_id=review.id,
        repository_id=repo.id,
        file_path="app/auth.py",
        line_start=15,
        line_end=15,
        severity="high",
        category="security",
        title="Weak Crypto Hash",
        message="md5 hash used",
        finding_status="confirmed",
        source="bandit",
    )
    f3 = ReviewFinding(
        review_id=review.id,
        repository_id=repo.id,
        file_path="app/utils.py",
        line_start=30,
        line_end=30,
        severity="low",
        category="code_quality",
        title="Unused Variable",
        message="variable x is unused",
        finding_status="dismissed_false_positive",
        dismissal_reason="Intentional test parameter",
        source="ruff",
    )
    f4 = ReviewFinding(
        review_id=review.id,
        repository_id=repo.id,
        file_path="app/auth.py",
        line_start=40,
        line_end=40,
        severity="medium",
        category="bug",
        title="Potential Null Dereference",
        message="null check missing",
        finding_status="open",  # Unlabeled
        source="gemini",
    )
    db_session.add_all([f1, f2, f3, f4])
    await db_session.commit()

    service = AnalyticsService(db_session)
    report = await service.get_repository_developer_intelligence(repo.id)

    # Assertions
    assert report.repository_id == repo.id
    assert report.total_reviews_analyzed == 1
    assert report.average_review_turnaround_seconds == 4.5
    assert report.security_findings_total == 2

    # Verify Hotspots
    assert len(report.hotspot_files) >= 2
    top_file = report.hotspot_files[0]
    assert top_file.file_path == "app/auth.py"
    assert top_file.findings_count == 3
    assert top_file.critical_count == 1

    # Verify Labeled Ground-Truth Accuracy Calculation
    # 2 confirmed, 1 dismissed => 3 labeled. FPR = 1 / 3 = 0.3333
    assert report.total_labeled_findings == 3
    assert report.overall_false_positive_rate == pytest.approx(0.3333, rel=1e-2)

    # Verify per-model telemetry
    bandit_telemetry = next(m for m in report.model_performance if m.provider_name == "bandit")
    assert bandit_telemetry.confirmed_findings == 2
    assert bandit_telemetry.dismissed_false_positives == 0
    assert bandit_telemetry.false_positive_rate == 0.0
    assert bandit_telemetry.empirical_accuracy == 1.0

    ruff_telemetry = next(m for m in report.model_performance if m.provider_name == "ruff")
    assert ruff_telemetry.confirmed_findings == 0
    assert ruff_telemetry.dismissed_false_positives == 1
    assert ruff_telemetry.false_positive_rate == 1.0
    assert ruff_telemetry.empirical_accuracy == 0.0

    gemini_telemetry = next(m for m in report.model_performance if m.provider_name == "gemini")
    assert gemini_telemetry.labeled_outcomes_count == 0
    assert gemini_telemetry.false_positive_rate is None
    assert gemini_telemetry.empirical_accuracy is None  # Never invented!


@pytest.mark.asyncio
async def test_developer_intelligence_zero_labeled_findings(db_session: AsyncSession):
    org = Organization(name="EmptyOrg", slug="empty-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="empty-repo",
        full_name="EmptyOrg/empty-repo",
        owner_login="EmptyOrg",
        default_branch="main",
        github_repo_id=990011,
    )
    db_session.add(repo)
    await db_session.commit()

    service = AnalyticsService(db_session)
    report = await service.get_repository_developer_intelligence(repo.id)

    assert report.total_reviews_analyzed == 0
    assert report.total_labeled_findings == 0
    assert report.overall_false_positive_rate is None  # Must remain None, not 0.0 or fabricated!
