"""GitHub Review Publisher Service.

Orchestrates automated code reviews for GitHub pull requests, maps findings to
diff lines, eliminates duplicate comments across re-reviews, tracks resolved issues,
and publishes structured review results through the GitHub Pull Requests Reviews API.
"""

import asyncio
import fnmatch
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.core.sanitizer import sanitize_log_value
from app.integrations.github import github_service
from app.models.finding_identity import FindingIdentity
from app.models.github_installation import GitHubInstallation
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_configuration import ReviewConfiguration
from app.models.review_finding import ReviewFinding
from app.models.review_job import ReviewJob
from app.models.review_publication import ReviewPublication
from app.review_engine.finding_identity import assign_fingerprints
from app.review_engine.github_formatter import GitHubReviewFormatter
from app.review_engine.parser.diff_parser import DiffParser
from app.review_engine.pipeline import ReviewPipeline
from app.review_engine.re_review_tracker import (
    SCOPE_FULL,
    SCOPE_INCREMENTAL,
    STATE_NEW,
    STATE_REOPENED,
    FindingReconciler,
    ReconciliationResult,
    ReReviewTracker,
    ReviewScope,
    SupersededReviewError,
)
from app.review_engine.schemas import EngineFinding, ReviewEngineResult, ReviewSummary, Severity
from app.review_engine.telemetry import (
    OP_REVIEW,
    AICallScope,
    ai_call_scope,
    persist_ai_calls,
    record_cache_hit,
)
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

    # -- incremental re-review helpers (Issue #115) ------------------------------------------------

    async def _reload_review(self, review_id: str) -> Review:
        review = await self.session.get(Review, review_id, populate_existing=True)
        if review is None:
            raise RevoraException(f"Review {review_id} not found", status_code=404)
        return review

    async def _cancel_superseded(
        self, job_id: str, worker_id: str, review: Review, lease: Optional[runner.LeaseKeeper] = None
    ) -> Dict[str, Any]:
        if lease is not None:
            await lease.stop()
        review.status = "superseded"
        if not await runner.cancel(self.session, job_id, worker_id, code="superseded"):
            await self.session.rollback()
            return {"status": "lease_lost", "job_id": job_id}
        logger.info("review_job_superseded job_id=%s review_id=%s", sanitize_log_value(job_id), review.id)
        return {"status": "superseded", "job_id": job_id, "review_id": review.id}

    async def _register_providers(self, organization_id: Optional[str]) -> None:
        """Register the organization's configured AI providers with the pipeline's failover router."""
        from app.models.ai_provider import AIProvider
        from app.review_engine.providers.factory import get_ai_provider

        ai_prov_stmt = select(AIProvider).where(AIProvider.is_active.is_(True))
        if organization_id:
            ai_prov_stmt = ai_prov_stmt.where(AIProvider.organization_id == organization_id)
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
                logger.warning("Could not register DB AI provider %s: %s", p_rec.provider_name, type(p_err).__name__)

    async def _determine_scope(
        self, install_id: Optional[int], owner: str, repo_name: str, review: Review
    ) -> ReviewScope:
        """Incremental scope = files changed since the last reconciled review; full review otherwise.

        Falls back to a full review on the first review, without GitHub access, when history was
        rewritten (force-push: the base is no longer an ancestor), when the comparison fails, or when
        the change set exceeds the diff bounds.
        """
        base = (
            await self.session.execute(
                select(Review)
                .where(
                    Review.pull_request_id == review.pull_request_id,
                    Review.id != review.id,
                    Review.commit_sha != review.commit_sha,
                    Review.reconciled_at.is_not(None),
                )
                .order_by(Review.reconciled_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if base is None or not install_id:
            return ReviewScope(mode=SCOPE_FULL)

        base_review_id, base_sha = base.id, base.commit_sha
        try:
            comparison = await github_service.compare_commits(
                installation_id=install_id, owner=owner, repo=repo_name, base_sha=base_sha, head_sha=review.commit_sha
            )
        except Exception as exc:
            logger.warning("compare_commits_failed review_id=%s error=%s; full review", review.id, type(exc).__name__)
            return ReviewScope(mode=SCOPE_FULL, base_review_id=base_review_id, base_commit_sha=base_sha)

        if comparison.get("status") not in ("ahead", "identical"):
            logger.info(
                "history_rewritten review_id=%s compare_status=%s; full review", review.id, comparison.get("status")
            )
            return ReviewScope(mode=SCOPE_FULL, base_review_id=base_review_id, base_commit_sha=base_sha)

        files = comparison.get("files") or []
        if len(files) > settings.MAX_DIFF_FILES:
            return ReviewScope(mode=SCOPE_FULL, base_review_id=base_review_id, base_commit_sha=base_sha)

        reviewed: set = set()
        removed: set = set()
        renames: Dict[str, str] = {}
        for f in files:
            name = f.get("filename")
            if not name:
                continue
            if f.get("status") == "removed":
                removed.add(name)
                continue
            reviewed.add(name)
            previous = f.get("previous_filename")
            if previous and previous != name:
                renames[name] = previous
                removed.add(previous)
        return ReviewScope(
            mode=SCOPE_INCREMENTAL,
            reviewed_paths=reviewed,
            removed_paths=removed,
            renames=renames,
            base_review_id=base_review_id,
            base_commit_sha=base_sha,
        )

    async def _empty_engine_result(self, review_id: str, commit_sha: str) -> ReviewEngineResult:
        """Result for an incremental review with nothing to analyse; clears this review's own findings."""
        await self.session.execute(delete(ReviewFinding).where(ReviewFinding.review_id == review_id))
        await self.session.commit()
        return ReviewEngineResult(
            review_id=review_id,
            commit_sha=commit_sha,
            findings=[],
            summary=ReviewSummary(summary_markdown="No files changed since the last review needed analysis."),
        )

    @staticmethod
    def _dump_snapshot(outcome: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "version": 1,
            "engine_result": outcome["engine_result"].model_dump(mode="json"),
            "reconciliation": outcome["reconciliation"].to_dict(),
            "inline_lines": outcome["inline_lines"],
            "summary_only": outcome["summary_only"],
            "scope": outcome["scope"],
        }

    @staticmethod
    def _load_snapshot(snapshot: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "engine_result": ReviewEngineResult.model_validate(snapshot["engine_result"]),
            "reconciliation": ReconciliationResult.from_dict(snapshot.get("reconciliation") or {}),
            "inline_lines": {k: int(v) for k, v in (snapshot.get("inline_lines") or {}).items()},
            "summary_only": list(snapshot.get("summary_only") or []),
            "scope": dict(snapshot.get("scope") or {}),
        }

    def _apply_config_filters(
        self, inline_candidates: List[Tuple[EngineFinding, int]], config: Optional[ReviewConfiguration]
    ) -> List[Tuple[EngineFinding, int]]:
        """Apply repository path, category, severity, and strictness filters to inline comments."""
        ignore_patterns = [p.strip() for p in (config.ignore_paths or "").split(",") if p.strip()] if config else []
        enabled_cats = (
            [c.strip().lower() for c in (config.enabled_categories or "").split(",") if c.strip()]
            if config and config.enabled_categories
            else None
        )
        min_sev = config.min_severity_to_comment if config else "low"
        min_rank = self.SEVERITY_ORDER.get(Severity(min_sev.lower()), 1)
        strictness = (config.strictness_level if config else "balanced").lower()
        min_confidence = 0.50 if strictness == "strict" else (0.85 if strictness == "lenient" else 0.70)

        filtered: List[Tuple[EngineFinding, int]] = []
        for f, line in inline_candidates:
            if any(fnmatch.fnmatch(f.file_path, pat) for pat in ignore_patterns):
                continue
            f_cat = f.category.value if hasattr(f.category, "value") else str(f.category)
            if enabled_cats and f_cat.lower() not in enabled_cats:
                continue
            if self.SEVERITY_ORDER.get(Severity(f.severity), 3) < min_rank:
                continue
            if f.confidence_score < min_confidence:
                continue
            filtered.append((f, line))
        return filtered

    async def _has_legacy_reviews(self, pr_id: str, review_id: str) -> bool:
        """True when the PR has reviews published to GitHub before finding identities existed.

        Only a review that actually posted (``github_review_id`` set) can have left legacy comment markers;
        a completed-but-unreconciled review that published nothing (e.g. no diff) does not count.
        """
        legacy = (
            await self.session.execute(
                select(Review.id)
                .where(
                    Review.pull_request_id == pr_id,
                    Review.id != review_id,
                    Review.reconciled_at.is_(None),
                    Review.github_review_id.is_not(None),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        return legacy is not None

    async def _drop_legacy_duplicates(
        self,
        install_id: int,
        owner: str,
        repo_name: str,
        pr_number: int,
        candidates: List[Tuple[EngineFinding, int]],
    ) -> Tuple[List[Tuple[EngineFinding, int]], int]:
        """Skip findings already commented on by a pre-#115 review.

        If existing comments cannot be listed, post no inline comments for this run (the summary still
        lists them) rather than risk duplicating comments.
        """
        try:
            existing = await github_service.get_pull_request_comments(
                installation_id=install_id, owner=owner, repo=repo_name, pr_number=pr_number
            )
        except Exception as exc:
            logger.warning("legacy_comment_scan_failed pr_number=%s error=%s", pr_number, type(exc).__name__)
            return [], len(candidates)
        markers = ReReviewTracker.extract_existing_fingerprints(existing)
        kept = [
            (f, line)
            for f, line in candidates
            if GitHubReviewFormatter.legacy_fingerprint(f) not in markers and (f.fingerprint or "") not in markers
        ]
        return kept, len(candidates) - len(kept)

    async def _capture_comment_ids(
        self, install_id: int, owner: str, repo_name: str, pr_number: int, pr_id: str, github_review_id: int
    ) -> None:
        """Record the GitHub comment id of each identity commented on by this review (dedupe + resolution)."""
        try:
            comments = await github_service.list_review_comments(
                installation_id=install_id, owner=owner, repo=repo_name, pr_number=pr_number, review_id=github_review_id
            )
        except Exception as exc:
            logger.warning("comment_id_capture_failed review=%s error=%s", github_review_id, type(exc).__name__)
            return
        ids_by_fp: Dict[str, int] = {}
        for c in comments:
            match = ReReviewTracker.FINGERPRINT_REGEX.search(c.get("body") or "")
            if match and c.get("id"):
                ids_by_fp[match.group(1).strip()] = int(c["id"])
        if not ids_by_fp:
            return
        identities = (
            await self.session.execute(
                select(FindingIdentity).where(
                    FindingIdentity.pull_request_id == pr_id,
                    FindingIdentity.fingerprint.in_(list(ids_by_fp)),
                    FindingIdentity.github_comment_id.is_(None),
                )
            )
        ).scalars()
        for ident in identities:
            ident.github_comment_id = ids_by_fp[ident.fingerprint]
            await self.session.execute(
                update(ReviewFinding)
                .where(ReviewFinding.identity_id == ident.id, ReviewFinding.github_comment_id.is_(None))
                .values(github_comment_id=ident.github_comment_id)
            )
        await self.session.commit()

    async def _resolve_fixed_threads(
        self,
        install_id: int,
        owner: str,
        repo_name: str,
        pr_number: int,
        commit_sha: str,
        resolved: List[Dict[str, Any]],
    ) -> None:
        """Reply "resolved" on each fixed finding's comment thread and resolve the thread (best-effort).

        Progress is stored per identity (``github_resolution_state``) so a retry never replies twice.
        Failures are logged and never fail the review.
        """
        identity_ids = [r["identity_id"] for r in resolved if r.get("identity_id")]
        if not identity_ids:
            return
        identities = (
            await self.session.execute(
                select(FindingIdentity).where(
                    FindingIdentity.id.in_(identity_ids),
                    FindingIdentity.status == "resolved",
                    FindingIdentity.github_comment_id.is_not(None),
                    FindingIdentity.github_resolution_state.in_(("none", "replied")),
                )
            )
        ).scalars().all()
        short_sha = commit_sha[:8]
        for ident in identities:
            comment_id = ident.github_comment_id
            if comment_id is None:
                continue
            try:
                if ident.github_resolution_state == "none":
                    await github_service.reply_to_review_comment(
                        installation_id=install_id,
                        owner=owner,
                        repo=repo_name,
                        pr_number=pr_number,
                        comment_id=comment_id,
                        body=f"✅ Resolved in `{short_sha}`. REVORA no longer detects this issue.",
                    )
                    ident.github_resolution_state = "replied"
                    await self.session.commit()
                thread_id = ident.github_thread_node_id or await github_service.find_review_thread_id(
                    installation_id=install_id, owner=owner, repo=repo_name, pr_number=pr_number, comment_id=comment_id
                )
                if thread_id:
                    ident.github_thread_node_id = thread_id
                    if await github_service.resolve_review_thread(installation_id=install_id, thread_id=thread_id):
                        ident.github_resolution_state = "resolved"
                await self.session.commit()
            except Exception as exc:
                logger.warning(
                    "thread_resolution_failed identity_id=%s error=%s", ident.id, type(exc).__name__
                )
                ident.github_resolution_state = "failed" if ident.github_resolution_state == "none" else ident.github_resolution_state
                await self.session.commit()

    async def _count_open_blocking(self, pr_id: str) -> int:
        return int(
            (
                await self.session.execute(
                    select(func.count(FindingIdentity.id)).where(
                        FindingIdentity.pull_request_id == pr_id,
                        FindingIdentity.status == "open",
                        FindingIdentity.severity.in_(("critical", "high")),
                    )
                )
            ).scalar_one()
        )

    async def _count_open(self, pr_id: str) -> int:
        return int(
            (
                await self.session.execute(
                    select(func.count(FindingIdentity.id)).where(
                        FindingIdentity.pull_request_id == pr_id, FindingIdentity.status == "open"
                    )
                )
            ).scalar_one()
        )

    async def _notify_review_outcome(
        self,
        *,
        organization_id: Optional[str],
        repo_id: str,
        repo_full_name: str,
        pr_id: str,
        pr_number: int,
        review_id: str,
        has_blocking: bool,
        open_blocking: int,
        findings: List[EngineFinding],
        resolved: List[Dict[str, Any]],
        total_findings: int,
    ) -> None:
        """Review outcome, new-finding, and resolved-finding notifications. Never fails the review."""
        if not organization_id:
            return
        try:
            from app.services.notification_service import NotificationService

            notif_svc = NotificationService(self.session)
            action_url = f"/repositories/{repo_id}/pulls/{pr_id}"

            # A. Review Gate Outcome Notification
            if has_blocking:
                await notif_svc.notify_organization_members(
                    organization_id=organization_id,
                    event_type="security.gate_blocked",
                    category="security",
                    severity="critical",
                    title=f"Security Gate Blocked: PR #{pr_number}",
                    message=f"Automated review blocked PR #{pr_number} in {repo_full_name}: {open_blocking} open finding(s) with Critical/High severity.",
                    repository_id=repo_id,
                    pull_request_id=pr_id,
                    source_module="review_engine",
                    action_url=action_url,
                    idempotency_key_prefix=f"review_gate_blocked_{review_id}",
                )
            else:
                await notif_svc.notify_organization_members(
                    organization_id=organization_id,
                    event_type="pr.review_completed",
                    category="pull_request",
                    severity="low",
                    title=f"Review Completed: PR #{pr_number}",
                    message=f"Automated review passed for PR #{pr_number} in {repo_full_name} with {total_findings} finding(s). All quality gates passed.",
                    repository_id=repo_id,
                    pull_request_id=pr_id,
                    source_module="review_engine",
                    action_url=action_url,
                    idempotency_key_prefix=f"review_completed_{review_id}",
                )

            # B. Security Findings Notifications (Secrets, Critical, High) for new or reopened findings only.
            emitted_findings = 0
            for f in findings:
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
                    event_type, severity, title, prefix = (
                        "security.secret_exposed",
                        "critical",
                        f"Secret Exposed: {f_path}:{f_line}",
                        "finding_secret",
                    )
                    message = f"Secret or credential detected in {f_path}:{f_line} in PR #{pr_number}: {f_title}"
                elif f.severity == Severity.CRITICAL:
                    event_type, severity, title, prefix = (
                        "security.critical_finding",
                        "critical",
                        f"Critical Security Finding: {f_path}:{f_line}",
                        "finding_critical",
                    )
                    message = f"Critical security finding in {f_path}:{f_line} in PR #{pr_number}: {f_title}"
                elif f.severity == Severity.HIGH:
                    event_type, severity, title, prefix = (
                        "security.high_finding",
                        "high",
                        f"High Security Finding: {f_path}:{f_line}",
                        "finding_high",
                    )
                    message = f"High severity issue in {f_path}:{f_line} in PR #{pr_number}: {f_title}"
                else:
                    continue
                await notif_svc.notify_organization_members(
                    organization_id=organization_id,
                    event_type=event_type,
                    category="security",
                    severity=severity,
                    title=title,
                    message=message,
                    repository_id=repo_id,
                    pull_request_id=pr_id,
                    finding_id=getattr(f, "finding_id", None),
                    source_module="security_scanner",
                    action_url=action_url,
                    idempotency_key_prefix=f"{prefix}_{review_id}_{f_path}_{f_line}",
                )
                emitted_findings += 1

            # C. Resolved Findings Notifications
            for rf in resolved[:5]:
                rf_path = rf.get("file_path") or "unknown"
                rf_line = rf.get("line_start") or 1
                rf_id = rf.get("identity_id")
                await notif_svc.notify_organization_members(
                    organization_id=organization_id,
                    event_type="security.finding_resolved",
                    category="security",
                    severity="low",
                    title=f"Finding Resolved: {rf_path}:{rf_line}",
                    message=f"Previous finding '{rf.get('title', 'Issue')}' in {rf_path}:{rf_line} was resolved on re-review of PR #{pr_number}.",
                    repository_id=repo_id,
                    pull_request_id=pr_id,
                    source_module="security_scanner",
                    action_url=action_url,
                    idempotency_key_prefix=f"finding_resolved_{review_id}_{rf_id}",
                )
        except Exception as notif_err:
            logger.warning("Failed to dispatch review completion/findings notifications: %s", type(notif_err).__name__)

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
            logger.info("review_job_skipped job_id=%s job_status=%s", sanitize_log_value(job_id), current)
            return {"status": "skipped", "job_id": job_id, "job_status": current, "reason": "not_claimable"}

        # Keep the (short) lease alive from a background task for as long as this worker runs the job (Issue #183).
        lease = runner.LeaseKeeper(job_id, worker_id, session_factory=self._lease_session_factory())
        async with lease:
            try:
                return await self._execute_claimed_job(job_id, worker_id, stmt, lease)
            except asyncio.CancelledError:
                timeout_exc = lease.timeout_exc
                if not lease.lost and timeout_exc is None:
                    raise  # a genuine cancellation, not one the lease keeper caused
                runner.uncancel_current_task()
                try:
                    await self.session.rollback()
                except Exception as rollback_err:  # a query interrupted mid-flight can leave the connection unusable
                    logger.warning("review_job_rollback_failed error_type=%s", type(rollback_err).__name__)
                if lease.lost:
                    # Another worker owns the job now; its state is not ours to change.
                    logger.warning("review_job_lease_lost job_id=%s", sanitize_log_value(job_id))
                    return {"status": "lease_lost", "job_id": job_id}
                if timeout_exc is None:  # unreachable: not lost, so the keeper timed out
                    raise
                # Soft time limit hit before the main failure handler was reached.
                await lease.stop()
                await runner.record_failure(self.session, job_id, worker_id, runner.failure_for_code("timeout"))
                raise timeout_exc from None

    def _lease_session_factory(self) -> async_sessionmaker:
        """Sessions for lease renewal, on the same database as this publisher's session."""
        return async_sessionmaker(bind=self.session.bind, class_=AsyncSession, expire_on_commit=False, autoflush=False)

    async def _execute_claimed_job(
        self,
        job_id: str,
        worker_id: str,
        stmt: Select[ReviewJob, PullRequest, Repository, Review],
        lease: runner.LeaseKeeper,
    ) -> Dict[str, Any]:
        """Run a job this worker has claimed. ``lease`` renews the claim in the background."""
        row = (await self.session.execute(stmt)).first()
        if row is None:  # deleted between the claim and now (repository or PR removed)
            raise RevoraException(f"ReviewJob {job_id} not found", status_code=404)
        job, pr, repo, review = row

        # Plain values captured now: the session is rolled back on failure, which expires ORM objects.
        review_id = review.id
        organization_id = repo.organization_id
        repo_id = repo.id
        repo_full_name = repo.full_name
        repo_owner = repo.owner_login
        repo_name = repo.name
        pr_id = pr.id
        pr_number = pr.pr_number
        job_attempt = job.attempt_count
        # Review the commit this review was created for, never whatever the PR head is now (Issue #115).
        head_sha = review.commit_sha
        install_id: Optional[int] = None
        check_run_id: Optional[int] = None
        # AI call telemetry for this attempt (Issue #117); persisted on success and on failure.
        ai_calls: Optional[AICallScope] = None
        telemetry_ids = {
            "organization_id": organization_id,
            "review_id": review_id,
            "repository_id": repo_id,
            "review_job_id": job_id,
            "job_attempt": job_attempt,
        }

        # A newer push supersedes this review: do not spend analysis or post stale results.
        if pr.head_sha and pr.head_sha != head_sha:
            return await self._cancel_superseded(job_id, worker_id, review, lease)

        review.status = "in_progress"
        await self.session.commit()

        # Dispatch review started notification
        try:
            if organization_id:
                from app.services.notification_service import NotificationService

                notif_svc = NotificationService(self.session)
                await notif_svc.notify_organization_members(
                    organization_id=organization_id,
                    event_type="pr.review_started",
                    category="pull_request",
                    severity="low",
                    title=f"Review Started: PR #{pr_number}",
                    message=f"Automated security and code intelligence review started for PR #{pr_number} in {repo_full_name}.",
                    repository_id=repo_id,
                    pull_request_id=pr_id,
                    source_module="review_engine",
                    action_url=f"/repositories/{repo_id}/pulls/{pr_id}",
                    idempotency_key_prefix=f"review_started_{review_id}",
                )
        except Exception as notif_err:
            logger.warning("Failed to dispatch review started notification: %s", type(notif_err).__name__)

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

            cfg_stmt = select(ReviewConfiguration).where(ReviewConfiguration.repository_id == repo_id)
            config = (await self.session.execute(cfg_stmt)).scalar_one_or_none()

            if review.reconciled_at is not None and review.reconciliation_snapshot:
                # A previous attempt already analysed and reconciled this review (identity state changed
                # exactly once). Publish exactly those results instead of re-running analysis.
                outcome = self._load_snapshot(review.reconciliation_snapshot)
                logger.info("review_snapshot_reused review_id=%s", review_id)
                snapshot_summary = outcome["engine_result"].summary
                async with ai_call_scope(OP_REVIEW, **telemetry_ids) as ai_calls:
                    record_cache_hit(
                        snapshot_summary.provider_used or "unknown",
                        snapshot_summary.model_used or "unknown",
                        "review_snapshot",
                    )
                await persist_ai_calls(self.session, ai_calls)
            else:
                # 3. Retrieve PR Diff from GitHub
                diff_text = ""
                if install_id:
                    try:
                        diff_text = await github_service.get_pull_request_diff(
                            installation_id=install_id,
                            owner=repo_owner,
                            repo=repo_name,
                            pr_number=pr_number,
                        )
                    except Exception as e:
                        logger.warning("Could not fetch live diff for PR #%s: %s", pr_number, type(e).__name__)

                if not diff_text:
                    logger.info("No diff available for PR #%s. Marking review completed with 0 findings.", pr_number)
                    review.status = "completed"
                    review.summary = "No diff changes found to analyze."
                    await lease.stop()
                    if not await runner.complete(self.session, job_id, worker_id):
                        await self.session.rollback()
                        return {"status": "lease_lost", "job_id": job_id}
                    return {"status": "completed", "total_findings": 0, "published": False}

                await self._register_providers(organization_id)

                # 4. Decide what to analyse: only files changed since the last reconciled review when possible.
                scope = await self._determine_scope(install_id, repo_owner, repo_name, review)
                analysed_diff = diff_text
                if scope.mode == SCOPE_INCREMENTAL:
                    analysed_diff = DiffParser.filter_diff_to_files(diff_text, scope.reviewed_paths)

                # 5. Run the Review Engine Pipeline
                if analysed_diff:
                    async with ai_call_scope(OP_REVIEW, **telemetry_ids) as ai_calls:
                        engine_result = await self.pipeline.run(
                            diff_text=analysed_diff,
                            commit_sha=head_sha,
                            review_id=review_id,
                            repository_id=repo_id,
                            pull_request_id=pr_id,
                            db=self.session,
                        )
                    # The pipeline has committed its results, so this commit carries only telemetry.
                    await persist_ai_calls(self.session, ai_calls)
                else:
                    # Nothing left to analyse (e.g. the only changes since the last review were reverted).
                    engine_result = await self._empty_engine_result(review_id, head_sha)

                # 6. Validate comment positions against the full PR diff (GitHub anchors comments to it).
                parsed_full_diff = DiffParser.parse_diff(diff_text)
                missing_fp = [f for f in engine_result.findings if not f.fingerprint]
                if missing_fp:
                    # Identity requires a fingerprint; the pipeline sets one, but never trust that blindly.
                    assign_fingerprints(missing_fp, parsed_full_diff)
                inline_candidates, summary_only = GitHubReviewFormatter.validate_comment_positions(
                    findings=engine_result.findings,
                    parsed_diff=parsed_full_diff,
                )

                # 7. Reconcile finding identities exactly once, then snapshot the outcome in the same transaction.
                review = await self._reload_review(review_id)
                try:
                    reconciliation = await FindingReconciler(self.session).reconcile(
                        review=review, findings=engine_result.findings, scope=scope
                    )
                except SupersededReviewError:
                    await self.session.rollback()
                    review = await self._reload_review(review_id)
                    return await self._cancel_superseded(job_id, worker_id, review, lease)

                outcome = {
                    "engine_result": engine_result,
                    "reconciliation": reconciliation,
                    "inline_lines": {f.fingerprint: line for f, line in inline_candidates if f.fingerprint},
                    "summary_only": [f.fingerprint for f in summary_only if f.fingerprint],
                    "scope": {
                        "mode": scope.mode,
                        "base_commit_sha": scope.base_commit_sha,
                        "reviewed_files": len(scope.reviewed_paths),
                    },
                }
                review.reconciled_at = datetime.now(timezone.utc)
                review.reconciliation_snapshot = self._dump_snapshot(outcome)
                await self.session.commit()

            engine_result = outcome["engine_result"]
            reconciliation = outcome["reconciliation"]
            scope_info = outcome["scope"]
            inline_lines: Dict[str, int] = outcome["inline_lines"]
            summary_only_fps = set(outcome["summary_only"])
            by_fp = {f.fingerprint: f for f in engine_result.findings if f.fingerprint}

            # 8. Only new and reopened findings are commented; recurring ones already have a thread.
            postable_states = (STATE_NEW, STATE_REOPENED)
            inline_candidates = [
                (by_fp[fp], line) for fp, line in inline_lines.items() if fp in by_fp
            ]
            filtered_inline = self._apply_config_filters(inline_candidates, config)
            new_inline_comments = [
                (f, line) for f, line in filtered_inline if f.occurrence_state in postable_states
            ]
            suppressed_count = len(filtered_inline) - len(new_inline_comments)

            publish_allowed = (
                install_id is not None
                and (config is None or config.publish_comments_enabled)
                and (config is None or config.auto_review_enabled)
            )

            # Pull requests reviewed before finding identities existed have comments with legacy markers.
            if (
                publish_allowed
                and install_id is not None
                and new_inline_comments
                and await self._has_legacy_reviews(pr_id, review_id)
            ):
                new_inline_comments, legacy_skipped = await self._drop_legacy_duplicates(
                    install_id, repo_owner, repo_name, pr_number, new_inline_comments
                )
                suppressed_count += legacy_skipped

            summary_only_new = [
                by_fp[fp]
                for fp in summary_only_fps
                if fp in by_fp and by_fp[fp].occurrence_state in postable_states
            ]
            summary_only_new.sort(key=lambda f: (f.file_path, f.line_start))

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

            scope_note = None
            if scope_info.get("mode") == SCOPE_INCREMENTAL:
                base_short = (scope_info.get("base_commit_sha") or "")[:8]
                scope_note = (
                    f"Incremental review of {scope_info.get('reviewed_files', 0)} file(s) changed since `{base_short}`."
                )
            summary_body = GitHubReviewFormatter.format_review_summary(
                summary=engine_result.summary,
                total_findings=len(engine_result.findings),
                inline_count=len(comments_payload),
                summary_only_findings=summary_only_new,
                resolved_findings=reconciliation.resolved,
                pr_number=pr_number,
                commit_sha=head_sha,
                repo_name=repo_full_name,
                recurring_findings=reconciliation.recurring,
                new_count=reconciliation.new_count,
                reopened_count=reconciliation.reopened_count,
                suppressed_count=reconciliation.suppressed_count,
                carried_count=reconciliation.carried_count,
                scope_note=scope_note,
            )

            # 10. Publish to GitHub (if authorized and enabled)
            published = False
            github_review_id: Optional[int] = None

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

                if published and github_review_id:
                    await self._capture_comment_ids(install_id, repo_owner, repo_name, pr_number, pr_id, github_review_id)
                await self._resolve_fixed_threads(
                    install_id, repo_owner, repo_name, pr_number, head_sha, reconciliation.resolved
                )

            # 11. Finalize Check Run and Commit Status, based on every open (unsuppressed) finding on the PR,
            # including ones carried over from files this incremental review did not re-analyse.
            open_blocking = await self._count_open_blocking(pr_id)
            open_total = await self._count_open(pr_id)
            has_blocking = open_blocking > 0
            if install_id:
                try:
                    conclusion = "failure" if has_blocking else "success"
                    state = "failure" if has_blocking else "success"
                    desc = (
                        f"REVORA detected {open_total} open issue(s) ({open_blocking} Blocking Critical/High findings)."
                        if has_blocking
                        else f"REVORA checks passed ({open_total} open non-blocking issue(s))."
                    )

                    if check_run_id:
                        await github_service.update_check_run(
                            installation_id=install_id,
                            owner=repo_owner,
                            repo=repo_name,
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
                        owner=repo_owner,
                        repo=repo_name,
                        commit_sha=head_sha,
                        state=state,
                        description=desc,
                    )
                except Exception as e:
                    logger.warning("Failed to finalize check run or commit status: %s", type(e).__name__)

            # 12. Finalize Job and Review state in one transaction, only if this worker still owns the lease.
            review = await self._reload_review(review_id)
            review.status = "completed"
            if github_review_id:
                review.github_review_id = github_review_id
            await lease.stop()
            if not await runner.complete(self.session, job_id, worker_id):
                await self.session.rollback()
                logger.warning("review_job_lease_lost job_id=%s", sanitize_log_value(job_id))
                return {"status": "lease_lost", "job_id": job_id}

            # 13. Dispatch Review Lifecycle & Security Finding Notifications
            await self._notify_review_outcome(
                organization_id=organization_id,
                repo_id=repo_id,
                repo_full_name=repo_full_name,
                pr_id=pr_id,
                pr_number=pr_number,
                review_id=review_id,
                has_blocking=has_blocking,
                open_blocking=open_blocking,
                findings=[f for f in engine_result.findings if f.occurrence_state in postable_states],
                resolved=reconciliation.resolved,
                total_findings=len(engine_result.findings),
            )

            return {
                "status": "completed",
                "job_id": job_id,
                "review_id": review_id,
                "github_review_id": github_review_id,
                "review_scope": scope_info.get("mode"),
                "total_findings": len(engine_result.findings),
                "inline_published": len(comments_payload),
                "duplicates_suppressed": suppressed_count,
                "new_findings_count": reconciliation.new_count,
                "recurring_findings_count": reconciliation.recurring_count + reconciliation.carried_count,
                "reopened_findings_count": reconciliation.reopened_count,
                "suppressed_findings_count": reconciliation.suppressed_count,
                "resolved_findings_count": len(reconciliation.resolved),
                "published_to_github": published,
            }

        except (Exception, asyncio.CancelledError) as caught:
            exc: BaseException = caught
            if isinstance(caught, asyncio.CancelledError):
                timeout_exc = lease.timeout_exc
                if timeout_exc is None:
                    raise  # lost lease or a genuine cancellation: handled by the caller
                # The soft time limit landed in the lease keeper, which cancelled us; record it as a timeout.
                runner.uncancel_current_task()
                exc = timeout_exc
            failure = runner.classify_failure(exc)
            logger.error(
                "review_job_failed job_id=%s code=%s error_type=%s", job_id, failure.code, type(exc).__name__
            )
            await lease.stop()
            outcome = await runner.record_failure(self.session, job_id, worker_id, failure)
            # Failed attempts still spent tokens; record them after the failure state is committed.
            await persist_ai_calls(self.session, ai_calls)
            if outcome in ("failed", "dead_letter"):
                await self._finalize_failed_github_state(install_id, repo_owner, repo_name, head_sha, check_run_id)
                await self._notify_failure(
                    organization_id, repo_id, repo_full_name, pr_id, pr_number, review_id, job_id, failure.message
                )
            elif outcome is None:
                logger.warning("review_job_lease_lost job_id=%s during failure handling", sanitize_log_value(job_id))
            if exc is caught:
                raise
            raise exc from None  # the soft time limit, not the CancelledError that carried it here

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
