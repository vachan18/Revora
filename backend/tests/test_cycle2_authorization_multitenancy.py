"""Cycle 2: Authorization & Multi-Tenancy Boundary Enforcement Tests (OWASP BOLA Defense)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding


@pytest.fixture
def org_b_auth_headers() -> dict:
    """Authentication header for a user belonging to Org B."""
    token = create_access_token(
        subject="org-b-user-id",
        role="member",
        organization_id="org-b-id",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_cross_organization_repository_access_blocked(
    client: AsyncClient, db_session: AsyncSession, org_b_auth_headers: dict
):
    """User in Org B cannot read repository belonging to Org A (403 Forbidden)."""
    org_a = Organization(id="org-a-id", name="Org A", slug="org-a")
    repo_a = Repository(
        id="repo-a-id",
        organization_id=org_a.id,
        github_repo_id=1001,
        name="repo-a",
        full_name="org-a/repo-a",
        owner_login="org-a",
    )
    db_session.add_all([org_a, repo_a])
    await db_session.commit()

    # User in Org B requests Repo A
    resp = await client.get("/api/v1/repositories/repo-a-id", headers=org_b_auth_headers)
    assert resp.status_code == 403
    assert "another organization is denied" in resp.json()["error"]["message"]


@pytest.mark.asyncio
async def test_cross_organization_review_access_blocked(
    client: AsyncClient, db_session: AsyncSession, org_b_auth_headers: dict
):
    """User in Org B cannot read reviews belonging to Org A (403 Forbidden)."""
    org_a = Organization(id="org-a-id-rev", name="Org A", slug="org-a-rev")
    repo_a = Repository(
        id="repo-a-rev-id",
        organization_id=org_a.id,
        github_repo_id=1002,
        name="repo-a-rev",
        full_name="org-a/repo-a-rev",
        owner_login="org-a",
    )
    pr_a = PullRequest(
        id="pr-a-id",
        repository_id=repo_a.id,
        pr_number=1,
        title="PR in Org A",
        author_login="user-a",
        source_branch="feature",
        target_branch="main",
        head_sha="sha_a",
        base_sha="base_a",
    )
    rev_a = Review(
        id="rev-a-id",
        repository_id=repo_a.id,
        pull_request_id=pr_a.id,
        commit_sha="sha_a",
        status="completed",
    )
    db_session.add_all([org_a, repo_a, pr_a, rev_a])
    await db_session.commit()

    # User in Org B requests Review A
    resp = await client.get("/api/v1/reviews/rev-a-id", headers=org_b_auth_headers)
    assert resp.status_code == 403
    assert "another organization is denied" in resp.json()["error"]["message"]


@pytest.mark.asyncio
async def test_cross_organization_finding_access_blocked(
    client: AsyncClient, db_session: AsyncSession, org_b_auth_headers: dict
):
    """User in Org B cannot read finding belonging to Org A (403 Forbidden)."""
    org_a = Organization(id="org-a-find-id", name="Org A", slug="org-a-find")
    repo_a = Repository(
        id="repo-a-find-id",
        organization_id=org_a.id,
        github_repo_id=1003,
        name="repo-a-find",
        full_name="org-a/repo-a-find",
        owner_login="org-a",
    )
    pr_a = PullRequest(
        id="pr-a-find-id",
        repository_id=repo_a.id,
        pr_number=1,
        title="PR in Org A",
        author_login="user-a",
        source_branch="feature",
        target_branch="main",
        head_sha="sha_a",
        base_sha="base_a",
    )
    rev_a = Review(
        id="rev-a-find-id",
        repository_id=repo_a.id,
        pull_request_id=pr_a.id,
        commit_sha="sha_a",
        status="completed",
    )
    finding_a = ReviewFinding(
        id="finding-a-id",
        review_id=rev_a.id,
        repository_id=repo_a.id,
        title="SQL Injection Vulnerability",
        severity="critical",
        file_path="src/db.py",
        line_start=10,
        line_end=15,
        message="Unsanitized query parameter",
    )
    db_session.add_all([org_a, repo_a, pr_a, rev_a, finding_a])
    await db_session.commit()

    resp = await client.get("/api/v1/findings/finding-a-id", headers=org_b_auth_headers)
    assert resp.status_code == 403
    assert "another organization is denied" in resp.json()["error"]["message"]


@pytest.mark.asyncio
async def test_dashboard_analytics_isolated_by_organization(
    client: AsyncClient, db_session: AsyncSession, org_b_auth_headers: dict, auth_headers: dict
):
    """Dashboard analytics only aggregate metrics within the requesting user's organization."""
    # Org A data
    org_a = Organization(id="test-org-id", name="Org A", slug="org-a-dash")
    repo_a = Repository(
        id="repo-a-dash",
        organization_id="test-org-id",
        github_repo_id=1004,
        name="repo-a-dash",
        full_name="org-a/repo-dash",
        owner_login="org-a",
        is_active=True,
    )
    pr_a = PullRequest(
        id="pr-a-dash",
        repository_id=repo_a.id,
        pr_number=1,
        title="PR A",
        author_login="user-a",
        source_branch="feature",
        target_branch="main",
        head_sha="sha_1",
        base_sha="base_1",
    )
    rev_a = Review(
        id="rev-a-dash",
        repository_id="repo-a-dash",
        pull_request_id=pr_a.id,
        commit_sha="sha_1",
        status="completed",
        duration_ms=1000,
    )
    finding_a = ReviewFinding(
        id="finding-a-dash",
        review_id=rev_a.id,
        repository_id="repo-a-dash",
        title="Defect A",
        severity="high",
        category="security",
        file_path="a.py",
        line_start=1,
        line_end=5,
        message="A",
    )

    # Org B data
    org_b = Organization(id="org-b-id", name="Org B", slug="org-b-dash")
    repo_b = Repository(
        id="repo-b-dash",
        organization_id="org-b-id",
        github_repo_id=1005,
        name="repo-b-dash",
        full_name="org-b/repo-dash",
        owner_login="org-b",
        is_active=True,
    )

    db_session.add_all([org_a, repo_a, pr_a, rev_a, finding_a, org_b, repo_b])
    await db_session.commit()

    # Query dashboard as Org A user (from auth_headers with test-org-id)
    resp_a = await client.get("/api/v1/analytics/dashboard", headers=auth_headers)
    assert resp_a.status_code == 200
    data_a = resp_a.json()
    assert data_a["total_reviews"] == 1
    assert data_a["total_findings"] == 1
    assert data_a["active_repositories"] == 1

    # Query dashboard as Org B user (org-b-id)
    resp_b = await client.get("/api/v1/analytics/dashboard", headers=org_b_auth_headers)
    assert resp_b.status_code == 200
    data_b = resp_b.json()
    assert data_b["total_reviews"] == 0
    assert data_b["total_findings"] == 0
    assert data_b["active_repositories"] == 1
