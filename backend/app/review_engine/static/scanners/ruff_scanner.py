"""Ruff Python Linter, Flake8-Bandit, and Code Quality Scanner."""

import ast
import json
import os
import re
import uuid
from typing import List, Set

from app.core.logging import logger
from app.review_engine.schemas import (
    EngineFinding,
    FindingStatus,
    ReviewCategory,
    SecurityCategory,
    Severity,
    ValidationStatus,
)
from app.review_engine.static.base import BaseStaticScanner, ScannerTool, ScanTarget
from app.review_engine.static.rules.ruff_rules import RUFF_RULES
from app.review_engine.static.sandbox import SafeSandbox


class RuffASTVisitor(ast.NodeVisitor):
    """AST Visitor detecting Ruff / Flake8 quality and bandit violations."""

    def __init__(self, file_path: str, source_lines: List[str]):
        self.file_path = file_path
        self.source_lines = source_lines
        self.findings: List[EngineFinding] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        # B006: Mutable default argument
        for default in node.args.defaults + node.args.kw_defaults:
            if default is None:
                continue
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self._add_finding("B006", default.lineno, default.end_lineno or default.lineno)

            # B008: Function call in default argument
            if isinstance(default, ast.Call):
                self._add_finding("B008", default.lineno, default.end_lineno or default.lineno)

        self.generic_visit(node)

    def visit_Try(self, node: ast.Try):
        # E722: Bare except:
        for handler in node.handlers:
            if handler.type is None:
                self._add_finding("E722", handler.lineno, handler.end_lineno or handler.lineno)

        self.generic_visit(node)

    def _get_line_text(self, lineno: int) -> str:
        if 1 <= lineno <= len(self.source_lines):
            return self.source_lines[lineno - 1]
        return ""

    def _add_finding(self, rule_id: str, line_start: int, line_end: int):
        rule = RUFF_RULES.get(rule_id)
        if not rule:
            return

        evidence = self._get_line_text(line_start).strip()
        finding = EngineFinding(
            finding_id=f"ruff-{uuid.uuid4().hex[:8]}",
            category=rule["category"],
            security_category=rule.get("security_category", SecurityCategory.CODE_QUALITY),
            severity=rule["severity"],
            file_path=self.file_path,
            line_start=line_start,
            line_end=line_end,
            title=rule["title"],
            description=rule["description"],
            technical_evidence=evidence or f"Ruff rule {rule_id} at line {line_start}",
            potential_impact=rule["potential_impact"],
            suggested_remediation=rule["suggested_remediation"],
            confidence_score=0.92,
            validation_status=ValidationStatus.VALIDATED,
            remediation_snippet=rule["suggested_remediation"],
            source="ruff",
            rule_id=rule_id,
            cwe_id=rule.get("cwe_id"),
            owasp_category=rule.get("owasp_category"),
            finding_status=FindingStatus.OPEN,
        )
        self.findings.append(finding)


def ruff_workspace_file_name(file_path: str) -> str:
    """Workspace file name for a scan target: fixed stem, only a vetted Python suffix is kept."""
    suffix = os.path.splitext(file_path)[1].lower()
    return "target" + (suffix if suffix in {".py", ".pyi"} else ".py")


def ruff_command(temp_file: str) -> List[str]:
    """ruff invocation that ignores every config file (repo or host) and never writes a cache."""
    return ["ruff", "check", "--isolated", "--no-cache", "--output-format", "json", "--", temp_file]


