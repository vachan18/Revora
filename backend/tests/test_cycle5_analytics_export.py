"""Tests for Cycle 5 Analytics Export Engine (Issue #63)."""

import csv
import io

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.services.export_service import ExportService


@pytest.mark.asyncio
async def test_export_findings_csv_and_json(db_session: AsyncSession):
    org = Organization(name="Export Org", slug="export-org")
    db_session.add(org)
    await db_session.commit()
    await db_session.refresh(org)

    repo = Repository(
        github_repo_id=80001,
        owner_login="export-org",
        organization_id=org.id,
        name="backend-service",
        full_name="export-org/backend-service",
        is_active=True,
    )
    db_session.add(repo)
    await db_session.commit()
    await db_session.refresh(repo)

    pr = PullRequest(
        repository_id=repo.id,
        pr_number=42,
        title="Add authentication provider",
        author_login="octocat",
        source_branch="feature/auth",
        target_branch="main",
        head_sha="head12345",
        base_sha="base12345",
    )
    db_session.add(pr)
    await db_session.commit()
    await db_session.refresh(pr)

    review = Review(
        repository_id=repo.id,
        pull_request_id=pr.id,
        commit_sha="head12345",
        status="completed",
        conclusion="changes_requested",
    )
    db_session.add(review)
    await db_session.commit()
    await db_session.refresh(review)

    f1 = ReviewFinding(
        review_id=review.id,
        repository_id=repo.id,
        file_path="src/auth.py",
        line_start=15,
        line_end=15,
        severity="critical",
        category="security",
        title="Hardcoded JWT Secret",
        message="JWT secret key is committed directly in source.",
        remediation_snippet="secret = os.getenv('JWT_SECRET')",
        confidence_score=0.98,
        source="bandit",
        finding_status="open",
        is_resolved=False,
    )
    f2 = ReviewFinding(
        review_id=review.id,
        repository_id=repo.id,
        file_path="src/utils.py",
        line_start=20,
        line_end=25,
        severity="medium",
        category="performance",
        title="N+1 Query in Loop",
        message="Sequential query executed inside iteration loop.",
        remediation_snippet="db.query(Item).filter(Item.id.in_(ids))",
        confidence_score=0.90,
        source="ai",
        finding_status="resolved",
        is_resolved=True,
    )
    db_session.add_all([f1, f2])
    await db_session.commit()

    service = ExportService(db_session)

    # 1. Test CSV Export
    csv_data = await service.export_findings_csv(organization_id=org.id)
    assert csv_data is not None
    reader = list(csv.reader(io.StringIO(csv_data)))
    header = reader[0]
    assert "Repository" in header
    assert "Severity" in header
    assert "Title" in header

    assert len(reader) == 3  # 1 header + 2 findings
    assert "Hardcoded JWT Secret" in csv_data
    assert "N+1 Query in Loop" in csv_data

    # 2. Test JSON Export
    json_data = await service.export_findings_json(organization_id=org.id)
    assert json_data["total_findings"] == 2
    assert json_data["resolved_findings"] == 1
    assert json_data["severity_distribution"]["critical"] == 1
    assert json_data["severity_distribution"]["medium"] == 1

    # 3. Test HTML Printable Audit Report
    html_data = await service.export_audit_report_html(organization_id=org.id)
    assert "<!DOCTYPE html>" in html_data
    assert "Executive Code Security & Quality Audit Report" in html_data
    assert "Hardcoded JWT Secret" in html_data
    assert "N+1 Query in Loop" in html_data
