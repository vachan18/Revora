"""ESLint JavaScript & TypeScript Security and Quality Scanner."""

import json
import os
import re
import uuid
from typing import List, Optional, Set
from app.core.logging import logger
from app.review_engine.schemas import EngineFinding, FindingStatus, ReviewCategory, SecurityCategory, Severity, ValidationStatus
from app.review_engine.static.base import BaseStaticScanner, ScannerTool, ScanTarget
from app.review_engine.static.rules.eslint_rules import ESLINT_RULES
from app.review_engine.static.sandbox import SafeSandbox


JS_PATTERNS = [
    # (Regex pattern, Rule ID)
    (r"dangerouslySetInnerHTML\s*=", "react/no-danger"),
    (r"\.(?:innerHTML|outerHTML)\s*=", "dom-xss-inner-html"),
    (r"\bdocument\.write(?:ln)?\s*\(", "dom-xss-inner-html"),
    (r"\beval\s*\(", "no-eval"),
    (r"new\s+Function\s*\(", "no-implied-eval"),
    (r"(?:setTimeout|setInterval)\s*\(\s*['\"][^'\"]+['\"]", "no-implied-eval"),
    (r"__proto__\s*\[|\.__proto__\s*=", "prototype-pollution"),
    (r"new\s+RegExp\s*\([^)]*[\+\$]", "security/detect-non-literal-regexp"),
    (r"(?:signature|token|secret|hmac)\s*===\s*(?:expected|target|auth|user)", "security/detect-timing-attacks"),
    (r"localStorage\.setItem\s*\(\s*['\"](?:token|jwt|auth|secret|password)['\"]", "insecure-storage"),
]


class ESLintScanner(BaseStaticScanner):
    """ESLint JavaScript/TypeScript Security & Code Quality Scanner."""

    tool = ScannerTool.ESLINT
    name = "ESLint JS/TS Security Scanner"
    supported_languages: Set[str] = {"javascript", "typescript", "jsx", "tsx"}
    supported_extensions: Set[str] = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}

    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        findings: List[EngineFinding] = []
        if not target.content:
            return findings

        SafeSandbox.validate_content_limits(target.content, target.file_path)
        source_lines = target.content.splitlines()

        # 1. High-fidelity pattern analysis for JS/TS security issues
        for idx, line in enumerate(source_lines, start=1):
            line_str = line.strip()
            # Skip pure comments
            if line_str.startswith("//") or line_str.startswith("/*") or line_str.startswith("*"):
                continue

            for pat, rule_id in JS_PATTERNS:
                if re.search(pat, line):
                    rule = ESLINT_RULES.get(rule_id)
                    if not rule:
                        continue

                    finding = EngineFinding(
                        finding_id=f"eslint-{uuid.uuid4().hex[:8]}",
                        category=rule["category"],
                        security_category=rule.get("security_category", SecurityCategory.CROSS_SITE_SCRIPTING),
                        severity=rule["severity"],
                        file_path=target.file_path,
                        line_start=idx,
                        line_end=idx,
                        title=rule["title"],
                        description=rule["description"],
                        technical_evidence=line.strip(),
                        potential_impact=rule["potential_impact"],
                        suggested_remediation=rule["suggested_remediation"],
                        confidence_score=0.92,
                        validation_status=ValidationStatus.VALIDATED,
                        remediation_snippet=rule["suggested_remediation"],
                        source="eslint",
                        rule_id=rule_id,
                        cwe_id=rule.get("cwe_id"),
                        owasp_category=rule.get("owasp_category"),
                        finding_status=FindingStatus.OPEN,
                    )
                    findings.append(finding)

        # Filter by changed lines if hunk scanning
        if target.changed_lines and not target.is_full_file:
            changed_set = set(target.changed_lines)
            return [f for f in findings if any(line in changed_set for line in range(f.line_start, f.line_end + 1))]

        return findings

