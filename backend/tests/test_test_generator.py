"""Unit and Integration Tests for AI Test Generation & Review Workflow (Phase 7.4)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.test_generator.generator import TestSuiteGenerator
from app.services.test_suggestion_service import TestSuggestionService


@pytest.mark.asyncio
async def test_test_generation_and_review_acceptance(db_session: AsyncSession):
    org = Organization(name="TestOrg", slug="test-org")
    db_session.add(org)
    await db_session.flush()

    repo = Repository(
        organization_id=org.id,
        name="test-repo",
        full_name="TestOrg/test-repo",
        owner_login="TestOrg",
        default_branch="main",
        github_repo_id=665544,
    )
    db_session.add(repo)
    await db_session.flush()

    pr = PullRequest(
        repository_id=repo.id,
        github_pr_id=3344,
        pr_number=9,
        title="feat: add math processor",
        author_login="author",
        source_branch="feat/math",
        target_branch="main",
        head_sha="sha_test_1",
        base_sha="sha_base_0",
    )
    db_session.add(pr)
    await db_session.commit()

    mock_provider = MockAIProvider(
        canned_response='{"target_function": "compute_total", "test_code": "def test_compute_total():\\n    assert True\\n", "edge_cases_description": "Boundary and zero values", "security_considerations": "Integer overflow"}'
    )
    generator = TestSuiteGenerator(provider=mock_provider)
    service = TestSuggestionService(session=db_session, generator=generator)

    # 1. Generate tests
    tests = await service.generate_tests_for_pr(pull_request_id=pr.id, framework="pytest")
    assert len(tests) >= 1
    t1 = tests[0]
    assert t1.review_status == "draft"
    assert t1.target_function == "compute_total"
    assert "test_compute_total" in t1.test_code
    assert "Boundary and zero values" in t1.edge_cases_description

    # 2. Review test suggestion (Accept)
    accepted = await service.review_test_suggestion(
        suggestion_id=t1.id,
        action="accept",
        reviewed_by="qa_lead@example.com",
        feedback_notes="Approved for integration test suite.",
    )
    assert accepted.review_status == "accepted"
    assert accepted.reviewed_by == "qa_lead@example.com"
    assert accepted.reviewed_at is not None
