"""Finding Validator, Line Reconciler, and Deduplicator for REVORA."""

import json
import re
import uuid
from typing import Dict, List, Tuple

from app.core.logging import logger
from app.review_engine.schemas import (
    EngineFinding,
    FindingStatus,
    ParsedDiff,
    ParsedFileDiff,
    ReviewCategory,
    ReviewSummary,
    Severity,
    ValidationStatus,
)


class FindingValidator:
    """Validates raw findings, reconciles changed line references, and deduplicates across agents."""

    @classmethod
    def parse_raw_llm_output(cls, raw_text: str) -> List[EngineFinding]:
        """Safely parse raw LLM output text into strict Pydantic EngineFinding objects."""
        if not raw_text or not raw_text.strip():
            return []

        # Clean markdown codeblocks if wrapped in ```json ... ```
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
            cleaned = cleaned.strip()

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as err:
            # Never log model output: it can echo prompt content (source code, secrets).
            logger.warning(
                f"Failed to decode LLM response as JSON at position {err.pos} "
                f"(response length {len(raw_text)})"
            )
            return []

        findings_raw = []
        if isinstance(data, dict):
            findings_raw = data.get("findings", [])
            if not isinstance(findings_raw, list):
                # If LLM returned single finding dict
                if "category" in data and "title" in data:  # noqa: SIM108
                    findings_raw = [data]
                else:
                    findings_raw = []
        elif isinstance(data, list):
            findings_raw = data

        valid_findings: List[EngineFinding] = []
        for item in findings_raw:
            if not isinstance(item, dict):
                continue
            try:
                # Normalize category and severity strings
                cat = str(item.get("category", "bug")).lower().replace("-", "_")
                if cat not in [c.value for c in ReviewCategory]:
                    cat = "bug"
                item["category"] = cat

                sev = str(item.get("severity", "medium")).lower()
                if sev not in [s.value for s in Severity]:
                    sev = "medium"
                item["severity"] = sev

                # Ensure line numbers are integers
                line_start = int(item.get("line_start", 1))
                line_end = int(item.get("line_end", line_start))
                if line_end < line_start:
                    line_end = line_start
                item["line_start"] = line_start
                item["line_end"] = line_end

                if not item.get("finding_id"):
                    item["finding_id"] = f"REV-{uuid.uuid4().hex[:8].upper()}"

                finding = EngineFinding.model_validate(item)
                valid_findings.append(finding)
            except Exception as e:
                logger.warning(f"Skipping malformed finding item ({type(e).__name__})")

        return valid_findings

    @classmethod
    def validate_line_references(
        cls,
        findings: List[EngineFinding],
        parsed_diff: ParsedDiff,
    ) -> List[EngineFinding]:
        """Verify that findings point to lines modified or present in the diff hunks.
        Rejects findings on unvisited/non-existent files or pre-existing untouched lines.
        """
        # Map file paths to changed line sets
        file_map: Dict[str, ParsedFileDiff] = {}
        for f in parsed_diff.files:
            file_map[f.file_path.lower()] = f
            # Also map basename for relative path matching
            file_map[f.file_path.split("/")[-1].lower()] = f

        validated_findings: List[EngineFinding] = []

        for finding in findings:
            cleaned_path = finding.file_path.strip().replace("\\", "/").lower()
            target_file = file_map.get(cleaned_path) or file_map.get(cleaned_path.split("/")[-1])

            if not target_file:
                # File not part of this diff
                logger.info(f"Rejecting finding on unknown file: {finding.file_path}")
                finding.validation_status = ValidationStatus.REJECTED
                continue

            # Standardize finding file_path to canonical diff file_path
            finding.file_path = target_file.file_path

            changed_lines = set(target_file.all_changed_lines)
            if not changed_lines:
                # File was touched, but no line numbers recorded (e.g. empty or binary)
                finding.validation_status = ValidationStatus.PROVISIONAL
                validated_findings.append(finding)
                continue

            # Check if finding line range intersects with changed lines
            finding_range = set(range(finding.line_start, finding.line_end + 1))
            intersection = finding_range.intersection(changed_lines)

            if intersection:
                finding.validation_status = ValidationStatus.VALIDATED
                validated_findings.append(finding)
            else:
                # Check if it falls within hunk context boundaries (within 5 lines of changed code)
                nearby = any(
                    any(abs(line - c) <= 5 for c in changed_lines)
                    for line in finding_range
                )
                if nearby:
                    # Near changed code: keep as provisional
                    finding.validation_status = ValidationStatus.PROVISIONAL
                    validated_findings.append(finding)
                else:
                    # Outside changed hunk: reject to prevent reporting pre-existing issues
                    finding.validation_status = ValidationStatus.REJECTED

        return validated_findings

    @classmethod
    def deduplicate_findings(cls, findings: List[EngineFinding]) -> List[EngineFinding]:
        """Deduplicate and intelligently merge findings across static scanners and AI models."""
        seen_keys: Dict[Tuple[str, int, str], EngineFinding] = {}

        for finding in findings:
            if finding.validation_status == ValidationStatus.REJECTED:
                continue

            # Group key: (file_path, line_bucket, category)
            # Use 3-line bucket to cluster adjacent line references
            line_bucket = finding.line_start // 3
            cat_str = finding.category.value if hasattr(finding.category, "value") else str(finding.category)
            key = (finding.file_path.lower(), line_bucket, cat_str)

            if key in seen_keys:
                existing = seen_keys[key]

                # If one is static and one is AI, combine them into an enriched verified finding!
                is_existing_static = "static" in existing.source or existing.source in {"bandit", "ruff", "eslint", "semgrep", "secret_scanner", "dependency_scanner"}
                is_finding_static = "static" in finding.source or finding.source in {"bandit", "ruff", "eslint", "semgrep", "secret_scanner", "dependency_scanner"}

                if is_existing_static != is_finding_static:
                    # One is deterministic static, one is AI reasoning
                    static_f = existing if is_existing_static else finding
                    ai_f = finding if is_existing_static else existing

                    combined_source = f"{static_f.source} + {ai_f.source}"
                    combined_confidence = min(0.99, max(static_f.confidence_score, ai_f.confidence_score) + 0.05)

                    # Prefer AI remediation snippet if available, else static
                    rem_snippet = ai_f.remediation_snippet or static_f.remediation_snippet
                    rem_text = ai_f.suggested_remediation or static_f.suggested_remediation

                    # Enrich description
                    desc = f"{static_f.description}\n\n**AI Contextual Analysis:**\n{ai_f.description}" if ai_f.description != static_f.description else static_f.description

                    stat_sev = static_f.severity.value if hasattr(static_f.severity, "value") else str(static_f.severity)
                    chosen_sev = static_f.severity if stat_sev in {"critical", "high"} else ai_f.severity

                    merged = EngineFinding(
                        finding_id=static_f.finding_id or existing.finding_id,
                        category=static_f.category,
                        security_category=static_f.security_category or ai_f.security_category,
                        severity=chosen_sev,
                        file_path=static_f.file_path,
                        line_start=static_f.line_start,
                        line_end=max(static_f.line_end, ai_f.line_end),
                        title=static_f.title if len(static_f.title) > len(ai_f.title) else ai_f.title,
                        description=desc,
                        technical_evidence=static_f.technical_evidence or ai_f.technical_evidence,
                        potential_impact=static_f.potential_impact or ai_f.potential_impact,
                        suggested_remediation=rem_text,
                        confidence_score=combined_confidence,
                        validation_status=ValidationStatus.VALIDATED,
                        remediation_snippet=rem_snippet,
                        source=combined_source,
                        rule_id=static_f.rule_id or ai_f.rule_id,
                        cwe_id=static_f.cwe_id or ai_f.cwe_id,
                        owasp_category=static_f.owasp_category or ai_f.owasp_category,
                        finding_status=FindingStatus.CONFIRMED,
                        ai_provider=ai_f.ai_provider,
                        ai_model=ai_f.ai_model,
                    )
                    seen_keys[key] = merged
                else:
                    # Both same type: keep finding with higher confidence or longer evidence
                    if finding.confidence_score > existing.confidence_score:
                        seen_keys[key] = finding
                    elif finding.confidence_score == existing.confidence_score:  # noqa: SIM102
                        if len(finding.technical_evidence or "") > len(existing.technical_evidence or ""):
                            seen_keys[key] = finding
            else:
                seen_keys[key] = finding

        initial_merged = list(seen_keys.values())
        try:
            from app.review_engine.deduplication import SemanticDeduplicator
            return SemanticDeduplicator().deduplicate(initial_merged)
        except Exception as err:
            logger.warning(f"Semantic deduplication fallback: {err}")
            return initial_merged

    @classmethod
    def calculate_summary(
        cls,
        findings: List[EngineFinding],
        duration_ms: int = 0,
        provider_used: str = "gemini",
        model_used: str = "gemini-1.5-pro",
    ) -> ReviewSummary:
        """Calculate review statistics, conclusion, and overview markdown."""
        def _get_sev(f) -> str:
            return f.severity.value if hasattr(f.severity, "value") else str(f.severity)

        crit = sum(1 for f in findings if _get_sev(f) == Severity.CRITICAL.value)
        high = sum(1 for f in findings if _get_sev(f) == Severity.HIGH.value)
        med = sum(1 for f in findings if _get_sev(f) == Severity.MEDIUM.value)
        low = sum(1 for f in findings if _get_sev(f) == Severity.LOW.value)
        info = sum(1 for f in findings if _get_sev(f) == Severity.INFO.value)

        total = len(findings)

        if crit > 0 or high > 0:
            conclusion = "changes_requested"
        elif med > 0 or low > 0:
            conclusion = "comment"
        else:
            conclusion = "approved"

        # Generate summary markdown
        lines = [
            "### REVORA AI Code Review Summary",
            f"**Conclusion:** `{conclusion.upper()}` | **Total Findings:** `{total}` | **Analysis Latency:** `{duration_ms}ms`",
            f"- **Critical:** {crit} | **High:** {high} | **Medium:** {med} | **Low:** {low} | **Info:** {info}",
            f"- **Provider:** `{provider_used}` ({model_used})\n",
        ]

        if total > 0:
            lines.append("| Severity | Category | File | Line | Title |")
            lines.append("| :--- | :--- | :--- | :--- | :--- |")
            for f in findings:
                cat_name = f.category.value if hasattr(f.category, "value") else str(f.category)
                sev_name = f.severity.value if hasattr(f.severity, "value") else str(f.severity)
                lines.append(
                    f"| `{sev_name.upper()}` | `{cat_name}` | `{f.file_path}` | L{f.line_start}-L{f.line_end} | **{f.title}** |"
                )
        else:
            lines.append(" No issues, vulnerabilities, or code defects detected in this change.")

        summary_md = "\n".join(lines)

        return ReviewSummary(
            total_findings=total,
            critical_count=crit,
            high_count=high,
            medium_count=med,
            low_count=low,
            info_count=info,
            conclusion=conclusion,
            summary_markdown=summary_md,
            duration_ms=duration_ms,
            provider_used=provider_used,
            model_used=model_used,
        )
