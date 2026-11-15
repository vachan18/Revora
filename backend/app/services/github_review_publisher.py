"""GitHub Review Publisher Service.

Orchestrates automated code reviews for GitHub pull requests, maps findings to
diff lines, eliminates duplicate comments across re-reviews, tracks resolved issues,
and publishes structured review results through the GitHub Pull Requests Reviews API.
"""

import fnmatch
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.integrations.github import github_service
from app.models.github_installation import GitHubInstallation
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_configuration import ReviewConfiguration
from app.models.review_job import ReviewJob
from app.review_engine.github_formatter import GitHubReviewFormatter
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.re_review_tracker import ReReviewTracker
from app.review_engine.schemas import Severity


class GitHubReviewPublisher:
    """End-to-end publisher executing review pipelines and posting results to GitHub."""

    SEVERITY_ORDER = {
        Severity.CRITICAL: 5,
        Severity.HIGH: 4,
        Severity.MEDIUM: 3,
        Severity.LOW: 2,
        Severity.INFO: 1,
    }

    def __init__(self, session: AsyncSession, pipeline: Optional[ReviewPipeline] = None):
        self.session = session
        self.pipeline = pipeline or ReviewPipeline()

    async def execute_review_job(self, job_id: str) -> Dict[str, Any]:
        """Execute a queued review job end-to-end and publish results to GitHub."""
        stmt = (
            select(ReviewJob, PullRequest, Repository, Review)
            .join(PullRequest, ReviewJob.pull_request_id == PullRequest.id)
            .join(Repository, ReviewJob.repository_id == Repository.id)
            .join(Review, ReviewJob.review_id == Review.id)
            .where(ReviewJob.id == job_id)
        )
        res = await self.session.execute(stmt)
        record = res.first()

        if not record:
            raise RevoraException(f"ReviewJob {job_id} not found", status_code=404)

        job, pr, repo, review = record

        # 1. Update Job Status to processing
        now = datetime.now(timezone.utc)
        job.status = "processing"
        job.started_at = now
        job.attempt_count += 1
        review.status = "in_progress"
        await self.session.commit()

        try:
            # 2. Resolve GitHub App Installation ID
            install_id: Optional[int] = None
            if repo.installation_id:
                i_stmt = select(GitHubInstallation).where(GitHubInstallation.id == repo.installation_id)
                i_res = await self.session.execute(i_stmt)
                install = i_res.scalar_one_or_none()
                if install and install.is_active:
                    install_id = install.installation_id

            check_run_id: Optional[int] = None
            if install_id:
                try:
                    cr = await github_service.create_check_run(
                        installation_id=install_id,
                        owner=repo.owner_login,
                        repo=repo.name,
                        name="revora/security-review",
                        head_sha=pr.head_sha,
                        status="in_progress",
                        output={
                            "title": "Review in Progress",
                            "summary": "REVORA automated security and code intelligence review in progress.",
                        },
                    )
                    check_run_id = cr.get("id")
                    await github_service.create_commit_status(
                        installation_id=install_id,
                        owner=repo.owner_login,
                        repo=repo.name,
                        commit_sha=pr.head_sha,
                        state="pending",
                        description="REVORA analysis in progress...",
                    )
                except Exception as e:
                    logger.warning(f"Could not initialize check run or commit status: {e}")

            # 3. Retrieve PR Diff from GitHub (or fallback to existing diff)
            diff_text = ""
            if install_id:
                try:
                    diff_text = await github_service.get_pull_request_diff(
                        installation_id=install_id,
                        owner=repo.owner_login,
                        repo=repo.name,
                        pr_number=pr.pr_number,
                    )
                except Exception as e:
                    logger.warning(f"Could not fetch live diff for PR #{pr.pr_number} from GitHub: {e}")

            if not diff_text:
                logger.info(f"No diff available for PR #{pr.pr_number}. Marking review completed with 0 findings.")
                job.status = "completed"
                job.completed_at = datetime.now(timezone.utc)
                review.status = "completed"
                review.summary = "No diff changes found to analyze."
                await self.session.commit()
                return {"status": "completed", "total_findings": 0, "published": False}

            # 4. Check Repository Review Configuration & Active AI Provider
            cfg_stmt = select(ReviewConfiguration).where(ReviewConfiguration.repository_id == repo.id)
            cfg_res = await self.session.execute(cfg_stmt)
            config = cfg_res.scalar_one_or_none()

            # Dynamically resolve configured AI Provider from Organization settings
            from app.models.ai_provider import AIProvider
            from app.review_engine.providers.factory import get_ai_provider

            ai_prov_stmt = select(AIProvider).where(AIProvider.is_active.is_(True))
            if repo.organization_id:
                ai_prov_stmt = ai_prov_stmt.where(AIProvider.organization_id == repo.organization_id)
            ai_prov_stmt = ai_prov_stmt.order_by(AIProvider.is_default.desc())
            prov_records = (await self.session.execute(ai_prov_stmt)).scalars().all()

            for p_rec in prov_records:
                try:
                    custom_prov = get_ai_provider(
                        provider_name=p_rec.provider_name,
                        model_name=p_rec.model_name,
                        api_key=p_rec.encrypted_api_key,
                    )
                    self.pipeline.router.register_provider(custom_prov)
                    if p_rec.is_default:
                        self.pipeline.provider = custom_prov
                        self.pipeline.orchestrator.provider = custom_prov
                except Exception as p_err:
                    logger.warning(f"Could not register DB AI provider {p_rec.provider_name}: {p_err}")

            # 5. Run the 12-Stage Review Engine Pipeline
            engine_result = await self.pipeline.run(
                diff_text=diff_text,
                commit_sha=pr.head_sha,
                review_id=review.id,
                repository_id=repo.id,
                pull_request_id=pr.id,
                db=self.session,
            )

            # 6. Parse Diff & Validate Comment Positions
            parsed_diff = DiffParser.parse_diff(diff_text)
            inline_candidates, summary_only = GitHubReviewFormatter.validate_comment_positions(
                findings=engine_result.findings,
                parsed_diff=parsed_diff,
            )

            # 7. Apply Granular Repository Review Configuration Filters (Phase 7.5)
            # A. Path Exclusions
            ignore_patterns = [p.strip() for p in (config.ignore_paths or "").split(",") if p.strip()] if config else []
            # B. Category Filter
            enabled_cats = [c.strip().lower() for c in (config.enabled_categories or "").split(",") if c.strip()] if config and config.enabled_categories else None
            # C. Minimum Severity Filter
            min_sev = config.min_severity_to_comment if config else "low"
            min_rank = self.SEVERITY_ORDER.get(Severity(min_sev.lower()), 1)
            # D. Review Strictness Threshold
            strictness = (config.strictness_level if config else "balanced").lower()
            min_confidence = 0.50 if strictness == "strict" else (0.85 if strictness == "lenient" else 0.70)

            filtered_inline = []
            for f, line in inline_candidates:
                # Check path exclusions
                if any(fnmatch.fnmatch(f.file_path, pat) for pat in ignore_patterns):
                    continue
                # Check category enablement
                f_cat = f.category.value if hasattr(f.category, "value") else str(f.category)
                if enabled_cats and f_cat.lower() not in enabled_cats:
                    continue
                # Check minimum severity
                if self.SEVERITY_ORDER.get(f.severity, 3) < min_rank:
                    continue
                # Check strictness confidence threshold
                if f.confidence_score < min_confidence:
                    continue
                filtered_inline.append((f, line))

            # 8. Re-Review Deduplication & Resolved Issue Tracking
            existing_comments: List[Dict[str, Any]] = []
            if install_id:
                try:
                    existing_comments = await github_service.get_pull_request_comments(
                        installation_id=install_id,
                        owner=repo.owner_login,
                        repo=repo.name,
                        pr_number=pr.pr_number,
                    )
                except Exception as e:
                    logger.warning(f"Failed to fetch existing PR comments: {e}")

            existing_fingerprints = ReReviewTracker.extract_existing_fingerprints(existing_comments)
            new_inline_comments, suppressed_count = ReReviewTracker.filter_duplicate_inline_comments(
                candidate_comments=filtered_inline,
                existing_fingerprints=existing_fingerprints,
            )

            resolved_findings = await ReReviewTracker.track_resolved_findings(
                session=self.session,
                pull_request_id=pr.id,
                current_findings=engine_result.findings,
            )

            # 9. Format Comments and Review Summary
            comments_payload = [
                {
                    "path": f.file_path,
                    "line": line,
                    "side": "RIGHT",
                    "body": GitHubReviewFormatter.format_inline_comment(f),
                }
                for f, line in new_inline_comments
            ]

            summary_body = GitHubReviewFormatter.format_review_summary(
                summary=engine_result.summary,
                total_findings=len(engine_result.findings),
                inline_count=len(comments_payload),
                summary_only_findings=summary_only,
                resolved_findings=resolved_findings,
                pr_number=pr.pr_number,
                commit_sha=pr.head_sha,
                repo_name=repo.full_name,
            )

            # 10. Publish to GitHub (if authorized and enabled)
            published = False
            github_review_id: Optional[int] = None
            publish_allowed = (
                install_id is not None
                and (config is None or config.publish_comments_enabled)
                and (config is None or config.auto_review_enabled)
            )

            if publish_allowed and install_id:
                try:
                    gh_res = await github_service.create_pull_request_review(
                        installation_id=install_id,
                        owner=repo.owner_login,
                        repo=repo.name,
                        pr_number=pr.pr_number,
                        commit_sha=pr.head_sha,
                        body=summary_body,
                        comments=comments_payload,
                        event="COMMENT",
                    )
                    github_review_id = gh_res.get("id")
                    published = True
                    logger.info(
                        f"Published review to GitHub for PR #{pr.pr_number} "
                        f"(Review ID: {github_review_id}, Comments: {len(comments_payload)})"
                    )
                except Exception as e:
                    logger.error(f"Failed to publish review to GitHub API: {e}", exc_info=True)
                    # Don't fail the whole job if only GitHub API submission had issues; record error
                    job.error_message = f"GitHub API error: {str(e)}"

            # 11. Finalize Check Run and Commit Status
            if install_id:
                try:
                    has_blocking = any(
                        f.severity in (Severity.CRITICAL, Severity.HIGH)
                        for f in engine_result.findings
                    )
                    conclusion = "failure" if has_blocking else "success"
                    state = "failure" if has_blocking else "success"
                    desc = (
                        f"REVORA detected {len(engine_result.findings)} issue(s) (Blocking Critical/High findings)."
                        if has_blocking
                        else f"REVORA checks passed ({len(engine_result.findings)} non-blocking issue(s))."
                    )

                    if check_run_id:
                        await github_service.update_check_run(
                            installation_id=install_id,
                            owner=repo.owner_login,
                            repo=repo.name,
                            check_run_id=check_run_id,
                            status="completed",
                            conclusion=conclusion,
                            output={
                                "title": f"REVORA Review: {conclusion.upper()}",
                                "summary": desc,
                            },
                        )
                    await github_service.create_commit_status(
                        installation_id=install_id,
                        owner=repo.owner_login,
                        repo=repo.name,
                        commit_sha=pr.head_sha,
                        state=state,
                        description=desc,
                    )
                except Exception as e:
                    logger.warning(f"Failed to finalize check run or commit status: {e}")

            # 12. Finalize Job and Review state in DB
            job.status = "completed"
            job.completed_at = datetime.now(timezone.utc)
            review.status = "completed"
            if github_review_id:
                review.github_review_id = github_review_id
            await self.session.commit()

            return {
                "status": "completed",
                "job_id": job.id,
                "review_id": review.id,
                "github_review_id": github_review_id,
                "total_findings": len(engine_result.findings),
                "inline_published": len(comments_payload),
                "duplicates_suppressed": suppressed_count,
                "resolved_findings_count": len(resolved_findings),
                "published_to_github": published,
            }

        except Exception as exc:
            logger.error(f"Review job {job_id} failed: {exc}", exc_info=True)
            job.status = "failed"
            job.error_message = str(exc)
            review.status = "failed"
            await self.session.commit()
            raise
