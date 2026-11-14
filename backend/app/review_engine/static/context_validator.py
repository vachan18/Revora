"""Context Validator & False-Positive Reduction Layer.

Validates whether static scanner findings are realistically exploitable
in the surrounding execution context (test files, comments, sanitization,
placeholders, or mock fixtures).
"""

import re
from typing import List, Optional

from app.review_engine.schemas import EngineFinding, FindingStatus, Severity

TEST_PATH_PATTERNS = [
    r"(?:^|[/\\])(?:tests?|__tests__|fixtures?|mocks?|spec|testing)[/\\]",
    r"test_[a-zA-Z0-9_]+\.py$",
    r"[a-zA-Z0-9_]+_test\.py$",
    r"[a-zA-Z0-9_\.]+\.(?:spec|test)\.[jt]sx?$",
]

PLACEHOLDER_SECRETS = [
    "AKIAIOSFODNN7EXAMPLE",
    "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
    "ghp_000000000000000000000000000000000000",
    "sk_test_000000000000000000000000",
    "insert-token-here",
    "your-secret-key",
    "placeholder",
    "change_me",
    "dummy_secret",
    "fake_key",
    "example_key",
    "00000000000000000000",
    "1234567890abcdefghijklmnopqrstuvwxyz",
]

SANITIZERS = {
    "cross_site_scripting": [
        r"DOMPurify\.sanitize",
        r"validator\.escape",
        r"html\.escape",
        r"escapeHtml",
        r"encodeURIComponent",
        r"sanitizeHtml",
    ],
    "injection": [
        r"shlex\.quote",
        r"bindparams",
        r"\.bind\(",
        r"cursor\.execute\([^,]+,\s*\(",
        r"cursor\.execute\([^,]+,\s*\[",
        r"cursor\.execute\([^,]+,\s*\{",
        r"text\([^)]+\)\.params\(",
    ],
    "cryptography": [
        r"hmac\.compare_digest",
        r"crypto\.timingSafeEqual",
        r"constantTimeCompare",
    ],
}


class ContextValidator:
    """Validates finding context to dismiss false positives and calibrate confidence."""

    @classmethod
    def validate_finding_context(
        cls,
        finding: EngineFinding,
        surrounding_lines: Optional[List[str]] = None,
    ) -> EngineFinding:
        """Analyze code context around the finding, adjust confidence, and dismiss false positives."""
        file_path_lower = finding.file_path.lower().replace("\\", "/")
        evidence = finding.technical_evidence or ""
        evidence_stripped = evidence.strip()

        # 1. Commented-out code check
        if cls._is_commented_code(evidence_stripped):
            finding.finding_status = FindingStatus.DISMISSED_FALSE_POSITIVE
            finding.dismissal_reason = "Line is commented out and not executable in runtime."
            finding.is_false_positive = True
            finding.severity = Severity.INFO
            finding.confidence_score = 0.20
            return finding

        # 2. Dummy / placeholder secret check
        for placeholder in PLACEHOLDER_SECRETS:
            if placeholder.lower() in evidence_stripped.lower():
                finding.finding_status = FindingStatus.DISMISSED_FALSE_POSITIVE
                finding.dismissal_reason = "Identified as documentation placeholder or dummy test credential."
                finding.is_false_positive = True
                finding.severity = Severity.INFO
                finding.confidence_score = 0.15
                return finding

        # 3. Active sanitization wrapper check
        surrounding_text = "\n".join(surrounding_lines) if surrounding_lines else evidence_stripped
        category_str = finding.security_category.value if hasattr(finding.security_category, "value") else str(finding.security_category or "")
        if not category_str:
            category_str = finding.category.value if hasattr(finding.category, "value") else str(finding.category or "")

        for cat_key, patterns in SANITIZERS.items():
            if cat_key in category_str.lower() or cat_key in finding.title.lower():
                for pat in patterns:
                    if re.search(pat, surrounding_text, re.IGNORECASE):
                        finding.finding_status = FindingStatus.DISMISSED_FALSE_POSITIVE
                        finding.dismissal_reason = f"Active mitigation detected in context ({pat})."
                        finding.is_false_positive = True
                        finding.severity = Severity.INFO
                        finding.confidence_score = 0.30
                        return finding

        # 4. Test code context check
        is_test = any(re.search(pat, file_path_lower) for pat in TEST_PATH_PATTERNS)
        if is_test:
            cls._apply_test_context_adjustment(finding)

        # 5. Calibrate confidence score
        finding.confidence_score = round(min(1.0, max(0.1, finding.confidence_score)), 2)

        return finding

    @classmethod
    def _is_commented_code(cls, line: str) -> bool:
        """Check if line is a comment in Python, JavaScript, TypeScript, or YAML."""
        if not line:
            return False
        return (
            line.startswith("#")
            or line.startswith("//")
            or line.startswith("/*")
            or line.startswith("*")
            or line.startswith("<!--")
        )

    @classmethod
    def _apply_test_context_adjustment(cls, finding: EngineFinding) -> None:
        """Demote severity and adjust confidence for test fixtures and mock environments."""
        context_details = finding.context_details or {}
        context_details["in_test_fixture"] = True

        # Demote severity in test files
        sev_val = finding.severity.value if hasattr(finding.severity, "value") else str(finding.severity)
        if sev_val == "critical":
            finding.severity = Severity.MEDIUM
            context_details["severity_demoted_from"] = "critical"
        elif sev_val == "high":
            finding.severity = Severity.LOW
            context_details["severity_demoted_from"] = "high"

        # Slight confidence adjustment in test context
        finding.confidence_score = max(0.50, finding.confidence_score - 0.20)
        finding.context_details = context_details

    @classmethod
    def filter_and_validate(
        cls,
        findings: List[EngineFinding],
        file_contexts: Optional[dict] = None,
    ) -> List[EngineFinding]:
        """Batch validate all findings through the context validator."""
        validated: List[EngineFinding] = []
        for f in findings:
            surrounding = None
            if file_contexts and f.file_path in file_contexts:
                surrounding = file_contexts[f.file_path]
            val = cls.validate_finding_context(f, surrounding)
            validated.append(val)
        return validated
