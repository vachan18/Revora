"""Complete 12-Stage Review Engine Pipeline for REVORA."""

import time
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.review_engine.orchestrator import ReviewOrchestrator
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.providers.base import BaseAIProvider
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.schemas import ReviewEngineResult
from app.review_engine.static.manager import StaticAnalysisManager
from app.review_engine.validator import FindingValidator


class ReviewPipeline:
    """12-Stage Code Review Pipeline orchestrating parsing, static scanning, AI reasoning, validation, and persistence."""

    def __init__(self, provider: Optional[BaseAIProvider] = None):
        self.provider = provider or get_ai_provider()
        self.orchestrator = ReviewOrchestrator(self.provider)
        self.static_manager = StaticAnalysisManager()

    async def run(
        self,
        diff_text: str,
        commit_sha: str = "HEAD",
        review_id: Optional[str] = None,
        repository_id: Optional[str] = None,
        pull_request_id: Optional[str] = None,
        db: Optional[AsyncSession] = None,
    ) -> ReviewEngineResult:
        start_time = time.perf_counter()

        logger.info(f"Starting review pipeline for commit {commit_sha} using provider {self.provider.provider_name}")

        # Stage 1 & 2: Parse modified files from unified diff
        parsed_diff = DiffParser.parse_diff(diff_text)

        # Stage 3, 4 & 5: Language identification, hunk extraction, bounded review context
        bounded_files = self.orchestrator.build_bounded_context(parsed_diff)

        # Stage 6: Deterministic Static Analysis & Security Intelligence (Bandit, Ruff, ESLint, Semgrep, Secrets, Dependencies)
        static_findings = await self.static_manager.scan_diff(parsed_diff)

        # Stage 7 & 8: Execute AI review categories and parse structured AI responses
        ai_findings = await self.orchestrator.execute_unified_review(bounded_files)

        # Stage 9: Validate line references against actual changed lines in the diff
        all_raw_findings = static_findings + ai_findings
        validated_findings = FindingValidator.validate_line_references(all_raw_findings, parsed_diff)

        # Stage 10: Deduplicate findings across static analysis and AI models
        final_findings = FindingValidator.deduplicate_findings(validated_findings)

        # Stage 11: Calculate Review Summary & Statistics
        duration_ms = int((time.perf_counter() - start_time) * 1000)
        summary = FindingValidator.calculate_summary(
            findings=final_findings,
            duration_ms=duration_ms,
            provider_used=self.provider.provider_name,
            model_used=self.provider.model_name,
        )

        # Stage 12: Store review results in Database (if session provided)
        if db:
            await self._persist_results(
                db=db,
                review_id=review_id,
                repository_id=repository_id,
                pull_request_id=pull_request_id,
                commit_sha=commit_sha,
                findings=final_findings,
                summary=summary,
                duration_ms=duration_ms,
            )

        logger.info(
            f"Review pipeline completed in {duration_ms}ms with {len(final_findings)} findings "
            f"(Conclusion: {summary.conclusion})"
        )

        return ReviewEngineResult(
            review_id=review_id,
            commit_sha=commit_sha,
            findings=final_findings,
            summary=summary,
        )

    async def _persist_results(
        self,
        db: AsyncSession,
        review_id: Optional[str],
        repository_id: Optional[str],
        pull_request_id: Optional[str],
        commit_sha: str,
        findings,
        summary,
        duration_ms: int,
    ) -> None:
        """Persist or update Review and ReviewFinding rows in database."""
        try:
            review = None
            if review_id:
                review = await db.get(Review, review_id)

            if not review and repository_id and pull_request_id:
                # Create review record if it does not yet exist
                review = Review(
                    id=review_id,
                    pull_request_id=pull_request_id,
                    repository_id=repository_id,
                    commit_sha=commit_sha,
                    status="completed",
                    conclusion=summary.conclusion,
                    summary=summary.summary_markdown,
                    duration_ms=duration_ms,
                    total_findings=summary.total_findings,
                    critical_findings=summary.critical_count,
                    high_findings=summary.high_count,
                )
                db.add(review)
                await db.flush()
            elif review:
                # Update existing review
                review.status = "completed"
                review.conclusion = summary.conclusion
                review.summary = summary.summary_markdown
                review.duration_ms = duration_ms
                review.total_findings = summary.total_findings
                review.critical_findings = summary.critical_count
                review.high_findings = summary.high_count
                await db.flush()

            if review and repository_id:
                for f in findings:
                    msg = f"{f.description}\n\n**Technical Evidence:**\n{f.technical_evidence}\n\n**Potential Impact:**\n{f.potential_impact}\n\n**Remediation:**\n{f.suggested_remediation}"
                    finding_row = ReviewFinding(
                        review_id=review.id,
                        repository_id=repository_id,
                        file_path=f.file_path,
                        line_start=f.line_start,
                        line_end=f.line_end,
                        severity=f.severity.value if hasattr(f.severity, "value") else str(f.severity),
                        category=f.category.value if hasattr(f.category, "value") else str(f.category),
                        title=f.title[:255],
                        message=msg,
                        remediation_snippet=f.remediation_snippet,
                        confidence_score=f.confidence_score,
                        source=f.source if hasattr(f, "source") and f.source else "static",
                        rule_id=f.rule_id if hasattr(f, "rule_id") else None,
                        cwe_id=f.cwe_id if hasattr(f, "cwe_id") else None,
                        owasp_category=f.owasp_category if hasattr(f, "owasp_category") else None,
                        finding_status=f.finding_status.value if hasattr(f.finding_status, "value") else str(f.finding_status or "open"),
                        dismissal_reason=f.dismissal_reason if hasattr(f, "dismissal_reason") else None,
                    )
                    db.add(finding_row)
                await db.commit()
        except Exception as exc:
            logger.error(f"Failed to persist review results to database: {exc}")
            await db.rollback()
