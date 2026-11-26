"""GitHub Pull Request Review Comment & Summary Formatter.

Formats inline comments with GitHub suggestion blocks and generates
structured review summaries with severity badges, category distributions,
limitations disclosures, and deduplication fingerprints.
"""

import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from app.review_engine.schemas import EngineFinding, ParsedDiff, ParsedFileDiff, ReviewSummary, Severity


class GitHubReviewFormatter:
    """Formats findings and review summaries for GitHub Pull Request Reviews API."""

    SEVERITY_BADGES = {
        Severity.CRITICAL: "🔴 **CRITICAL**",
        Severity.HIGH: "🟠 **HIGH**",
        Severity.MEDIUM: "🟡 **MEDIUM**",
        Severity.LOW: "🔵 **LOW**",
        Severity.INFO: "⚪ **INFO**",
    }

    @classmethod
    def generate_fingerprint(cls, finding: EngineFinding) -> str:
        """Fingerprint embedded in the comment marker.

        Uses the stable, line-number-free identity fingerprint when the pipeline set one
        (Issue #115); otherwise falls back to the legacy format.
        """
        if finding.fingerprint:
            return finding.fingerprint
        return cls.legacy_fingerprint(finding)

    @classmethod
    def legacy_fingerprint(cls, finding: EngineFinding) -> str:
        """Pre-#115 marker format, still recognised so old comments are not duplicated."""
        rule_or_title = finding.rule_id or finding.cwe_id or hashlib.sha256(finding.title.encode("utf-8")).hexdigest()[:12]
        return f"{finding.file_path}:{finding.line_end}:{rule_or_title}"

    @classmethod
    def format_inline_comment(cls, finding: EngineFinding) -> str:
        """Format an inline GitHub review comment for a single finding."""
        sev_badge = cls.SEVERITY_BADGES.get(finding.severity, "🟡 **MEDIUM**")
        cat_name = finding.category.value if hasattr(finding.category, "value") else str(finding.category)

        # Build header line with metadata
        meta_parts = [sev_badge, f"**Category:** {cat_name.title()}"]
        if finding.cwe_id:
            meta_parts.append(f"`{finding.cwe_id}`")
        if finding.rule_id:
            meta_parts.append(f"`{finding.rule_id}`")
        if finding.source and finding.source != "ai-review-engine":
            meta_parts.append(f"*(via {finding.source})*")

        header = " | ".join(meta_parts)
        fingerprint = cls.generate_fingerprint(finding)

        parts = [
            f"<!-- revora-fingerprint: {fingerprint} -->",
            f"### {finding.title}",
            header,
            "",
            finding.description,
        ]

        # Add Low-Confidence Advisory Warning if confidence < 0.70
        if finding.confidence_score < 0.70:
            parts.append(
                f"\n> ⚠️ **Provisional Notice**: This finding has confidence of {int(finding.confidence_score * 100)}%. "
                f"Please verify local execution context before applying fixes."
            )

        # Technical Evidence
        if finding.technical_evidence and finding.technical_evidence.strip():
            parts.extend([
                "",
                "**Technical Evidence:**",
                f"> {finding.technical_evidence.strip()}",
            ])

        # Potential Impact
        if finding.potential_impact and finding.potential_impact.strip():
            parts.extend([
                "",
                f"**Potential Impact:** {finding.potential_impact.strip()}",
            ])

        # Suggested Fix / Remediation Guidance
        if finding.suggested_remediation and finding.suggested_remediation.strip():
            parts.extend([
                "",
                f"**Suggested Remediation:** {finding.suggested_remediation.strip()}",
            ])

        # GitHub Markdown Suggestion Block
        if finding.remediation_snippet and finding.remediation_snippet.strip():
            clean_snippet = finding.remediation_snippet.strip().removeprefix("```").removesuffix("```")
            # If the snippet still contains language tags like 'python\n', remove first line
            if "\n" in clean_snippet and clean_snippet.split("\n")[0].strip().isalpha():
                clean_snippet = "\n".join(clean_snippet.split("\n")[1:])

            parts.extend([
                "",
                "```suggestion",
                clean_snippet,
                "```",
            ])

        return "\n".join(parts)

    @classmethod
    def validate_comment_positions(
        cls,
        findings: List[EngineFinding],
        parsed_diff: Union[ParsedDiff, Dict[str, ParsedFileDiff], List[ParsedFileDiff], Any],
    ) -> Tuple[List[Tuple[EngineFinding, int]], List[EngineFinding]]:
        """Separate findings into valid inline candidates and summary-only findings.
        
        GitHub's Pull Request Reviews API returns HTTP 422 Unprocessable Entity
        if an inline comment's line does not fall within the diff hunk lines on the RIGHT side.
        
        Returns:
            inline_candidates: List of (finding, target_line) where target_line is verified in diff.
            summary_only: List of findings outside diff hunks or lacking specific diff line.
        """
        if hasattr(parsed_diff, "files"):
            file_map = {f.file_path: f for f in parsed_diff.files}
        elif isinstance(parsed_diff, dict):
            file_map = parsed_diff
        elif isinstance(parsed_diff, list):
            file_map = {f.file_path: f for f in parsed_diff}
        else:
            file_map = {}

        inline_candidates: List[Tuple[EngineFinding, int]] = []
        summary_only: List[EngineFinding] = []

        for f in findings:
            parsed_file = file_map.get(f.file_path)
            if not parsed_file:
                summary_only.append(f)
                continue

            changed_lines: Set[int] = set(parsed_file.all_changed_lines or [])

            # Check if line_end or line_start falls within changed lines
            target_line: Optional[int] = None
            if f.line_end in changed_lines:
                target_line = f.line_end
            elif f.line_start in changed_lines:
                target_line = f.line_start
            else:
                # Check any line between start and end
                for line_idx in range(f.line_start, f.line_end + 1):
                    if line_idx in changed_lines:
                        target_line = line_idx
                        break

            if target_line is not None:
                inline_candidates.append((f, target_line))
            else:
                summary_only.append(f)

        return inline_candidates, summary_only

    @classmethod
    def format_review_summary(
        cls,
        summary: ReviewSummary,
        total_findings: int,
        inline_count: int,
        summary_only_findings: List[EngineFinding],
        resolved_findings: Optional[List[Dict[str, Any]]] = None,
        pr_number: Optional[int] = None,
        commit_sha: str = "HEAD",
        repo_name: Optional[str] = None,
        recurring_findings: Optional[List[Dict[str, Any]]] = None,
        new_count: Optional[int] = None,
        reopened_count: int = 0,
        suppressed_count: int = 0,
        carried_count: int = 0,
        scope_note: Optional[str] = None,
    ) -> str:
        """Build the overarching GitHub PR Review Summary comment."""
        status_icon = "🟢" if summary.critical_count == 0 and summary.high_count == 0 else "🔴"
        title_repo = f" for `{repo_name}#{pr_number}`" if repo_name and pr_number else ""
        short_sha = commit_sha[:8] if len(commit_sha) >= 8 else commit_sha

        sections: List[str] = [
            f"# {status_icon} REVORA Automated Review{title_repo}",
            f"**Commit:** `{short_sha}` · **Engine Status:** Completed in `{summary.duration_ms}ms` · **Provider:** `{summary.provider_used}`",
            "",
            *([f"**Scope:** {scope_note}", ""] if scope_note else []),
            "## Summary of Findings",
            f"Total Issues Identified: **{total_findings}** (Inline Comments: **{inline_count}**, File/Global: **{len(summary_only_findings)}**)",
            "",
            "| Severity | Count | Status |",
            "| :--- | :---: | :--- |",
            f"| 🔴 Critical | {summary.critical_count} | {'Must fix before merge' if summary.critical_count > 0 else 'None'} |",
            f"| 🟠 High | {summary.high_count} | {'Needs triage' if summary.high_count > 0 else 'None'} |",
            f"| 🟡 Medium | {summary.medium_count} | {'Review recommendations' if summary.medium_count > 0 else 'None'} |",
            f"| 🔵 Low | {summary.low_count} | {'Code hygiene' if summary.low_count > 0 else 'None'} |",
            f"| ⚪ Info | {summary.info_count} | Informational |",
            "",
        ]

        # Category Breakdown
        category_counts = getattr(summary, "category_counts", None)
        if category_counts:
            sections.extend([
                "### Findings by Category",
                "| Category | Count |",
                "| :--- | :---: |",
            ])
            for cat, count in sorted(category_counts.items(), key=lambda x: x[1], reverse=True):
                cat_display = cat.value if hasattr(cat, "value") else str(cat)
                sections.append(f"| `{cat_display}` | {count} |")
            sections.append("")

        # Re-Review Lifecycle (Issue #115)
        if new_count is not None or resolved_findings or recurring_findings or reopened_count or suppressed_count:
            sections.extend([
                "## 🔄 Changes Since Last Review",
                "| New | Reopened | Recurring | Resolved | Suppressed |",
                "| :---: | :---: | :---: | :---: | :---: |",
                f"| {new_count or 0} | {reopened_count} | {len(recurring_findings or []) + carried_count} "
                f"| {len(resolved_findings or [])} | {suppressed_count} |",
                "",
            ])

        if resolved_findings:
            sections.extend([
                f"### ✅ Resolved ({len(resolved_findings)})",
                f"**{len(resolved_findings)} previously reported issue(s) were resolved in this commit:**",
                "",
            ])
            for rf in resolved_findings:
                sections.append(f"- ✅ **{rf.get('title', 'Issue')}** (`{rf.get('file_path')}:{rf.get('line_start')}`)")
            sections.append("")

        if recurring_findings:
            sections.extend([
                "<details>",
                f"<summary>🔁 Still open from earlier reviews ({len(recurring_findings)}, not re-commented)</summary>",
                "",
            ])
            for rf in recurring_findings:
                sections.append(f"- **{rf.get('title', 'Issue')}** (`{rf.get('file_path')}:{rf.get('line_start')}`)")
            sections.extend(["", "</details>", ""])

        # Summary-Only / Global Findings Section
        if summary_only_findings:
            sections.extend([
                "## 📋 Additional Findings (Outside Diff Hunks or Manifests)",
                "The following findings apply to dependencies, configurations, or lines adjacent to the diff:",
                "",
            ])
            for sf in summary_only_findings:
                sev_b = cls.SEVERITY_BADGES.get(sf.severity, "🟡 **MEDIUM**")
                sections.extend([
                    f"### {sev_b} {sf.title}",
                    f"**File:** `{sf.file_path}:{sf.line_start}`",
                    f"{sf.description}",
                    "",
                ])
                if sf.suggested_remediation:
                    sections.append(f"**Remediation:** {sf.suggested_remediation}\n")

        # Scope & Limitations Disclaimer
        sections.extend([
            "---",
            "### ℹ️ Review Scope & Limitations",
            "- **Deterministic Static Analysis:** Polyglot AST rules, Semgrep patterns, Bandit security checks, ESLint, and dependency CVE comparisons.",
            "- **AI Context Boundary:** Reasoning is bounded to changed files and unified diff context. Deep inter-service or dynamic runtime vulnerabilities require end-to-end integration testing.",
            "- **Approval Policy:** REVORA adheres to the comment-only policy and does not automatically approve or merge pull requests.",
            "",
            "<sub>Powered by REVORA Continuous Intelligence Engine</sub>",
        ])

        return "\n".join(sections)
