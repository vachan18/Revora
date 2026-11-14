"""Comprehensive Automated Test Suite for REVORA Phase 5 Static Analysis & Security Intelligence."""

import os
import pytest
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.schemas import FindingStatus, ReviewCategory, SecurityCategory, Severity, ValidationStatus
from app.review_engine.static.base import ScanTarget
from app.review_engine.static.context_validator import ContextValidator
from app.review_engine.static.manager import StaticAnalysisManager
from app.review_engine.static.sandbox import SafeSandbox, SandboxSecurityViolation
from app.review_engine.static.scanners.bandit_scanner import BanditScanner
from app.review_engine.static.scanners.dependency_scanner import DependencyScanner
from app.review_engine.static.scanners.eslint_scanner import ESLintScanner
from app.review_engine.static.scanners.ruff_scanner import RuffScanner
from app.review_engine.static.scanners.secret_scanner import SecretScanner
from app.review_engine.static.scanners.semgrep_scanner import SemgrepScanner
from app.review_engine.validator import FindingValidator


FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures", "security")


def load_fixture(filename: str) -> str:
    path = os.path.join(FIXTURES_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


@pytest.mark.asyncio
async def test_bandit_scanner_detects_python_vulnerabilities():
    """Verify Bandit scanner detects command injection, SQLi, weak crypto, and dangerous APIs."""
    content = load_fixture("python_vulns.py")
    scanner = BanditScanner()
    target = ScanTarget(
        file_path="src/vulnerable_service.py",
        language="python",
        content=content,
        is_full_file=True,
    )

    findings = await scanner.scan_target(target)
    assert len(findings) >= 5

    rule_ids = {f.rule_id for f in findings}
    assert "B602" in rule_ids  # Command injection (shell=True)
    assert "B608" in rule_ids  # SQL injection
    assert "B303" in rule_ids  # MD5 weak hash
    assert "B301" in rule_ids  # Pickle deserialization
    assert "B307" in rule_ids  # eval()

    # Check normalization
    b602 = next(f for f in findings if f.rule_id == "B602")
    assert b602.severity == Severity.CRITICAL
    assert b602.cwe_id == "CWE-78"
    assert b602.source == "bandit"
    assert "subprocess.Popen" in b602.technical_evidence


@pytest.mark.asyncio
async def test_ruff_scanner_detects_quality_and_bandit_rules():
    """Verify Ruff scanner detects mutable defaults and bare except statements."""
    content = load_fixture("python_vulns.py")
    scanner = RuffScanner()
    target = ScanTarget(
        file_path="app/tasks.py",
        language="python",
        content=content,
        is_full_file=True,
    )

    findings = await scanner.scan_target(target)
    rule_ids = {f.rule_id for f in findings}
    assert "B006" in rule_ids or "E722" in rule_ids

    if "B006" in rule_ids:
        b006 = next(f for f in findings if f.rule_id == "B006")
        assert b006.category == ReviewCategory.CODE_QUALITY
        assert b006.source == "ruff"


@pytest.mark.asyncio
async def test_eslint_scanner_detects_js_ts_vulnerabilities():
    """Verify ESLint scanner detects dangerouslySetInnerHTML, innerHTML DOM XSS, eval, and prototype pollution."""
    content = load_fixture("javascript_vulns.tsx")
    scanner = ESLintScanner()
    target = ScanTarget(
        file_path="src/components/InsecureComponent.tsx",
        language="typescript",
        content=content,
        is_full_file=True,
    )

    findings = await scanner.scan_target(target)
    assert len(findings) >= 3

    rule_ids = {f.rule_id for f in findings}
    assert "react/no-danger" in rule_ids
    assert "dom-xss-inner-html" in rule_ids
    assert "no-eval" in rule_ids

    xss = next(f for f in findings if f.rule_id == "react/no-danger")
    assert xss.severity == Severity.HIGH
    assert xss.cwe_id == "CWE-79"
    assert xss.security_category == SecurityCategory.CROSS_SITE_SCRIPTING
    assert xss.source == "eslint"


@pytest.mark.asyncio
async def test_semgrep_scanner_detects_semantic_vulnerabilities():
    """Verify Semgrep scanner detects SSRF, ECB cipher mode, and CORS issues."""
    python_code = """
import requests
from Crypto.Cipher import AES

def fetch_data(target_url):
    return requests.get(target_url)

def encrypt(key, data):
    cipher = AES.new(key, AES.MODE_ECB)
    return cipher.encrypt(data)
"""
    scanner = SemgrepScanner()
    target = ScanTarget(
        file_path="app/crypto_service.py",
        language="python",
        content=python_code,
        is_full_file=True,
    )

    findings = await scanner.scan_target(target)
    rule_ids = {f.rule_id for f in findings}
    assert "semgrep.python.ssrf" in rule_ids
    assert "semgrep.crypto.ecb-mode" in rule_ids

    ecb = next(f for f in findings if f.rule_id == "semgrep.crypto.ecb-mode")
    assert ecb.cwe_id == "CWE-327"
    assert ecb.source == "semgrep"


@pytest.mark.asyncio
async def test_secret_scanner_detects_keys_and_tokens():
    """Verify Secret scanner identifies AWS keys, GitHub tokens, and Stripe keys."""
    content = load_fixture("python_vulns.py")
    scanner = SecretScanner()
    target = ScanTarget(
        file_path="config/keys.py",
        language="python",
        content=content,
        is_full_file=True,
    )

    findings = await scanner.scan_target(target)
    rule_ids = {f.rule_id for f in findings}
    assert "REV-SEC-AWS-KEY" in rule_ids
    assert "REV-SEC-GITHUB-TOKEN" in rule_ids

    aws_f = next(f for f in findings if f.rule_id == "REV-SEC-AWS-KEY")
    assert aws_f.severity == Severity.CRITICAL
    assert aws_f.cwe_id == "CWE-798"
    assert aws_f.confidence_score >= 0.95


@pytest.mark.asyncio
async def test_dependency_scanner_detects_vulnerable_packages():
    """Verify Dependency scanner flags vulnerable Django, PyYAML, Requests, and Lodash."""
    # Test requirements.txt
    req_content = load_fixture("requirements.txt")
    dep_scanner = DependencyScanner()
    target_req = ScanTarget(
        file_path="requirements.txt",
        content=req_content,
        is_full_file=True,
    )
    req_findings = await dep_scanner.scan_target(target_req)
    req_cves = {f.rule_id for f in req_findings}
    assert "CVE-2024-24680" in req_cves  # Django
    assert "CVE-2020-14343" in req_cves  # PyYAML

    # Test package.json
    pkg_content = load_fixture("package.json")
    target_pkg = ScanTarget(
        file_path="package.json",
        content=pkg_content,
        is_full_file=True,
    )
    pkg_findings = await dep_scanner.scan_target(target_pkg)
    pkg_cves = {f.rule_id for f in pkg_findings}
    assert "CVE-2021-23337" in pkg_cves  # Lodash
    assert "REV-DEP-UNPINNED" in pkg_cves  # Wildcard dependency


@pytest.mark.asyncio
async def test_context_validator_dismisses_false_positives():
    """Verify ContextValidator dismisses comments, sanitized code, and dummy placeholders."""
    safe_content = load_fixture("safe_context.py")
    manager = StaticAnalysisManager()

    diff_text = f"""--- a/backend/tests/fixtures/security/safe_context.py
+++ b/backend/tests/fixtures/security/safe_context.py
@@ -1,15 +1,15 @@
+{safe_content}
"""
    parsed = DiffParser.parse_diff(diff_text)
    findings = await manager.scan_diff(parsed)

    # Check placeholder dismissal
    dummy_findings = [f for f in findings if "AKIAIOSFODNN7EXAMPLE" in f.technical_evidence]
    for df in dummy_findings:
        assert df.finding_status == FindingStatus.DISMISSED_FALSE_POSITIVE
        assert df.is_false_positive is True

    # Check test fixture severity reduction
    for f in findings:
        if "test" in f.file_path.lower():
            assert f.context_details and f.context_details.get("in_test_fixture") is True


def test_safe_sandbox_environment_and_limits():
    """Verify SafeSandbox strips sensitive secrets and enforces resource bounds."""
    # 1. Environment scrubbing
    os.environ["REVORA_DATABASE_URL"] = "postgres://supersecret:pass@localhost/db"
    os.environ["GITHUB_APP_PRIVATE_KEY"] = "-----BEGIN RSA PRIVATE KEY-----"
    os.environ["CUSTOM_SAFE_PATH"] = "C:\\Windows"

    clean_env = SafeSandbox.get_sanitized_environment()
    assert "REVORA_DATABASE_URL" not in clean_env
    assert "GITHUB_APP_PRIVATE_KEY" not in clean_env

    # 2. File size limit enforcement
    huge_content = "A" * (1024 * 1024 + 50)
    with pytest.raises(SandboxSecurityViolation):
        SafeSandbox.validate_content_limits(huge_content, "huge_file.py")


@pytest.mark.asyncio
async def test_combining_static_and_ai_findings_without_duplication():
    """Verify that static analysis and AI findings on the same line are unified and deduplicated."""
    diff_text = """--- a/src/auth.py
+++ b/src/auth.py
@@ -10,3 +10,4 @@
 def authenticate(user_token):
+    return subprocess.Popen(user_token, shell=True)
"""
    parsed = DiffParser.parse_diff(diff_text)
    manager = StaticAnalysisManager()
    static_findings = await manager.scan_diff(parsed)

    assert len(static_findings) >= 1
    static_finding = static_findings[0]

    # Simulate AI finding on same line
    from app.review_engine.schemas import EngineFinding
    ai_finding = EngineFinding(
        finding_id="ai-sec-1234",
        category=ReviewCategory.SECURITY,
        security_category=SecurityCategory.INJECTION,
        severity=Severity.CRITICAL,
        file_path="src/auth.py",
        line_start=11,
        line_end=11,
        title="Subprocess execution vulnerability",
        description="AI analysis detected that user_token is passed directly to system shell.",
        technical_evidence="subprocess.Popen(user_token, shell=True)",
        potential_impact="Remote code execution on host server.",
        suggested_remediation="Refactor to subprocess.run([cmd, user_token], shell=False)",
        confidence_score=0.90,
        validation_status=ValidationStatus.VALIDATED,
        remediation_snippet="subprocess.run(['cmd', user_token], shell=False)",
        source="ai_security_agent",
    )

    combined = [static_finding, ai_finding]
    deduped = FindingValidator.deduplicate_findings(combined)

    # Exactly one combined finding should remain
    assert len(deduped) == 1
    final = deduped[0]
    assert "bandit" in final.source or "static" in final.source
    assert "ai_security_agent" in final.source
    assert final.confidence_score >= 0.95
    assert final.finding_status == FindingStatus.CONFIRMED


@pytest.mark.asyncio
async def test_complete_review_pipeline_with_static_security():
    """Verify end-to-end 12-stage ReviewPipeline executes static analysis and AI reviews seamlessly."""
    diff_text = """--- a/backend/app/db.py
+++ b/backend/app/db.py
@@ -20,4 +20,4 @@
 def run_query(user_name):
-    pass
+    cursor.execute(f"SELECT * FROM accounts WHERE name = '{user_name}'")
"""
    provider = MockAIProvider()
    pipeline = ReviewPipeline(provider=provider)
    result = await pipeline.run(
        diff_text=diff_text,
        commit_sha="a1b2c3d4",
    )

    assert result is not None
    assert len(result.findings) >= 1
    assert result.summary.conclusion == "changes_requested"
    assert any("bandit" in f.source or "static" in f.source for f in result.findings)