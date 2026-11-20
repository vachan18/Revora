"""GitHub Review Publisher Service.

Orchestrates automated code reviews for GitHub pull requests, maps findings to
diff lines, eliminates duplicate comments across re-reviews, tracks resolved issues,
and publishes structured review results through the GitHub Pull Requests Reviews API.
"""

import fnmatch
import uuid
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
from app.models.review_publication import ReviewPublication
from app.review_engine.github_formatter import GitHubReviewFormatter
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.re_review_tracker import ReReviewTracker
from app.review_engine.schemas import Severity
from app.services import review_job_runner as runner

REVIEW_MARKER_PREFIX = "<!-- revora-review:"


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

    # -- publication ledger (idempotent GitHub output) -------------------------------------------

    async def _get_publication(self, review_id: str, kind: str) -> Optional[ReviewPublication]:
        return (
            await self.session.execute(
                select(ReviewPublication)
                .where(ReviewPublication.review_id == review_id, ReviewPublication.kind == kind)
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()

    async def _set_publication(
        self, review_id: str, kind: str, state: str, external_id: Optional[int] = None
    ) -> None:
        pub = await self._get_publication(review_id, kind)
        if pub is None:
            pub = ReviewPublication(review_id=review_id, kind=kind)
            self.session.add(pub)
        pub.state = state
        if external_id is not None:
            pub.external_id = external_id
        await self.session.commit()

    async def _find_published_review(
        self, install_id: int, owner: str, repo_name: str, pr_number: int, review_id: str
    ) -> Optional[int]:
        """Find a review already posted for this REVORA review (crash between GitHub POST and ledger write)."""
        marker = f"{REVIEW_MARKER_PREFIX}{review_id} -->"
        reviews = await github_service.get_pull_request_reviews(
            installation_id=install_id, owner=owner, repo=repo_name, pr_number=pr_number
        )
        if not isinstance(reviews, list):
            return None
        for existing in reviews:
            if isinstance(existing, dict) and marker in (existing.get("body") or ""):
                return existing.get("id")
        return None

    async def execute_review_job(
        self,
        job_id: str,
        worker_id: Optional[str] = None,
        ignore_backoff: bool = False,
    ) -> Dict[str, Any]:
        """Claim and execute a review job end-to-end, publishing results to GitHub at most once.

        Safe under duplicate delivery: only one caller can claim the job, and GitHub output is
        recorded in a per-review publication ledger so retries never re-post it.
        """
        worker_id = worker_id or f"inline-{uuid.uuid4().hex[:12]}"
        stmt = (
            select(ReviewJob, PullRequest, Repository, Review)
            .join(PullRequest, ReviewJob.pull_request_id == PullRequest.id)
            .join(Repository, ReviewJob.repository_id == Repository.id)
            .join(Review, ReviewJob.review_id == Review.id)
            .where(ReviewJob.id == job_id)
            .execution_options(populate_existing=True)
        )
        if (await self.session.execute(stmt)).first() is None:
            raise RevoraException(f"ReviewJob {job_id} not found", status_code=404)

        # 1. Atomically claim the job (queued -> processing). Duplicate deliveries lose here.
        if not await runner.claim(self.session, job_id, worker_id, ignore_backoff=ignore_backoff):
            current = (
                await self.session.execute(
                    select(ReviewJob.status).where(ReviewJob.id == job_id).execution_options(populate_existing=True)
                )
            ).scalar_one()
            logger.info("review_job_skipped job_id=%s job_status=%s", job_id, current)
            return {"status": "skipped", "job_id": job_id, "job_status": current, "reason": "not_claimable"}

        job, pr, repo, review = (await self.session.execute(stmt)).first()
        review.status = "in_progress"
        await self.session.commit()

        # Plain values captured now: the session is rolled back on failure, which expires ORM objects.
        review_id = review.id
        organization_id = repo.organization_id
        repo_id = repo.id
        repo_full_name = repo.full_name
        repo_owner = repo.owner_login
        repo_name = repo.name
        pr_id = pr.id
        pr_number = pr.pr_number
        head_sha = pr.head_sha
        install_id: Optional[int] = None
        check_run_id: Optional[int] = None

        # Dispatch review started notification
        try:
            if repo.organization_id:
                from app.services.notification_service import NotificationService

                notif_svc = NotificationService(self.session)
                await notif_svc.notify_organization_members(
                    organization_id=repo.organization_id,
                    event_type="pr.review_started",
                    category="pull_request",
                    severity="low",
                    title=f"Review Started: PR #{pr.pr_number}",
                    message=f"Automated security and code intelligence review started for PR #{pr.pr_number} in {repo.full_name}.",
                    repository_id=repo.id,
                    pull_request_id=pr.id,
                    source_module="review_engine",
                    action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                    idempotency_key_prefix=f"review_started_{review.id}",
                )
        except Exception as notif_err:
            logger.warning("Failed to dispatch review started notification: %s", notif_err)

        try:
            # 2. Resolve GitHub App Installation ID
            if repo.installation_id:
                i_stmt = select(GitHubInstallation).where(GitHubInstallation.id == repo.installation_id)
                i_res = await self.session.execute(i_stmt)
                install = i_res.scalar_one_or_none()
                if install and install.is_active:
                    install_id = install.installation_id

            # Reuse the check run from a previous attempt instead of creating a new one per retry.
            if install_id:
                check_pub = await self._get_publication(review_id, "check_run")
                if check_pub is not None and check_pub.state == "published" and check_pub.external_id:
                    check_run_id = check_pub.external_id
                else:
                    try:
                        cr = await github_service.create_check_run(
                            installation_id=install_id,
                            owner=repo_owner,
                            repo=repo_name,
                            name="revora/security-review",
                            head_sha=head_sha,
                            status="in_progress",
                            output={
                                "title": "Review in Progress",
                                "summary": "REVORA automated security and code intelligence review in progress.",
                            },
                        )
                        check_run_id = cr.get("id")
                        if check_run_id:
                            await self._set_publication(review_id, "check_run", "published", check_run_id)
                        await github_service.create_commit_status(
                            installation_id=install_id,
                            owner=repo_owner,
                            repo=repo_name,
                            commit_sha=head_sha,
                            state="pending",
                            description="REVORA analysis in progress...",
                        )
                    except Exception as e:
                        logger.warning("Could not initialize check run or commit status: %s", type(e).__name__)

            await runner.heartbeat(self.session, job_id, worker_id)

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
                logger.info(f"No diff available for PR #{pr_number}. Marking review completed with 0 findings.")
                review.status = "completed"
                review.summary = "No diff changes found to analyze."
                if not await runner.complete(self.session, job_id, worker_id):
                    await self.session.rollback()
                    return {"status": "lease_lost", "job_id": job_id}
                return {"status": "completed", "total_findings": 0, "published": False}

            await runner.heartbeat(self.session, job_id, worker_id)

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

            await runner.heartbeat(self.session, job_id, worker_id)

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
            enabled_cats = (
                [c.strip().lower() for c in (config.enabled_categories or "").split(",") if c.strip()]
                if config and config.enabled_categories
                else None
            )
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
                review_pub = await self._get_publication(review_id, "review")
                if review_pub is not None and review_pub.state == "published":
                    # A previous attempt already posted this review; never post it twice.
                    github_review_id = review_pub.external_id
                    published = True
                    logger.info("review_publish_skipped review_id=%s reason=already_published", review_id)
                else:
                    try:
                        if review_pub is not None:
                            # A previous attempt started posting but did not record the result (crash or
                            # lost response). Look for the review on GitHub before posting again.
                            found_id = await self._find_published_review(
                                install_id, repo_owner, repo_name, pr_number, review_id
                            )
                            if found_id:
                                await self._set_publication(review_id, "review", "published", found_id)
                                github_review_id = found_id
                                published = True
                        if not published:
                            await self._set_publication(review_id, "review", "pending")
                            gh_res = await github_service.create_pull_request_review(
                                installation_id=install_id,
                                owner=repo_owner,
                                repo=repo_name,
                                pr_number=pr_number,
                                commit_sha=head_sha,
                                body=f"{summary_body}\n\n{REVIEW_MARKER_PREFIX}{review_id} -->",
                                comments=comments_payload,
                                event="COMMENT",
                            )
                            github_review_id = gh_res.get("id")
                            published = True
                            await self._set_publication(review_id, "review", "published", github_review_id)
                            logger.info(
                                "review_published review_id=%s pr_number=%s comments=%s",
                                review_id,
                                pr_number,
                                len(comments_payload),
                            )
                    except Exception as e:
                        logger.error("Failed to publish review to GitHub API: %s", type(e).__name__)
                        # Retryable: the ledger guarantees a retry cannot duplicate the review.
                        raise runner.PublishError("publish failed") from e

            # 11. Finalize Check Run and Commit Status
            if install_id:
                try:
                    has_blocking = any(f.severity in (Severity.CRITICAL, Severity.HIGH) for f in engine_result.findings)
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

            # 12. Finalize Job and Review state in one transaction, only if this worker still owns the lease.
            review.status = "completed"
            if github_review_id:
                review.github_review_id = github_review_id
            if not await runner.complete(self.session, job_id, worker_id):
                await self.session.rollback()
                logger.warning("review_job_lease_lost job_id=%s", job_id)
                return {"status": "lease_lost", "job_id": job_id}

            # 13. Dispatch Review Lifecycle & Security Finding Notifications
            try:
                if repo.organization_id:
                    from app.services.notification_service import NotificationService

                    notif_svc = NotificationService(self.session)
                    has_blocking = any(f.severity in (Severity.CRITICAL, Severity.HIGH) for f in engine_result.findings)

                    # A. Review Gate Outcome Notification
                    if has_blocking:
                        await notif_svc.notify_organization_members(
                            organization_id=repo.organization_id,
                            event_type="security.gate_blocked",
                            category="security",
                            severity="critical",
                            title=f"Security Gate Blocked: PR #{pr.pr_number}",
                            message=f"Automated review blocked PR #{pr.pr_number} in {repo.full_name} due to {len(engine_result.findings)} finding(s) with Critical/High severity.",
                            repository_id=repo.id,
                            pull_request_id=pr.id,
                            source_module="review_engine",
                            action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                            idempotency_key_prefix=f"review_gate_blocked_{review.id}",
                        )
                    else:
                        await notif_svc.notify_organization_members(
                            organization_id=repo.organization_id,
                            event_type="pr.review_completed",
                            category="pull_request",
                            severity="low",
                            title=f"Review Completed: PR #{pr.pr_number}",
                            message=f"Automated review passed for PR #{pr.pr_number} in {repo.full_name} with {len(engine_result.findings)} finding(s). All quality gates passed.",
                            repository_id=repo.id,
                            pull_request_id=pr.id,
                            source_module="review_engine",
                            action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                            idempotency_key_prefix=f"review_completed_{review.id}",
                        )

                    # B. Security Findings Notifications (Secrets, Critical, High)
                    emitted_findings = 0
                    for f in engine_result.findings:
                        if emitted_findings >= 10:
                            break
                        f_title = f.title or "Security Issue"
                        f_path = f.file_path or "unknown"
                        f_line = f.line_start or 1
                        is_secret = (
                            getattr(f, "security_category", None) == "sensitive_data"
                            or "secret" in f_title.lower()
                            or "secret" in (getattr(f, "rule_id", None) or "").lower()
                            or "credential" in f_title.lower()
                            or "token" in f_title.lower()
                            or "api_key" in f_title.lower()
                        )

                        if is_secret:
                            await notif_svc.notify_organization_members(
                                organization_id=repo.organization_id,
                                event_type="security.secret_exposed",
                                category="security",
                                severity="critical",
                                title=f"Secret Exposed: {f_path}:{f_line}",
                                message=f"Secret or credential detected in {f_path}:{f_line} in PR #{pr.pr_number}: {f_title}",
                                repository_id=repo.id,
                                pull_request_id=pr.id,
                                finding_id=getattr(f, "finding_id", None),
                                source_module="security_scanner",
                                action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                                idempotency_key_prefix=f"finding_secret_{review.id}_{f_path}_{f_line}",
                            )
                            emitted_findings += 1
                        elif f.severity == Severity.CRITICAL:
                            await notif_svc.notify_organization_members(
                                organization_id=repo.organization_id,
                                event_type="security.critical_finding",
                                category="security",
                                severity="critical",
                                title=f"Critical Security Finding: {f_path}:{f_line}",
                                message=f"Critical security finding in {f_path}:{f_line} in PR #{pr.pr_number}: {f_title}",
                                repository_id=repo.id,
                                pull_request_id=pr.id,
                                finding_id=getattr(f, "finding_id", None),
                                source_module="security_scanner",
                                action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                                idempotency_key_prefix=f"finding_critical_{review.id}_{f_path}_{f_line}",
                            )
                            emitted_findings += 1
                        elif f.severity == Severity.HIGH:
                            await notif_svc.notify_organization_members(
                                organization_id=repo.organization_id,
                                event_type="security.high_finding",
                                category="security",
                                severity="high",
                                title=f"High Security Finding: {f_path}:{f_line}",
                                message=f"High severity issue in {f_path}:{f_line} in PR #{pr.pr_number}: {f_title}",
                                repository_id=repo.id,
                                pull_request_id=pr.id,
                                finding_id=getattr(f, "finding_id", None),
                                source_module="security_scanner",
                                action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                                idempotency_key_prefix=f"finding_high_{review.id}_{f_path}_{f_line}",
                            )
                            emitted_findings += 1

                    # C. Resolved Findings Notifications
                    for rf in resolved_findings[:5]:
                        rf_path = getattr(rf, "file_path", "unknown")
                        rf_line = getattr(rf, "line_number", 1)
                        rf_id = getattr(rf, "id", None)
                        await notif_svc.notify_organization_members(
                            organization_id=repo.organization_id,
                            event_type="security.finding_resolved",
                            category="security",
                            severity="low",
                            title=f"Finding Resolved: {rf_path}:{rf_line}",
                            message=f"Previous security finding in {rf_path}:{rf_line} was resolved on re-review of PR #{pr.pr_number}.",
                            repository_id=repo.id,
                            pull_request_id=pr.id,
                            finding_id=rf_id,
                            source_module="security_scanner",
                            action_url=f"/repositories/{repo.id}/pulls/{pr.id}",
                            idempotency_key_prefix=f"finding_resolved_{review.id}_{rf_id}",
                        )
            except Exception as notif_err:
                logger.warning("Failed to dispatch review completion/findings notifications: %s", notif_err)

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
            failure = runner.classify_failure(exc)
            logger.error(
                "review_job_failed job_id=%s code=%s error_type=%s", job_id, failure.code, type(exc).__name__
            )
            outcome = await runner.record_failure(self.session, job_id, worker_id, failure)
            if outcome in ("failed", "dead_letter"):
                await self._finalize_failed_github_state(install_id, repo_owner, repo_name, head_sha, check_run_id)
                await self._notify_failure(
                    organization_id, repo_id, repo_full_name, pr_id, pr_number, review_id, job_id, failure.message
                )
            elif outcome is None:
                logger.warning("review_job_lease_lost job_id=%s during failure handling", job_id)
            raise

    async def _finalize_failed_github_state(
        self,
        install_id: Optional[int],
        owner: str,
        repo_name: str,
        head_sha: str,
        check_run_id: Optional[int],
    ) -> None:
        """Do not leave a check run stuck 'in_progress' on GitHub once a job is terminally failed."""
        if not install_id:
            return
        try:
            if check_run_id:
                await github_service.update_check_run(
                    installation_id=install_id,
                    owner=owner,
                    repo=repo_name,
                    check_run_id=check_run_id,
                    status="completed",
                    conclusion="neutral",
                    output={
                        "title": "REVORA Review: could not complete",
                        "summary": "The automated review could not be completed. It can be re-triggered from REVORA.",
                    },
                )
            await github_service.create_commit_status(
                installation_id=install_id,
                owner=owner,
                repo=repo_name,
                commit_sha=head_sha,
                state="error",
                description="REVORA review could not be completed.",
            )
        except Exception as e:
            logger.warning("Failed to finalize GitHub state for failed review: %s", type(e).__name__)

    async def _notify_failure(
        self,
        organization_id: Optional[str],
        repo_id: str,
        repo_full_name: str,
        pr_id: str,
        pr_number: int,
        review_id: str,
        job_id: str,
        safe_message: str,
    ) -> None:
        try:
            if not organization_id:
                return
            from app.services.notification_service import NotificationService

            notif_svc = NotificationService(self.session)
            await notif_svc.notify_organization_members(
                organization_id=organization_id,
                event_type="pr.review_failed",
                category="pull_request",
                severity="high",
                title=f"Review Failed: PR #{pr_number}",
                message=f"Automated review failed for PR #{pr_number} in {repo_full_name}: {safe_message}",
                repository_id=repo_id,
                pull_request_id=pr_id,
                source_module="review_engine",
                action_url=f"/repositories/{repo_id}/pulls/{pr_id}",
                idempotency_key_prefix=f"review_failed_{review_id}_{job_id}",
            )
        except Exception as notif_err:
            logger.warning("Failed to dispatch review failed notification: %s", type(notif_err).__name__)
