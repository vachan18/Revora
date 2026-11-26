"""Unit tests for GitHubReviewFormatter."""

from app.review_engine.github_formatter import GitHubReviewFormatter
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.schemas import EngineFinding, ReviewCategory, ReviewSummary, Severity, ValidationStatus


def test_format_inline_comment_critical_with_suggestion():
    finding = EngineFinding(
        category=ReviewCategory.SECURITY,
        severity=Severity.CRITICAL,
        file_path="src/api/auth.py",
        line_start=45,
        line_end=45,
        title="SQL Injection in user lookup query",
        description="User controlled input is interpolated into raw SQL.",
        technical_evidence="cursor.execute(f'SELECT * FROM users WHERE id = {user_id}')",
        potential_impact="Arbitrary database read/write access.",
        suggested_remediation="Use parameterized query with %s placeholders.",
        confidence_score=0.98,
        validation_status=ValidationStatus.VALIDATED,
        remediation_snippet="cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))",
        cwe_id="CWE-89",
        rule_id="bandit:B608",
        source="bandit",
    )

    comment = GitHubReviewFormatter.format_inline_comment(finding)

    # Assertions
    assert "🔴 **CRITICAL**" in comment
    assert "CWE-89" in comment
    assert "bandit:B608" in comment
    assert "<!-- revora-fingerprint: src/api/auth.py:45:bandit:B608 -->" in comment
    assert "```suggestion" in comment
    assert "cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))" in comment
    assert "Provisional Notice" not in comment


def test_format_inline_comment_low_confidence_provisional_advisory():
    finding = EngineFinding(
        category=ReviewCategory.SECURITY,
        severity=Severity.HIGH,
        file_path="src/utils/crypto.py",
        line_start=12,
        line_end=12,
        title="Potential insecure random number generation",
        description="random.random() used where secrets might be expected.",
        technical_evidence="token = random.random()",
        potential_impact="Predictable tokens.",
        suggested_remediation="Use secrets.token_hex().",
        confidence_score=0.55,  # Low confidence
        validation_status=ValidationStatus.VALIDATED,
        rule_id="S311",
        source="ruff",
    )

    comment = GitHubReviewFormatter.format_inline_comment(finding)

    # Crucial security rule: never present low-confidence findings as definite vulnerabilities
    assert "⚠️ **Provisional Notice**: This finding has confidence of 55%" in comment
    assert "Please verify local execution context" in comment


def test_validate_comment_positions_inside_and_outside_diff():
    diff_text = """diff --git a/app/main.py b/app/main.py
--- a/app/main.py
+++ b/app/main.py
@@ -10,3 +10,4 @@ def run():
     print("starting")
+    user = input()
+    eval(user)
"""
    parsed_diff = DiffParser.parse_diff(diff_text)

    # Finding on line 12 (eval(user)) is INSIDE diff hunk
    f_inside = EngineFinding(
        category=ReviewCategory.SECURITY,
        severity=Severity.CRITICAL,
        file_path="app/main.py",
        line_start=12,
        line_end=12,
        title="Arbitrary code execution via eval",
        description="eval used on user input",
        technical_evidence="eval(user)",
        potential_impact="Remote code execution",
        suggested_remediation="Avoid eval; use safe parser",
        confidence_score=0.99,
        validation_status=ValidationStatus.VALIDATED,
    )

    # Finding on line 99 is OUTSIDE diff hunk
    f_outside = EngineFinding(
        category=ReviewCategory.CODE_QUALITY,
        severity=Severity.LOW,
        file_path="app/main.py",
        line_start=99,
        line_end=99,
        title="Unused variable in untouched code",
        description="x = 1 never read",
        technical_evidence="x = 1",
        potential_impact="Dead code",
        suggested_remediation="Remove variable",
        confidence_score=0.90,
        validation_status=ValidationStatus.VALIDATED,
    )

    inline_candidates, summary_only = GitHubReviewFormatter.validate_comment_positions(
        findings=[f_inside, f_outside],
        parsed_diff=parsed_diff,
    )

    assert len(inline_candidates) == 1
    assert inline_candidates[0][0] == f_inside
    assert inline_candidates[0][1] == 12

    assert len(summary_only) == 1
    assert summary_only[0] == f_outside


def test_format_review_summary_complete():
    summary = ReviewSummary(
        total_findings=2,
        critical_count=1,
        high_count=0,
        medium_count=1,
        low_count=0,
        info_count=0,
        category_counts={"security": 1, "code_quality": 1},
        conclusion="changes_requested",
        summary_markdown="1 critical security vulnerability found.",
        duration_ms=450,
        provider_used="gemini",
        model_used="gemini-2.5-pro",
    )

    summary_text = GitHubReviewFormatter.format_review_summary(
        summary=summary,
        total_findings=2,
        inline_count=1,
        summary_only_findings=[],
        resolved_findings=[{"title": "Unclosed database session", "file_path": "app/db.py", "line_start": 20}],
        pr_number=42,
        commit_sha="a1b2c3d4e5f6",
        repo_name="acme/revora-test",
    )

    assert "🔴 REVORA Automated Review for `acme/revora-test#42`" in summary_text
    assert "`a1b2c3d4`" in summary_text
    assert "🔴 Critical | 1" in summary_text
    assert "🔄 Changes Since Last Review" in summary_text
    assert "✅ Resolved (1)" in summary_text
    assert "Unclosed database session" in summary_text
    assert "Review Scope & Limitations" in summary_text
    assert "Approval Policy" in summary_text
