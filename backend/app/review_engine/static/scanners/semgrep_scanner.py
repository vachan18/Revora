"""Semgrep Multi-Language Semantic Rule Scanner."""

import re
import uuid
from typing import List, Optional, Set, Tuple
from app.review_engine.schemas import EngineFinding, FindingStatus, ReviewCategory, SecurityCategory, Severity, ValidationStatus
from app.review_engine.static.base import BaseStaticScanner, ScannerTool, ScanTarget
from app.review_engine.static.rules.semgrep_rules import SEMGREP_RULES
from app.review_engine.static.sandbox import SafeSandbox

# Multi-language semantic rules
SEMGREP_PATTERNS: List[Tuple[str, str, Set[str]]] = [
    # (Regex pattern, Rule ID, Allowed Extensions)
    (
        r"(?:requests\.(?:get|post|put)|fetch|axios\.(?:get|post))\s*\(\s*(?:url|target_url|req\.params|req\.query|request\.args)",
        "semgrep.python.ssrf",
        {".py", ".js", ".ts", ".tsx"},
    ),
    (
        r"AES\.new\([^,]+,\s*(?:AES\.)?MODE_ECB",
        "semgrep.crypto.ecb-mode",
        {".py"},
    ),
    (
        r"jwt\.decode\([^,]+,[^,]+,\s*(?:algorithms\s*=\s*\[['\"]none['\"]\]|verify\s*=\s*False)",
        "semgrep.auth.jwt-none-alg",
        {".py", ".js", ".ts"},
    ),
    (
        r"jwt\.(?:encode|sign)\([^,]+,\s*['\"][a-zA-Z0-9_\-]{4,32}['\"]",
        "semgrep.auth.hardcoded-jwt-secret",
        {".py", ".js", ".ts"},
    ),
    (
        r"(?:CORSMiddleware|cors)\s*\(.*allow_origins\s*=\s*\[['\"]\*['\"]\].*allow_credentials\s*=\s*True",
        "semgrep.config.cors-wildcard-with-credentials",
        {".py", ".js", ".ts"},
    ),
    (
        r"(?:logger|logging|console)\.(?:info|debug|warn|error)\s*\([^)]*(?:password|passwd|credit_card|secret_key|api_key)",
        "semgrep.sensitive-data.logger-exposure",
        {".py", ".js", ".ts", ".tsx"},
    ),
]


class SemgrepScanner(BaseStaticScanner):
    """Semgrep Semantic Pattern & Rule Scanner."""

    tool = ScannerTool.SEMGREP
    name = "Semgrep Semantic Rule Scanner"
    supported_languages: Set[str] = {"python", "javascript", "typescript", "json", "yaml"}
    supported_extensions: Set[str] = {".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".yaml", ".yml"}

    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        findings: List[EngineFinding] = []
        if not target.content:
            return findings

        SafeSandbox.validate_content_limits(target.content, target.file_path)
        source_lines = target.content.splitlines()
        ext = "." + target.file_path.split(".")[-1].lower() if "." in target.file_path else ""

        for idx, line in enumerate(source_lines, start=1):
            line_str = line.strip()
            if line_str.startswith("#") or line_str.startswith("//"):
                continue

            for pat, rule_id, allowed_exts in SEMGREP_PATTERNS:
                if ext in allowed_exts and re.search(pat, line, re.IGNORECASE):
                    rule = SEMGREP_RULES.get(rule_id)
                    if not rule:
                        continue

                    finding = EngineFinding(
                        finding_id=f"semgrep-{uuid.uuid4().hex[:8]}",
                        category=rule["category"],
                        security_category=rule.get("security_category", SecurityCategory.INJECTION),
                        severity=rule["severity"],
                        file_path=target.file_path,
                        line_start=idx,
                        line_end=idx,
                        title=rule["title"],
                        description=rule["description"],
                        technical_evidence=line.strip(),
                        potential_impact=rule["potential_impact"],
                        suggested_remediation=rule["suggested_remediation"],
                        confidence_score=0.90,
                        validation_status=ValidationStatus.VALIDATED,
                        remediation_snippet=rule["suggested_remediation"],
                        source="semgrep",
                        rule_id=rule_id,
                        cwe_id=rule.get("cwe_id"),
                        owasp_category=rule.get("owasp_category"),
                        finding_status=FindingStatus.OPEN,
                    )
                    findings.append(finding)

        if target.changed_lines and not target.is_full_file:
            changed_set = set(target.changed_lines)
            return [f for f in findings if any(line in changed_set for line in range(f.line_start, f.line_end + 1))]

        return findings

