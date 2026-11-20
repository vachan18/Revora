"""Dedicated Secret Detection & Entropy Analysis Scanner."""

import re
import uuid
from typing import List, Optional, Set

from app.review_engine.schemas import (
    EngineFinding,
    FindingStatus,
    ReviewCategory,
    SecurityCategory,
    Severity,
    ValidationStatus,
)
from app.review_engine.static.base import BaseStaticScanner, ScannerTool, ScanTarget
from app.review_engine.static.rules.secret_rules import SECRET_PATTERNS, calculate_shannon_entropy
from app.review_engine.static.sandbox import SafeSandbox


class SecretScanner(BaseStaticScanner):
    """High-entropy and pattern-based secret leak detection scanner."""

    tool = ScannerTool.SECRETS
    name = "Secret Detection Scanner"
    # All source and config files
    supported_languages: Set[str] = {"all"}
    supported_extensions: Set[str] = {
        ".py", ".js", ".jsx", ".ts", ".tsx", ".env", ".yaml", ".yml",
        ".json", ".conf", ".ini", ".toml", ".sh", ".bash", ".txt"
    }

    def can_scan(self, file_path: str, language: Optional[str] = None) -> bool:
        if not file_path:
            return False
        # Secret scanner examines all text files
        lower = file_path.lower()
        if lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".lock", ".pyc")):  # noqa: SIM103
            return False
        return True

    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        findings: List[EngineFinding] = []
        if not target.content:
            return findings

        SafeSandbox.validate_content_limits(target.content, target.file_path)
        source_lines = target.content.splitlines()

        for idx, line in enumerate(source_lines, start=1):
            line_str = line.strip()
            if not line_str:
                continue

            # 1. Pattern-based secret checks
            for rule_id, pattern, title, severity, cwe_id, owasp, desc, remediation in SECRET_PATTERNS:
                match = re.search(pattern, line)
                if match:
                    finding = EngineFinding(
                        finding_id=f"secret-{uuid.uuid4().hex[:8]}",
                        category=ReviewCategory.SECURITY,
                        security_category=SecurityCategory.SENSITIVE_DATA,
                        severity=severity,
                        file_path=target.file_path,
                        line_start=idx,
                        line_end=idx,
                        title=title,
                        description=desc,
                        technical_evidence=line.strip(),
                        potential_impact="Exposure of secret enables unauthorized access, privilege escalation, or resource abuse.",
                        suggested_remediation=remediation,
                        confidence_score=0.98,
                        validation_status=ValidationStatus.VALIDATED,
                        remediation_snippet=remediation,
                        source="secret_scanner",
                        rule_id=rule_id,
                        cwe_id=cwe_id,
                        owasp_category=owasp,
                        finding_status=FindingStatus.OPEN,
                    )
                    findings.append(finding)

            # 2. High-entropy API key assignment check
            entropy_match = re.search(r"(?:api_key|secret_key|private_key|auth_token)\s*=\s*['\"]([A-Za-z0-9_\-]{32,})['\"]", line, re.I)
            if entropy_match:
                token_val = entropy_match.group(1)
                entropy = calculate_shannon_entropy(token_val)
                if entropy > 4.2:  # High randomness threshold
                    finding = EngineFinding(
                        finding_id=f"secret-{uuid.uuid4().hex[:8]}",
                        category=ReviewCategory.SECURITY,
                        security_category=SecurityCategory.SENSITIVE_DATA,
                        severity=Severity.HIGH,
                        file_path=target.file_path,
                        line_start=idx,
                        line_end=idx,
                        title="High-Entropy API Key or Secret Assigned",
                        description=f"A string with high Shannon entropy ({entropy:.2f} bits/symbol) was found assigned to a secret variable.",
                        technical_evidence=line.strip(),
                        potential_impact="Exposure of cryptographic key or API token to repository collaborators and viewers.",
                        suggested_remediation="Extract token into environment variables or secrets store.",
                        confidence_score=0.88,
                        validation_status=ValidationStatus.VALIDATED,
                        source="secret_scanner",
                        rule_id="REV-SEC-HIGH-ENTROPY",
                        cwe_id="CWE-798",
                        owasp_category="A07:2021 — Identification and Authentication Failures",
                        finding_status=FindingStatus.OPEN,
                    )
                    findings.append(finding)

        if target.changed_lines and not target.is_full_file:
            changed_set = set(target.changed_lines)
            return [f for f in findings if any(line in changed_set for line in range(f.line_start, f.line_end + 1))]

        return findings

