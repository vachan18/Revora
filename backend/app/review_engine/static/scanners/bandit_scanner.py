"""Bandit Python AST Security Scanner."""

import ast
import json
import os
import re
import uuid
from typing import List, Optional, Set
from app.core.logging import logger
from app.review_engine.schemas import EngineFinding, FindingStatus, ReviewCategory, SecurityCategory, Severity, ValidationStatus
from app.review_engine.static.base import BaseStaticScanner, ScannerTool, ScanTarget
from app.review_engine.static.rules.bandit_rules import BANDIT_RULES
from app.review_engine.static.sandbox import SafeSandbox


class BanditASTVisitor(ast.NodeVisitor):
    """AST Visitor detecting Bandit security patterns in Python code without code execution."""

    def __init__(self, file_path: str, source_lines: List[str]):
        self.file_path = file_path
        self.source_lines = source_lines
        self.findings: List[EngineFinding] = []

    def visit_Call(self, node: ast.Call):
        func_name = self._get_func_name(node.func)

        # B602: Subprocess with shell=True
        if func_name in {"subprocess.Popen", "subprocess.run", "subprocess.call", "subprocess.check_output"}:
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    self._add_finding("B602", node.lineno, node.end_lineno or node.lineno)

        # B602: os.system / os.popen
        if func_name in {"os.system", "os.popen"}:
            self._add_finding("B602", node.lineno, node.end_lineno or node.lineno)

        # B301: pickle.loads / pickle.load
        if func_name in {"pickle.loads", "pickle.load", "_pickle.loads", "_pickle.load"}:
            self._add_finding("B301", node.lineno, node.end_lineno or node.lineno)

        # B506: yaml.load without SafeLoader
        if func_name == "yaml.load":
            has_safe = False
            for kw in node.keywords:
                if kw.arg == "Loader":
                    val_name = self._get_func_name(kw.value)
                    if "SafeLoader" in val_name:
                        has_safe = True
            if not has_safe:
                self._add_finding("B506", node.lineno, node.end_lineno or node.lineno)

        # B307: eval / exec
        if func_name in {"eval", "exec"}:
            self._add_finding("B307", node.lineno, node.end_lineno or node.lineno)

        # B303: hashlib.md5
        if func_name == "hashlib.md5":
            self._add_finding("B303", node.lineno, node.end_lineno or node.lineno)

        # B324: hashlib.sha1
        if func_name == "hashlib.sha1":
            self._add_finding("B324", node.lineno, node.end_lineno or node.lineno)

        # B311: random used for tokens/keys
        if func_name in {"random.random", "random.choice", "random.randint", "random.randrange"}:
            line_txt = self._get_line_text(node.lineno)
            if re.search(r"(?:token|secret|password|key|salt|auth|nonce|session)", line_txt, re.I):
                self._add_finding("B311", node.lineno, node.end_lineno or node.lineno)

        # B501: requests with verify=False
        if func_name in {"requests.get", "requests.post", "requests.put", "requests.delete", "httpx.get", "httpx.post"}:
            for kw in node.keywords:
                if kw.arg == "verify" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
                    self._add_finding("B501", node.lineno, node.end_lineno or node.lineno)

        # B201: app.run with debug=True
        if func_name.endswith(".run"):
            for kw in node.keywords:
                if kw.arg == "debug" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    self._add_finding("B201", node.lineno, node.end_lineno or node.lineno)

        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign):
        # B105: Hardcoded password string
        for target in node.targets:
            target_name = ""
            if isinstance(target, ast.Name):
                target_name = target.id
            elif isinstance(target, ast.Attribute):
                target_name = target.attr

            if re.search(r"(?:password|passwd|pwd|secret_key|api_secret)\b", target_name, re.I):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    val = node.value.value
                    if len(val) >= 4 and not val.startswith(("${", "{", "%")):
                        self._add_finding("B105", node.lineno, node.end_lineno or node.lineno)

        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert):
        # B101: Assert in non-test files
        if not ("test" in self.file_path.lower()):
            self._add_finding("B101", node.lineno, node.end_lineno or node.lineno)
        self.generic_visit(node)

    def _get_func_name(self, node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            val = self._get_func_name(node.value)
            return f"{val}.{node.attr}" if val else node.attr
        return ""

    def _get_line_text(self, lineno: int) -> str:
        if 1 <= lineno <= len(self.source_lines):
            return self.source_lines[lineno - 1]
        return ""

    def _add_finding(self, rule_id: str, line_start: int, line_end: int):
        rule = BANDIT_RULES.get(rule_id)
        if not rule:
            return

        evidence = self._get_line_text(line_start).strip()
        finding = EngineFinding(
            finding_id=f"bandit-{uuid.uuid4().hex[:8]}",
            category=rule["category"],
            security_category=rule.get("security_category", SecurityCategory.INJECTION),
            severity=rule["severity"],
            file_path=self.file_path,
            line_start=line_start,
            line_end=line_end,
            title=rule["title"],
            description=rule["description"],
            technical_evidence=evidence or f"Bandit {rule_id} triggered at line {line_start}",
            potential_impact=rule["potential_impact"],
            suggested_remediation=rule["suggested_remediation"],
            confidence_score=0.90,
            validation_status=ValidationStatus.VALIDATED,
            remediation_snippet=rule["suggested_remediation"],
            source="bandit",
            rule_id=rule_id,
            cwe_id=rule.get("cwe_id"),
            owasp_category=rule.get("owasp_category"),
            finding_status=FindingStatus.OPEN,
        )
        self.findings.append(finding)


class BanditScanner(BaseStaticScanner):
    """Bandit Scanner with AST analysis engine and fallback regex pattern scanner."""

    tool = ScannerTool.BANDIT
    name = "Bandit Python Security Scanner"
    supported_languages: Set[str] = {"python"}
    supported_extensions: Set[str] = {".py"}

    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        findings: List[EngineFinding] = []
        if not target.content:
            return findings

        # Check resource limits
        SafeSandbox.validate_content_limits(target.content, target.file_path)

        source_lines = target.content.splitlines()

        # 1. Pure AST Scan (Zero Arbitrary Code Execution)
        try:
            tree = ast.parse(target.content, filename=target.file_path)
            visitor = BanditASTVisitor(target.file_path, source_lines)
            visitor.visit(tree)
            findings.extend(visitor.findings)
        except SyntaxError:
            # Code snippet might be an incomplete diff hunk; scan with line-by-line fallback
            findings.extend(self._scan_hunk_lines(target.file_path, source_lines, target.changed_lines))

        # Check for SQL formatting (B608) via pattern inspection
        self._check_sql_injection(target.file_path, source_lines, findings)

        # Filter by changed lines if hunk scanning
        if target.changed_lines and not target.is_full_file:
            changed_set = set(target.changed_lines)
            filtered = []
            for f in findings:
                if any(line in changed_set for line in range(f.line_start, f.line_end + 1)):
                    filtered.append(f)
            return filtered

        return findings

    def _check_sql_injection(self, file_path: str, lines: List[str], findings: List[EngineFinding]):
        """Detect B608 SQL Injection in string concatenations, modulo formatting, and f-strings."""
        sql_pattern = re.compile(
            r"(?:SELECT|INSERT|UPDATE|DELETE)\s+.*(?:\%s['\"]?\s*\%|['\"]\s*\%\s*[a-zA-Z0-9_]+|\+\s*[a-zA-Z0-9_]+|\{[a-zA-Z0-9_]+\})",
            re.IGNORECASE,
        )
        for idx, line in enumerate(lines, start=1):
            if sql_pattern.search(line):
                # Avoid duplicates if already found
                if any(f.line_start == idx and f.rule_id == "B608" for f in findings):
                    continue
                rule = BANDIT_RULES["B608"]
                finding = EngineFinding(
                    finding_id=f"bandit-{uuid.uuid4().hex[:8]}",
                    category=rule["category"],
                    security_category=rule["security_category"],
                    severity=rule["severity"],
                    file_path=file_path,
                    line_start=idx,
                    line_end=idx,
                    title=rule["title"],
                    description=rule["description"],
                    technical_evidence=line.strip(),
                    potential_impact=rule["potential_impact"],
                    suggested_remediation=rule["suggested_remediation"],
                    confidence_score=0.95,
                    validation_status=ValidationStatus.VALIDATED,
                    remediation_snippet=rule["suggested_remediation"],
                    source="bandit",
                    rule_id="B608",
                    cwe_id=rule.get("cwe_id"),
                    owasp_category=rule.get("owasp_category"),
                    finding_status=FindingStatus.OPEN,
                )
                findings.append(finding)

    def _scan_hunk_lines(self, file_path: str, lines: List[str], changed_lines: List[int]) -> List[EngineFinding]:
        """Line-by-line fallback when diff snippet has syntax fragmentation."""
        fallback_findings = []
        checks = [
            (r"(?:eval|exec)\s*\(", "B307"),
            (r"(?:pickle\.(?:loads|load))\s*\(", "B301"),
            (r"yaml\.load\s*\([^)]*Loader\s*=\s*(?:yaml\.)?Loader", "B506"),
            (r"subprocess\.(?:Popen|run|call)\s*\([^)]*shell\s*=\s*True", "B602"),
            (r"hashlib\.md5\s*\(", "B303"),
            (r"hashlib\.sha1\s*\(", "B324"),
            (r"requests\.[a-z]+\s*\([^)]*verify\s*=\s*False", "B501"),
        ]

        for idx, line in enumerate(lines, start=1):
            for pat, rule_id in checks:
                if re.search(pat, line):
                    rule = BANDIT_RULES.get(rule_id)
                    if rule:
                        f = EngineFinding(
                            finding_id=f"bandit-{uuid.uuid4().hex[:8]}",
                            category=rule["category"],
                            security_category=rule.get("security_category", SecurityCategory.INJECTION),
                            severity=rule["severity"],
                            file_path=file_path,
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
                            source="bandit",
                            rule_id=rule_id,
                            cwe_id=rule.get("cwe_id"),
                            owasp_category=rule.get("owasp_category"),
                            finding_status=FindingStatus.OPEN,
                        )
                        fallback_findings.append(f)
        return fallback_findings
