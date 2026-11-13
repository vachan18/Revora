"""Unit and Integration Tests for REVORA AI Review Engine (Phase 4)."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.main import app
from app.models.organization import Organization
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.user import User
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.schemas import (
    EngineFinding,
    ParsedDiff,
    ParsedFileDiff,
    ReviewCategory,
    Severity,
    ValidationStatus,
)
from app.review_engine.static.heuristic_scanner import HeuristicScanner
from app.review_engine.validator import FindingValidator


SAMPLE_VULNERABLE_DIFF = """diff --git a/backend/app/auth.py b/backend/app/auth.py
new file mode 100644
index 0000000..1111111
--- /dev/null
+++ b/backend/app/auth.py
@@ -0,0 +1,15 @@
+import os
+import pickle
+
+AWS_ACCESS_KEY = "AKIA1111111111111111"
+
+def authenticate_user(cursor, username, token):
+    query = f"SELECT * FROM users WHERE username = '{username}'"
+    cursor.execute(query)
+    data = pickle.loads(token)
+    return data
+
+def run_admin_command(cmd):
+    import subprocess
+    return subprocess.run(cmd, shell=True)
+"""

SAMPLE_SAFE_DIFF = """diff --git a/backend/app/calculator.py b/backend/app/calculator.py
new file mode 100644
index 0000000..2222222
--- /dev/null
+++ b/backend/app/calculator.py
@@ -0,0 +1,12 @@
+import os
+
+def add_numbers(a: int, b: int) -> int:
+    \"\"\"Safely sum two numbers.\"\"\"
+    return a + b
+
+def get_user_data(cursor, user_id: str):
+    cursor.execute("SELECT id, name FROM users WHERE id = %s", (user_id,))
+    return cursor.fetchone()
+"""


class TestDiffParser:
    def test_parse_empty_diff(self):
        parsed = DiffParser.parse_diff("")
        assert parsed.files == []
        assert parsed.total_additions == 0

    def test_parse_vulnerable_diff(self):
        parsed = DiffParser.parse_diff(SAMPLE_VULNERABLE_DIFF)
        assert len(parsed.files) == 1
        f = parsed.files[0]
        assert f.file_path == "backend/app/auth.py"
        assert f.language == "python"
        assert f.status == "added"
        assert f.additions == 15
        assert 4 in f.all_changed_lines  # AWS_ACCESS_KEY line

    def test_language_detection(self):
        assert DiffParser.detect_language("src/index.ts") == "typescript"
        assert DiffParser.detect_language("backend/main.py") == "python"
        assert DiffParser.detect_language("app/schema.sql") == "sql"
        assert DiffParser.detect_language("unknown.xyz") == "unknown"


class TestHeuristicScanner:
    def test_detects_vulnerabilities(self):
        parsed = DiffParser.parse_diff(SAMPLE_VULNERABLE_DIFF)
        findings = HeuristicScanner.scan_diff(parsed)

        titles = [f.title for f in findings]
        assert any("AWS" in t for t in titles)
        assert any("SQL Injection" in t for t in titles)
        assert any("Pickle" in t or "Deserialization" in t for t in titles)
        assert any("shell=True" in t or "Command Injection" in t for t in titles)

    def test_safe_diff_produces_no_critical_findings(self):
        parsed = DiffParser.parse_diff(SAMPLE_SAFE_DIFF)
        findings = HeuristicScanner.scan_diff(parsed)
        critical_or_high = [f for f in findings if f.severity in (Severity.CRITICAL, Severity.HIGH)]
        assert len(critical_or_high) == 0


class TestFindingValidator:
    def test_validate_line_references(self):
        parsed = DiffParser.parse_diff(SAMPLE_VULNERABLE_DIFF)
        
        # Valid finding on changed line 4
        valid_finding = EngineFinding(
            category=ReviewCategory.SECURITY,
            severity=Severity.CRITICAL,
            file_path="backend/app/auth.py",
            line_start=4,
            line_end=4,
            title="AWS Key Leak",
            description="Hardcoded key",
            technical_evidence="AKIA...",
            potential_impact="AWS compromise",
            suggested_remediation="Use env var",
        )

        # Invalid finding referencing line 999 far outside the diff
        invalid_line_finding = EngineFinding(
            category=ReviewCategory.BUG,
            severity=Severity.LOW,
            file_path="backend/app/auth.py",
            line_start=999,
            line_end=999,
            title="Ghost Line Bug",
            description="Outside diff",
            technical_evidence="Line 999",
            potential_impact="None",
            suggested_remediation="None",
        )

        # Invalid finding on totally unrelated file
        unrelated_file_finding = EngineFinding(
            category=ReviewCategory.BUG,
            severity=Severity.LOW,
            file_path="other/unrelated.py",
            line_start=1,
            line_end=1,
            title="Unrelated File",
            description="Not in diff",
            technical_evidence="None",
            potential_impact="None",
            suggested_remediation="None",
        )

        results = FindingValidator.validate_line_references(
            [valid_finding, invalid_line_finding, unrelated_file_finding],
            parsed,
        )

        assert len(results) == 1
        assert results[0].validation_status == ValidationStatus.VALIDATED
        assert results[0].title == "AWS Key Leak"

    def test_deduplication(self):
        f1 = EngineFinding(
            category=ReviewCategory.SECURITY,
            severity=Severity.CRITICAL,
            file_path="backend/app/auth.py",
            line_start=6,
            line_end=7,
            title="SQL Injection",
            description="Unsanitized formatting",
            technical_evidence="cursor.execute(query)",
            potential_impact="DB leak",
            suggested_remediation="Use %s",
            confidence_score=0.95,
        )
        f2 = EngineFinding(
            category=ReviewCategory.SECURITY,
            severity=Severity.HIGH,
            file_path="backend/app/auth.py",
            line_start=6,
            line_end=6,
            title="SQL Injection Vulnerability",
            description="String interpolation in SQL",
            technical_evidence="SELECT * FROM users",
            potential_impact="DB leak",
            suggested_remediation="Use parameterized queries",
            confidence_score=0.85,
        )

        deduped = FindingValidator.deduplicate_findings([f1, f2])
        assert len(deduped) == 1
        assert deduped[0].confidence_score == 0.95

    def test_calculate_summary(self):
        findings = [
            EngineFinding(
                category=ReviewCategory.SECURITY,
                severity=Severity.CRITICAL,
                file_path="backend/app/auth.py",
                line_start=4,
                line_end=4,
                title="Critical Flaw",
                description="desc",
                technical_evidence="ev",
                potential_impact="imp",
                suggested_remediation="rem",
            )
        ]
        summary = FindingValidator.calculate_summary(findings, duration_ms=120)
        assert summary.total_findings == 1
        assert summary.critical_count == 1
        assert summary.conclusion == "changes_requested"
        assert "REVORA AI Code Review Summary" in summary.summary_markdown


class TestAIProviders:
    @pytest.mark.asyncio
    async def test_mock_provider(self):
        provider = MockAIProvider()
        assert provider.provider_name == "mock"
        assert await provider.check_health() is True

        res = await provider.complete("Check code with eval(input)")
        assert "eval" in res or "findings" in res

    def test_provider_factory(self):
        mock_p = get_ai_provider("mock")
        assert mock_p.provider_name == "mock"

        gemini_p = get_ai_provider("gemini")
        assert gemini_p.provider_name == "gemini"

        openai_p = get_ai_provider("openai")
        assert openai_p.provider_name == "openai"

        ollama_p = get_ai_provider("ollama")
        assert ollama_p.provider_name == "ollama"

        with pytest.raises(Exception):
            get_ai_provider("non_existent_provider")


class TestReviewPipeline:
    @pytest.mark.asyncio
    async def test_pipeline_on_vulnerable_code(self):
        provider = MockAIProvider()
        pipeline = ReviewPipeline(provider=provider)
        result = await pipeline.run(
            diff_text=SAMPLE_VULNERABLE_DIFF,
            commit_sha="a1b2c3d4",
        )

        assert result.commit_sha == "a1b2c3d4"
        assert len(result.findings) >= 3
        assert result.summary.critical_count >= 1
        assert result.summary.conclusion == "changes_requested"

    @pytest.mark.asyncio
    async def test_pipeline_on_safe_code(self):
        provider = MockAIProvider()
        pipeline = ReviewPipeline(provider=provider)
        result = await pipeline.run(
            diff_text=SAMPLE_SAFE_DIFF,
            commit_sha="safe1234",
        )

        assert result.commit_sha == "safe1234"
        critical_high = [f for f in result.findings if f.severity in (Severity.CRITICAL, Severity.HIGH)]
        assert len(critical_high) == 0
        assert result.summary.conclusion == "approved"

    @pytest.mark.asyncio
    async def test_pipeline_db_persistence(self, db_session: AsyncSession):
        org = Organization(name="ReviewOrg", slug="review-org")
        db_session.add(org)
        await db_session.flush()

        repo = Repository(
            organization_id=org.id,
            github_repo_id=999888,
            name="demo-repo",
            full_name="ReviewOrg/demo-repo",
            owner_login="ReviewOrg",
            default_branch="main",
        )
        db_session.add(repo)
        await db_session.flush()

        pr = PullRequest(
            repository_id=repo.id,
            github_pr_id=777666,
            pr_number=42,
            title="feat: add auth layer",
            author_login="octocat",
            source_branch="feature/auth",
            target_branch="main",
            head_sha="deadbeef1234",
            base_sha="basebeef0000",
        )
        db_session.add(pr)
        await db_session.flush()

        provider = MockAIProvider()
        pipeline = ReviewPipeline(provider=provider)
        result = await pipeline.run(
            diff_text=SAMPLE_VULNERABLE_DIFF,
            commit_sha=pr.head_sha,
            repository_id=repo.id,
            pull_request_id=pr.id,
            db=db_session,
        )

        assert result.summary.total_findings > 0
        # Verify review created in DB
        from app.models.review import Review
        from app.models.review_finding import ReviewFinding
        from sqlalchemy import select

        stmt = select(Review).where(Review.pull_request_id == pr.id)
        res = await db_session.execute(stmt)
        persisted_review = res.scalars().first()
        assert persisted_review is not None
        assert persisted_review.status == "completed"
        assert persisted_review.conclusion == "changes_requested"

        f_stmt = select(ReviewFinding).where(ReviewFinding.review_id == persisted_review.id)
        f_res = await db_session.execute(f_stmt)
        persisted_findings = f_res.scalars().all()
        assert len(persisted_findings) > 0


class TestReviewAPIEndpoints:
    @pytest.mark.asyncio
    async def test_analyze_diff_endpoint(self, client: AsyncClient, auth_headers: dict):
        payload = {
            "diff_text": SAMPLE_VULNERABLE_DIFF,
            "commit_sha": "test-sha",
            "provider": "mock",
        }
        response = await client.post(
            "/api/v1/reviews/analyze-diff",
            json=payload,
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["commit_sha"] == "test-sha"
        assert len(data["findings"]) >= 2
        assert data["summary"]["conclusion"] == "changes_requested"
