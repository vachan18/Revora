"""Deterministic static scan of a unified diff, shared by the review API and onboarding demo."""

import time
from typing import Optional

from app.review_engine.schemas import ReviewEngineResult


async def run_static_scan(diff_text: str, commit_sha: Optional[str] = None) -> ReviewEngineResult:
    """Run the static analysis suite (Bandit, Ruff, ESLint, Semgrep, Secrets, Dependencies) on a diff. No AI calls."""
    from app.review_engine.parser.diff_parser import DiffParser
    from app.review_engine.static.manager import StaticAnalysisManager
    from app.review_engine.validator import FindingValidator

    start_time = time.perf_counter()
    parsed_diff = DiffParser.parse_diff(diff_text)
    static_findings = await StaticAnalysisManager().scan_diff(parsed_diff)
    validated = FindingValidator.validate_line_references(static_findings, parsed_diff)
    final_findings = FindingValidator.deduplicate_findings(validated)
    duration_ms = int((time.perf_counter() - start_time) * 1000)
    summary = FindingValidator.calculate_summary(
        findings=final_findings,
        duration_ms=duration_ms,
        provider_used="deterministic-static-engine",
        model_used="bandit+ruff+eslint+semgrep+secrets+deps",
    )
    return ReviewEngineResult(
        commit_sha=commit_sha or "HEAD",
        findings=final_findings,
        summary=summary,
    )
