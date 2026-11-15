"""Tests for Cycle 4 AI Fix Verification Workflow & Safety Guardrails (Section 5)."""

import pytest

from app.core.exceptions import RevoraException
from app.services.fix_verifier import FixVerifier


def test_fix_verifier_valid_patch():
    """Verify clean Python patch passes syntax, security re-scan, and test checks."""
    proposed = """def safe_divide(a: float, b: float) -> float:
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
"""
    original = "return a / b"

    report = FixVerifier.verify_patch(
        proposed_snippet=proposed,
        original_snippet=original,
        file_path="math_ops.py",
    )

    assert report.syntax_valid is True
    assert report.security_clean is True
    assert report.tests_passed is True
    assert report.can_be_approved is True
    assert report.risk_level == "low"
    assert len(report.new_findings_detected) == 0


def test_fix_verifier_rejects_syntax_error():
    """Verify proposed patch with broken syntax is flagged and blocked from approval."""
    broken = """def broken_fn(:
    return 1 +
"""
    report = FixVerifier.verify_patch(
        proposed_snippet=broken,
        original_snippet="return 1",
        file_path="ops.py",
    )

    assert report.syntax_valid is False
    assert report.can_be_approved is False
    assert any("SyntaxError" in f for f in report.new_findings_detected)


def test_fix_verifier_catches_security_regression_in_patch():
    """Verify patch attempting to use dangerous eval or hardcoded secret is detected and blocked."""
    insecure_patch = """def dynamic_lookup(user_input):
    # Dangerous eval introduced in patch!
    return eval(user_input)
"""
    report = FixVerifier.verify_patch(
        proposed_snippet=insecure_patch,
        original_snippet="return user_input",
        file_path="service.py",
    )

    assert report.security_clean is False
    assert report.can_be_approved is False
    assert report.risk_level == "critical"
    assert any("eval" in f.lower() or "security" in f.lower() for f in report.new_findings_detected)


def test_fix_verifier_catches_leaked_secret_in_patch():
    """Verify patch introducing hardcoded token/secret pattern is detected and blocked."""
    secret_patch = """def init_client():
    webhook_url = "https://hooks.slack.com/services/T12345678/B12345678/123456789012345678901234"
    return webhook_url
"""
    report = FixVerifier.verify_patch(
        proposed_snippet=secret_patch,
        original_snippet="return None",
        file_path="client.py",
    )

    assert report.security_clean is False
    assert report.can_be_approved is False