class RuffScanner(BaseStaticScanner):
    """Ruff Scanner utilizing native binary execution with AST visitor fallback."""

    tool = ScannerTool.RUFF
    name = "Ruff Python Linter & Quality Scanner"
    supported_languages: Set[str] = {"python"}
    supported_extensions: Set[str] = {".py"}

    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        findings: List[EngineFinding] = []
        if not target.content:
            return findings

        SafeSandbox.validate_content_limits(target.content, target.file_path)
        source_lines = target.content.splitlines()

        # 1. Attempt CLI scan via isolated sandbox if ruff is in PATH
        cli_findings = await self._run_ruff_cli(target)
        if cli_findings:
            findings.extend(cli_findings)
        else:
            # 2. Fallback to Ruff AST Visitor
            try:
                tree = ast.parse(target.content, filename=target.file_path)
                visitor = RuffASTVisitor(target.file_path, source_lines)
                visitor.visit(tree)
                findings.extend(visitor.findings)
            except SyntaxError:
                # Fallback to line scans for bare except and mutable defaults
                self._scan_lines_fallback(target.file_path, source_lines, findings)

        # Filter by changed lines if hunk scanning
        if target.changed_lines and not target.is_full_file:
            changed_set = set(target.changed_lines)
            return [f for f in findings if any(line in changed_set for line in range(f.line_start, f.line_end + 1))]

        return findings

    async def _run_ruff_cli(self, target: ScanTarget) -> List[EngineFinding]:
        """Execute ruff binary in isolated sandbox workspace."""
        findings = []
        try:
            async with SafeSandbox.isolated_workspace() as ws_dir:
                # Fixed name: the PR path never influences where we write (Issue #226).
                temp_file = os.path.join(ws_dir, ruff_workspace_file_name(target.file_path))
                with open(temp_file, "w", encoding="utf-8") as f:  # noqa: ASYNC230
                    f.write(target.content)

                code, stdout, stderr = await SafeSandbox.execute_scanner_command(
                    ruff_command(temp_file),
                    cwd=ws_dir,
                    timeout=5.0,
                )

                if stdout and stdout.strip().startswith("["):
                    items = json.loads(stdout)
                    for item in items:
                        code_id = item.get("code")
                        rule = RUFF_RULES.get(code_id)
                        title = rule["title"] if rule else f"Ruff Check: {code_id} - {item.get('message', '')}"
                        cat = rule["category"] if rule else ReviewCategory.CODE_QUALITY
                        sec_cat = rule.get("security_category", SecurityCategory.CODE_QUALITY) if rule else SecurityCategory.CODE_QUALITY
                        if rule:
                            sev = rule["severity"]
                        elif code_id and code_id.startswith(("I", "D", "W", "Q", "COM", "ANN", "ERA")):
                            sev = Severity.INFO
                        else:
                            sev = Severity.LOW

                        line_num = item.get("location", {}).get("row", 1)
                        end_line = item.get("end_location", {}).get("row", line_num)

                        finding = EngineFinding(
                            finding_id=f"ruff-{uuid.uuid4().hex[:8]}",
                            category=cat,
                            security_category=sec_cat,
                            severity=sev,
                            file_path=target.file_path,
                            line_start=line_num,
                            line_end=end_line,
                            title=title,
                            description=item.get("message", "Ruff issue identified."),
                            technical_evidence=item.get("code", ""),
                            potential_impact=rule["potential_impact"] if rule else "Quality / maintainability defect.",
                            suggested_remediation=rule["suggested_remediation"] if rule else "Fix the reported Ruff linter issue.",
                            confidence_score=0.95,
                            validation_status=ValidationStatus.VALIDATED,
                            remediation_snippet=rule.get("suggested_remediation") if rule else None,
                            source="ruff",
                            rule_id=code_id,
                            cwe_id=rule.get("cwe_id") if rule else "CWE-398",
                            owasp_category=rule.get("owasp_category") if rule else "A04:2021 — Insecure Design",
                            finding_status=FindingStatus.OPEN,
                        )
                        findings.append(finding)
        except Exception as e:
            logger.debug(f"Ruff CLI execution skipped/failed: {e}")

        return findings

    def _scan_lines_fallback(self, file_path: str, lines: List[str], findings: List[EngineFinding]):
        """Scan line patterns for bare except and mutable defaults."""
        for idx, line in enumerate(lines, start=1):
            if re.match(r"^\s*except\s*:", line):
                rule = RUFF_RULES["E722"]
                findings.append(
                    EngineFinding(
                        finding_id=f"ruff-{uuid.uuid4().hex[:8]}",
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
                        confidence_score=0.90,
                        validation_status=ValidationStatus.VALIDATED,
                        source="ruff",
                        rule_id="E722",
                        cwe_id=rule.get("cwe_id"),
                        owasp_category=rule.get("owasp_category"),
                    )
                )
