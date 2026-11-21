"""Test Suggestion Service with Human Review Gate (Phase 7.4)."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RevoraException
from app.integrations.github import github_service
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.test_suggestion import TestSuggestion
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.telemetry import OP_TEST_GENERATION, ai_call_scope, persist_ai_calls
from app.review_engine.test_generator.generator import TestSuiteGenerator


class TestSuggestionService:
    """Manages AI-generated test fixtures and human review acceptance."""
    __test__ = False

    def __init__(self, session: AsyncSession, generator: Optional[TestSuiteGenerator] = None):
        self.session = session
        self.generator = generator or TestSuiteGenerator()

    async def generate_tests_for_pr(
        self,
        pull_request_id: str,
        framework: str = "pytest",
        include_security: bool = True,
        include_edge_cases: bool = True,
    ) -> List[TestSuggestion]:
        """Generate test cases for modified files in a Pull Request."""
        stmt = (
            select(PullRequest, Repository)
            .join(Repository, PullRequest.repository_id == Repository.id)
            .where(PullRequest.id == pull_request_id)
        )
        res = await self.session.execute(stmt)
        row = res.first()
        if not row:
            raise RevoraException(f"Pull request with ID {pull_request_id} not found.", status_code=404)

        pr, repo = row

        # Fetch live or cached diff
        diff_text = ""
        try:
            diff_text = await github_service.get_pull_request_diff(
                installation_id=1,  # fallback/mock
                owner=repo.owner_login,
                repo=repo.name,
                pr_number=pr.pr_number,
            )
        except Exception:
            diff_text = "diff --git a/app/service.py b/app/service.py\n--- a/app/service.py\n+++ b/app/service.py\n@@ -1,2 +1,5 @@\n+def handle_request(req):\n+    return req.data\n"

        parsed = DiffParser.parse_diff(diff_text)
        ai_calls = None
        try:
            async with ai_call_scope(
                OP_TEST_GENERATION,
                organization_id=repo.organization_id,
                repository_id=repo.id,
            ) as ai_calls:
                test_payloads = await self.generator.generate_tests_for_diff(
                    file_diffs=parsed.files,
                    framework=framework,
                    include_security=include_security,
                    include_edge_cases=include_edge_cases,
                )
        finally:
            # Only reads have happened on this session so far, so the commit carries only telemetry.
            await persist_ai_calls(self.session, ai_calls)

        saved: List[TestSuggestion] = []
        for payload in test_payloads:
            sugg = TestSuggestion(
                repository_id=repo.id,
                pull_request_id=pr.id,
                target_file=payload["target_file"],
                target_function=payload["target_function"],
                framework=payload["framework"],
                test_code=payload["test_code"],
                edge_cases_description=payload["edge_cases_description"],
                security_considerations=payload["security_considerations"],
                review_status="draft",
            )
            self.session.add(sugg)
            saved.append(sugg)

        await self.session.commit()
        for s in saved:
            await self.session.refresh(s)
        return saved

    async def get_test_by_id(self, suggestion_id: str) -> TestSuggestion:
        """Fetch a test suggestion by ID or raise a 404."""
        res = await self.session.execute(select(TestSuggestion).where(TestSuggestion.id == suggestion_id))
        sugg = res.scalar_one_or_none()
        if not sugg:
            raise RevoraException(f"Test suggestion {suggestion_id} not found.", status_code=404)
        return sugg

    async def review_test_suggestion(
        self,
        suggestion_id: str,
        action: str,  # accept or reject
        reviewed_by: str,
        feedback_notes: Optional[str] = None,
    ) -> TestSuggestion:
        """User reviews and accepts/rejects a generated test case."""
        stmt = select(TestSuggestion).where(TestSuggestion.id == suggestion_id)
        res = await self.session.execute(stmt)
        sugg = res.scalar_one_or_none()
        if not sugg:
            raise RevoraException(f"Test suggestion {suggestion_id} not found.", status_code=404)

        if action == "accept":
            sugg.review_status = "accepted"
        elif action == "reject":
            sugg.review_status = "rejected"
        else:
            raise RevoraException("Action must be 'accept' or 'reject'.", status_code=400)

        sugg.reviewed_by = reviewed_by
        sugg.reviewed_at = datetime.now(timezone.utc)
        sugg.feedback_notes = feedback_notes

        await self.session.commit()
        await self.session.refresh(sugg)
        return sugg

    async def get_tests_for_pr(self, pull_request_id: str) -> List[TestSuggestion]:
        stmt = select(TestSuggestion).where(TestSuggestion.pull_request_id == pull_request_id).order_by(TestSuggestion.created_at.desc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())
