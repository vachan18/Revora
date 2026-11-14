"""Unit and Integration Tests for Multi-Model Review & Consensus Intelligence (Phase 7.1)."""

import pytest

from app.review_engine.multi_model.consensus_engine import ConsensusEngine, MultiModelReviewEngine
from app.review_engine.multi_model.schemas import ModelExecutionResult
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.schemas import (
    DiffHunk,
    EngineFinding,
    ParsedFileDiff,
    ReviewCategory,
    Severity,
)


def create_sample_finding(file_path: str, line: int, title: str, category=ReviewCategory.SECURITY, score=0.9):
    return EngineFinding(
        category=category,
        severity=Severity.HIGH,
        file_path=file_path,
        line_start=line,
        line_end=line,
        title=title,
        description=f"Description for {title}",
        technical_evidence=f"Evidence at line {line}",
        potential_impact="Potential vulnerability impact",
        suggested_remediation="Apply parameterized sanitizer",
        confidence_score=score,
    )


def test_consensus_engine_unanimous_agreement():
    f1 = create_sample_finding("app/auth.py", 15, "SQL Injection Flaw", score=0.95)
    f2 = create_sample_finding("app/auth.py", 15, "SQL Injection Flaw", score=0.85)

    res1 = ModelExecutionResult(provider_name="gemini", model_name="gemini-1.5-pro", duration_ms=100, findings_count=1, raw_findings=[f1])
    res2 = ModelExecutionResult(provider_name="openai", model_name="gpt-4o", duration_ms=120, findings_count=1, raw_findings=[f2])

    consolidated = ConsensusEngine.consolidate_findings([res1, res2])
    assert len(consolidated) == 1
    c = consolidated[0]
    assert c.consensus_level == "unanimous"
    assert c.agreement_rate == 1.0
    assert set(c.models_agreed) == {"gemini", "openai"}
    assert len(c.models_diverged) == 0
    assert "Model agreement does not constitute proof of correctness" in c.consensus_disclaimer


def test_consensus_engine_divergence_tracking():
    f_gemini = create_sample_finding("app/auth.py", 15, "SQL Injection", score=0.9)
    f_openai = create_sample_finding("app/utils.py", 42, "Unchecked Division", category=ReviewCategory.BUG, score=0.8)

    res1 = ModelExecutionResult(provider_name="gemini", model_name="gemini-1.5-pro", duration_ms=100, findings_count=1, raw_findings=[f_gemini])
    res2 = ModelExecutionResult(provider_name="openai", model_name="gpt-4o", duration_ms=110, findings_count=1, raw_findings=[f_openai])

    consolidated = ConsensusEngine.consolidate_findings([res1, res2])
    assert len(consolidated) == 2

    # Verify each model has its own unique finding with divergence tracked
    c_sql = next(c for c in consolidated if c.file_path == "app/auth.py")
    assert c_sql.consensus_level == "single_model"
    assert c_sql.agreement_rate == 0.5
    assert c_sql.models_agreed == ["gemini"]
    assert c_sql.models_diverged == ["openai"]

    c_div = next(c for c in consolidated if c.file_path == "app/utils.py")
    assert c_div.consensus_level == "single_model"
    assert c_div.models_agreed == ["openai"]
    assert c_div.models_diverged == ["gemini"]


@pytest.mark.asyncio
async def test_multi_model_review_engine_execution():
    p1 = MockAIProvider(model_name="mock-gemini")
    p2 = MockAIProvider(model_name="mock-openai")

    engine = MultiModelReviewEngine(providers=[p1, p2])

    hunk = DiffHunk(
        old_start=10, old_lines=3, new_start=10, new_lines=4,
        header="@@ -10,3 +10,4 @@",
        content="@@ -10,3 +10,4 @@\n+    eval(user_input)\n",
    )
    file_diff = ParsedFileDiff(
        file_path="app/exec.py",
        status="modified",
        hunks=[hunk],
        additions=1,
        deletions=0,
        all_changed_lines=[10],
    )

    report = await engine.execute_multi_model_review(
        bounded_files=[file_diff],
        review_id="rev-multi-123",
    )

    assert report.total_models_evaluated == 2
    assert report.total_unique_findings >= 1
    assert len(report.model_results) == 2
    assert "Multi-model agreement is an indicator of model alignment" in report.consensus_disclaimer
