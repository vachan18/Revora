"""Unit tests for ReReviewTracker."""

import pytest
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.repository import Repository
from app.models.pull_request import PullRequest
from app.review_engine.github_formatter import GitHubReviewFormatter
from app.review_engine.re_review_tracker import ReReviewTracker
from app.review_engine.schemas import EngineFinding, ReviewCategory, Severity, ValidationStatus


def test_extract_existing_fingerprints():
    existing_comments = [
        {
            "id": 1001,
            "body": "### SQL Injection\n<!-- revora-fingerprint: src/api/auth.py:45:bandit:B608 -->\nFix this please.",
        },
        {
            "id": 1002,
            "body": "Regular user comment without fingerprint",
        },
        {
            "id": 1003,
            "body": "### React XSS\n<!--   revora-fingerprint: src/components/Item.tsx:28:react/no-danger   -->",
        },
    ]

    fingerprints = ReReviewTracker.extract_existing_fingerprints(existing_comments)

    assert len(fingerprints) == 2
    assert "src/api/auth.py:45:bandit:B608" in fingerprints
    assert "src/components/Item.tsx:28:react/no-danger" in fingerprints


def test_filter_duplicate_inline_comments():
    existing_fps = {"src/api/auth.py:45:bandit:B608"}

    f1_dup = EngineFinding(
        category=ReviewCategory.SECURITY,
        severity=Severity.CRITICAL,
        file_path="src/api/auth.py",
        line_start=45,
        line_end=45,
        title="SQL Injection",
        description="SQL injection in auth",
        technical_evidence="query = f'SELECT...'",
        potential_impact="Data breach",
        suggested_remediation="Use parameterized queries",
        confidence_score=0.95,
        validation_status=ValidationStatus.VALIDATED,
        rule_id="bandit:B608",
    )

    f2_new = EngineFinding(
        category=ReviewCategory.SECURITY,
        severity=Severity.HIGH,
        file_path="src/api/payment.py",
        line_start=80,
        line_end=80,
        title="Hardcoded Stripe Key",
        description="Stripe secret key in source",
        technical_evidence="sk_live_12345",
        potential_impact="Account compromise",
        suggested_remediation="Store key in environment",
        confidence_score=0.99,
        validation_status=ValidationStatus.VALIDATED,
        rule_id="stripe-secret",
    )

    candidates = [(f1_dup, 45), (f2_new, 80)]
    new_candidates, suppressed = ReReviewTracker.filter_duplicate_inline_comments(candidates, existing_fps)

    assert suppressed == 1
    assert len(new_candidates) == 1
    assert new_candidates[0][0] == f2_new


@pytest.mark.asyncio
async def test_track_resolved_findings(db_session):
    from app.models.organization import Organization
    org = Organization(name="Test Org", slug="test-org")
    db_session.add(org)
    await db_session.flush()

    # Setup test repo, PR, review, and previous finding
    repo = Repository(
        organization_id=org.id,
        name="test-repo",
        full_name="org/test-repo",
        owner_login="org",
        default_branch="main",
        github_repo_id=778899,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        repository_id=repo.id,
        pr_number=10,
        title="Fix security bugs",
        author_login="developer",
        source_branch="fix/bugs",
        target_branch="main",
        head_sha="commit_1",
        base_sha="base_0",
    )
    db_session.add(pr)
    await db_session.flush()

    review_1 = Review(
        pull_request_id=pr.id,
        repository_id=repo.id,
        commit_sha="commit_1",
        status="completed",
    )
    db_session.add(review_1)
    await db_session.flush()

    prev_finding = ReviewFinding(
        review_id=review_1.id,
        repository_id=repo.id,
        file_path="src/auth.py",
        line_start=15,
        line_end=15,
        severity="critical",
        category="security",
        title="SQL Injection",
        message="SQL injection in login query",
        rule_id="B608",
        finding_status="open",
        is_resolved=False,
    )
    db_session.add(prev_finding)
    await db_session.commit()

    # Now in commit 2, the developer fixed SQL injection (current findings has 0 findings for auth.py)
    current_findings = [
        EngineFinding(
            category=ReviewCategory.CODE_QUALITY,
            severity=Severity.LOW,
            file_path="src/utils.py",
            line_start=5,
            line_end=5,
            title="Unused import",
            description="Unused os import",
            technical_evidence="import os",
            potential_impact="Dead code",
            suggested_remediation="Remove unused import",
            confidence_score=0.9,
            validation_status=ValidationStatus.VALIDATED,
            rule_id="F401",
        )
    ]

    resolved = await ReReviewTracker.track_resolved_findings(
        session=db_session,
        pull_request_id=pr.id,
        current_findings=current_findings,
    )

    assert len(resolved) == 1
    assert resolved[0]["title"] == "SQL Injection"
    assert resolved[0]["file_path"] == "src/auth.py"

    # Verify updated in database
    await db_session.refresh(prev_finding)
    assert prev_finding.is_resolved is True
    assert prev_finding.finding_status == "resolved"
    assert prev_finding.resolved_at is not None
