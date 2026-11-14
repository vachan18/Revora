"""Dependency Vulnerability and Manifest Security Scanner."""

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
from app.review_engine.static.rules.dependency_advisories import check_package_advisory
from app.review_engine.static.sandbox import SafeSandbox


class DependencyScanner(BaseStaticScanner):
    """Dependency vulnerability scanner analyzing package manifests without executing untrusted code."""

    tool = ScannerTool.DEPENDENCIES
    name = "Dependency Vulnerability Scanner"
    supported_languages: Set[str] = {"python", "javascript", "json", "toml"}
    supported_extensions: Set[str] = {
        "requirements.txt", "package.json", "package-lock.json", "pyproject.toml"
    }

    def can_scan(self, file_path: str, language: Optional[str] = None) -> bool:
        if not file_path:
            return False
        base = file_path.split("/")[-1].split("\\")[-1].lower()
        return (
            base == "requirements.txt"
            or base == "package.json"
            or base == "package-lock.json"
            or base == "pyproject.toml"
            or "requirements" in base
        )

    async def scan_target(self, target: ScanTarget) -> List[EngineFinding]:
        findings: List[EngineFinding] = []
        if not target.content:
            return findings

        SafeSandbox.validate_content_limits(target.content, target.file_path)
        base = target.file_path.split("/")[-1].split("\\")[-1].lower()

        if "package.json" in base or "package-lock.json" in base:
            findings.extend(self._scan_package_json(target))
        else:
            findings.extend(self._scan_python_requirements(target))

        if target.changed_lines and not target.is_full_file:
            changed_set = set(target.changed_lines)
            return [f for f in findings if any(line in changed_set for line in range(f.line_start, f.line_end + 1))]

        return findings

    def _scan_package_json(self, target: ScanTarget) -> List[EngineFinding]:
        """Parse package.json line by line to preserve line numbers and check advisories."""
        findings = []
        lines = target.content.splitlines()

        for idx, line in enumerate(lines, start=1):
            # Match "package": "version"
            match = re.search(r"['\"]([@a-zA-Z0-9_\-\/]+)['\"]\s*:\s*['\"]([^'\"]+)['\"]", line)
            if not match:
                continue

            pkg_name, version = match.group(1), match.group(2)

            # Check for unpinned/wildcard dependencies
            if version in {"*", "latest", ""}:
                findings.append(
                    EngineFinding(
                        finding_id=f"dep-{uuid.uuid4().hex[:8]}",
                        category=ReviewCategory.SECURITY,
                        security_category=SecurityCategory.UNSAFE_DEPENDENCIES,
                        severity=Severity.HIGH,
                        file_path=target.file_path,
                        line_start=idx,
                        line_end=idx,
                        title=f"Unpinned Wildcard Dependency: {pkg_name}",
                        description=f"Dependency '{pkg_name}' specifies a wildcard version ('{version}'). This exposes the build to supply chain poisoning.",
                        technical_evidence=line.strip(),
                        potential_impact="Automated installation of compromised upstream releases without audit.",
                        suggested_remediation=f"Pin '{pkg_name}' to a specific semantic version (e.g. '1.2.3').",
                        confidence_score=0.95,
                        validation_status=ValidationStatus.VALIDATED,
                        remediation_snippet=f'"{pkg_name}": "1.2.3"',
                        source="dependency_scanner",
                        rule_id="REV-DEP-UNPINNED",
                        cwe_id="CWE-1104",
                        owasp_category="A06:2021 — Vulnerable and Outdated Components",
                        finding_status=FindingStatus.OPEN,
                    )
                )

            # Check known advisories
            adv = check_package_advisory(pkg_name, version)
            if adv:
                cve, title, severity, desc, fix = adv
                findings.append(
                    EngineFinding(
                        finding_id=f"dep-{uuid.uuid4().hex[:8]}",
                        category=ReviewCategory.SECURITY,
                        security_category=SecurityCategory.UNSAFE_DEPENDENCIES,
                        severity=severity,
                        file_path=target.file_path,
                        line_start=idx,
                        line_end=idx,
                        title=f"{title} ({pkg_name}@{version})",
                        description=desc,
                        technical_evidence=line.strip(),
                        potential_impact=f"Known vulnerability {cve} allows attack against application runtime.",
                        suggested_remediation=f"Upgrade '{pkg_name}' to {fix}.",
                        confidence_score=0.98,
                        validation_status=ValidationStatus.VALIDATED,
                        remediation_snippet=f'"{pkg_name}": "{fix}"',
                        source="dependency_scanner",
                        rule_id=cve,
                        cwe_id="CWE-1395",
                        owasp_category="A06:2021 — Vulnerable and Outdated Components",
                        finding_status=FindingStatus.OPEN,
                    )
                )

        return findings

    def _scan_python_requirements(self, target: ScanTarget) -> List[EngineFinding]:
        """Scan requirements.txt or pyproject.toml for vulnerable Python packages."""
        findings = []
        lines = target.content.splitlines()

        for idx, line in enumerate(lines, start=1):
            clean = line.split("#")[0].strip()
            if not clean:
                continue

            # Match package==version or package>=version
            match = re.match(r"^([a-zA-Z0-9_\-\.]+)\s*(?:==|>=|<=|~=|<|>)\s*([0-9a-zA-Z_\-\.]+)", clean)
            if not match:
                # Check for unpinned bare dependency
                if re.match(r"^[a-zA-Z0-9_\-\.]+$", clean) and not clean.startswith(("-", "http")):
                    findings.append(
                        EngineFinding(
                            finding_id=f"dep-{uuid.uuid4().hex[:8]}",
                            category=ReviewCategory.SECURITY,
                            security_category=SecurityCategory.UNSAFE_DEPENDENCIES,
                            severity=Severity.MEDIUM,
                            file_path=target.file_path,
                            line_start=idx,
                            line_end=idx,
                            title=f"Unpinned Python Dependency: {clean}",
                            description=f"Package '{clean}' does not specify a version pin. Builds may pull breaking or compromised releases.",
                            technical_evidence=line.strip(),
                            potential_impact="Inconsistent builds and risk of unexpected major version breaks or malicious updates.",
                            suggested_remediation=f"Pin '{clean}' to an exact tested version, e.g. '{clean}==X.Y.Z'.",
                            confidence_score=0.90,
                            validation_status=ValidationStatus.VALIDATED,
                            source="dependency_scanner",
                            rule_id="REV-DEP-UNPINNED",
                            cwe_id="CWE-1104",
                            owasp_category="A06:2021 — Vulnerable and Outdated Components",
                        )
                    )
                continue

            pkg_name, version = match.group(1), match.group(2)
            adv = check_package_advisory(pkg_name, version)
            if adv:
                cve, title, severity, desc, fix = adv
                findings.append(
                    EngineFinding(
                        finding_id=f"dep-{uuid.uuid4().hex[:8]}",
                        category=ReviewCategory.SECURITY,
                        security_category=SecurityCategory.UNSAFE_DEPENDENCIES,
                        severity=severity,
                        file_path=target.file_path,
                        line_start=idx,
                        line_end=idx,
                        title=f"{title} ({pkg_name}=={version})",
                        description=desc,
                        technical_evidence=line.strip(),
                        potential_impact=f"Known vulnerability {cve} allows exploitation in Python environment.",
                        suggested_remediation=f"Upgrade '{pkg_name}' to {fix}.",
                        confidence_score=0.98,
                        validation_status=ValidationStatus.VALIDATED,
                        remediation_snippet=f"{pkg_name}=={fix.lstrip('>=')}",
                        source="dependency_scanner",
                        rule_id=cve,
                        cwe_id="CWE-1395",
                        owasp_category="A06:2021 — Vulnerable and Outdated Components",
                        finding_status=FindingStatus.OPEN,
                    )
                )

        return findings

