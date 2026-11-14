"""Tests for AI Fix Suggestions and Human Approval Workflow (Phase 7.3)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import RevoraException
from app.models.organization import Organization
from app.models.repository import Repository
from app.models.pull_request import PullRequest
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.fix_proposal import FixProposal
from app.review_engine.fix_suggestions.fix_generator import FixProposalGenerator
from app.review_engine.providers.mock_provider import MockAIProvider
from app.services.fix_proposal_service import FixProposalService


@pytest.mark.asyncio
async def test_fix_proposal_lifecycle_and_approval_gate(db_session: AsyncSession):
    # Setup test entities
    org = Organization(name="FixOrg", slug="fix-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="fix-repo",
        full_name="FixOrg/fix-repo",
        owner_login="FixOrg",
        default_branch="main",
        github_repo_id=778899,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        repository_id=repo.id,
        github_pr_id=1122,
        pr_number=5,
        title="test: pr for fixes",
        author_login="author",
        source_branch="feat/fixes",
        target_branch="main",
        head_sha="sha_fix_1",
        base_sha="sha_base_0",
    )
    db_session.add(pr)
    await db_session.flush()

    review = Review(
        repository_id=repo.id,
        pull_request_id=pr.id,
        commit_sha=pr.head_sha,
        status="completed",
    )
    db_session.add(review)
    await db_session.flush()

    finding = ReviewFinding(
        review_id=review.id,
        repository_id=repo.id,
        file_path="app/auth.py",
        line_start=20,
        line_end=20,
        severity="critical",
        category="security",
        title="SQL Injection Vulnerability",
        message="cursor.execute('SELECT * FROM users WHERE id = ' + user_id)",
        remediation_snippet="cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))",
    )
    db_session.add(finding)
    await db_session.commit()

    # Generator with Mock AI Provider
    mock_provider = MockAIProvider(
        canned_response='{"proposed_snippet": "cursor.execute(\\"SELECT * FROM users WHERE id = %s\\", (user_id,))", "explanation": "Parameterized query prevents SQLi", "potential_side_effects": "None"}'
    )
    generator = FixProposalGenerator(provider=mock_provider)
    service = FixProposalService(session=db_session, generator=generator)

    # 1. Generate Proposal
    proposal = await service.generate_proposal_for_finding(finding_id=finding.id)
    assert proposal.status == "pending"
    assert "SELECT * FROM users" in proposal.proposed_snippet
    assert "--- a/app/auth.py" in proposal.diff_patch or "+++ b/app/auth.py" in proposal.diff_patch
    assert proposal.explanation == "Parameterized query prevents SQLi"
    assert proposal.potential_side_effects == "None"

    # 2. Strict Human Approval Gate: Attempting to apply before approval MUST fail with 403
    with pytest.raises(RevoraException) as exc_info:
        await service.apply_proposal(proposal_id=proposal.id, applied_by="dev@example.com")
    assert exc_info.value.status_code == 403
    assert "Human approval is mandatory" in str(exc_info.value.message)

    # 3. Approve Proposal
    approved = await service.review_proposal(
        proposal_id=proposal.id,
        action="approve",
        reviewed_by="security_lead@example.com",
        review_notes="Looks safe and verified against SQL injection.",
    )
    assert approved.status == "approved"
    assert approved.reviewed_by == "security_lead@example.com"
    assert approved.reviewed_at is not None

    # 4. Now apply should succeed
    applied = await service.apply_proposal(proposal_id=proposal.id, applied_by="dev@example.com")
    assert applied.status == "applied"
    assert "Applied by dev@example.com" in applied.review_notes
