"""Tests for Issue #59: Semantic Finding Deduplication via Text Embeddings & Similarity Clustering."""

import time
import pytest

from app.review_engine.deduplication import LightweightEmbeddingEngine, SemanticDeduplicator
from app.review_engine.schemas import EngineFinding, ReviewCategory, Severity


def test_embedding_engine_cosine_similarity():
    """Verify hash embeddings and cosine similarity computation."""
    text1 = "Critical SQL injection detected in user authentication endpoint"
    text2 = "Severe SQL injection vulnerability in user login query"
    text3 = "Unrelated CSS color contrast accessibility warning"

    v1 = LightweightEmbeddingEngine.compute_embedding(text1)
    v2 = LightweightEmbeddingEngine.compute_embedding(text2)
    v3 = LightweightEmbeddingEngine.compute_embedding(text3)

    sim_related = LightweightEmbeddingEngine.cosine_similarity(v1, v2)
    sim_unrelated = LightweightEmbeddingEngine.cosine_similarity(v1, v3)

    assert sim_related > 0.30
    assert sim_related > sim_unrelated


def test_semantic_deduplicator_merges_equivalent_findings():
    """Verify semantic deduplicator clusters two findings with different wording describing the same defect."""
    f1 = EngineFinding(
        category=ReviewCategory.SECURITY,
        severity=Severity.CRITICAL,
        file_path="app/auth.py",
        line_start=42,
        line_end=45,
        title="SQL Injection vulnerability in login handler",
        description="User input is directly concatenated into SQL query string.",
        technical_evidence="query = f'SELECT * FROM users WHERE email={email}'",
        potential_impact="Full database compromise",
        suggested_remediation="Use parameterized queries with SQLAlchemy text or ORM filter.",
        confidence_score=0.92,
        source="gemini",
    )

    f2 = EngineFinding(
        category=ReviewCategory.SECURITY,
        severity=Severity.HIGH,
        file_path="app/auth.py",
        line_start=41,
        line_end=46,
        title="Unsanitized raw SQL query with unvalidated parameter",
        description="The SQL string interpolation allows remote arbitrary query execution.",
        technical_evidence="SELECT * FROM users WHERE email={email}",
        potential_impact="Unauthorized data exfiltration",
        suggested_remediation="Sanitize or bind variables using parameterized execution.",
        confidence_score=0.88,
        source="claude",
    )

    f_unrelated = EngineFinding(
        category=ReviewCategory.PERFORMANCE,
        severity=Severity.LOW,
        file_path="app/auth.py",
        line_start=120,
        line_end=125,
        title="Inefficient list comprehension",
        description="Consider using generator expression instead of list allocation.",
        technical_evidence="[x for x in data]",
        potential_impact="Higher memory utilization",
        suggested_remediation="Use (x for x in data)",
        confidence_score=0.75,
        source="bandit",
    )

    deduplicator = SemanticDeduplicator()

    start_t = time.perf_counter()
    results = deduplicator.deduplicate([f1, f2, f_unrelated])
    duration_ms = (time.perf_counter() - start_t) * 1000

    # f1 and f2 should be merged into 1 consolidated finding
    assert len(results) == 2
    # Execution time SLA: <500ms
    assert duration_ms < 500.0

    merged = next(r for r in results if r.line_start <= 42)
    assert merged.severity == Severity.CRITICAL
    assert "gemini" in merged.source and "claude" in merged.source
    assert "Consensus Agreement" in merged.description
