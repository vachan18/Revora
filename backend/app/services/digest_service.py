"""Digest Compilation and Dispatch Engine (Issue #96)."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, cast

from sqlalchemy import func, or_, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.notification_preference import NotificationPreference
from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.models.user import User
from app.services.audit_service import AuditService
from app.services.email.factory import get_email_provider
from app.services.email.interface import EmailMessage
from app.services.email.templates import render_review_digest

logger = logging.getLogger("revora.digest")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def start_of_utc_day(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def start_of_iso_week(now: datetime) -> datetime:
    """Monday 00:00 of ``now``'s ISO week (UTC)."""
    return start_of_utc_day(now) - timedelta(days=now.weekday())


class DigestService:
    """Compiles and delivers scheduled review summary digests to developers."""

    def __init__(self, session: AsyncSession, email_provider=None):
        self.session = session
        self.email_provider = email_provider or get_email_provider()
        self.audit_service = AuditService(session)

    async def get_or_create_user_preferences(self, user_id: str) -> NotificationPreference:
        """Fetch user notification preferences or instantiate default preferences if none exist."""
        stmt = select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        pref = (await self.session.execute(stmt)).scalar_one_or_none()
        if not pref:
            pref = NotificationPreference(
                user_id=user_id,
                email_notifications_enabled=True,
                email_daily_digest=True,
                digest_frequency="daily",
            )
            self.session.add(pref)
            await self.session.commit()
            await self.session.refresh(pref)
        return pref

    async def compile_user_digest_data(
        self,
        user: User,
        since: datetime,
        until: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Compile PR review metrics and findings highlights for the specified time window."""
        until = until or utc_now()

        # Query reviews for repositories belonging to the user's organization or triggered by the user
        review_stmt = (
            select(Review, PullRequest, Repository)
            .join(PullRequest, Review.pull_request_id == PullRequest.id)
            .join(Repository, PullRequest.repository_id == Repository.id)
            .where(
                Review.created_at >= since,
                Review.created_at <= until,
            )
        )

        if user.organization_id:
            review_stmt = review_stmt.where(Repository.organization_id == user.organization_id)
        else:
            review_stmt = review_stmt.where(Review.triggered_by_user_id == user.id)

        review_stmt = review_stmt.order_by(Review.created_at.desc())
        review_rows = (await self.session.execute(review_stmt)).all()

        total_prs = len(review_rows)
        passed_prs = 0
        blocked_prs = 0
        highlights: List[Dict[str, Any]] = []

        findings_summary = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
        }

        seen_pr_ids = set()
        for rev, pr, repo in review_rows:
            if pr.id not in seen_pr_ids:
                seen_pr_ids.add(pr.id)
                status = rev.conclusion or "comment"
                if status in ("approved", "pass"):
                    passed_prs += 1
                else:
                    blocked_prs += 1

                highlights.append({
                    "repo": repo.full_name or repo.name,
                    "pr_number": pr.pr_number,
                    "pr_title": pr.title,
                    "status": status,
                    "findings_count": rev.total_findings,
                })

        # Query findings count by severity in the same window
        finding_count_stmt = (
            select(ReviewFinding.severity, func.count(ReviewFinding.id))
            .join(Review, ReviewFinding.review_id == Review.id)
            .where(
                Review.created_at >= since,
                Review.created_at <= until,
            )
            .group_by(ReviewFinding.severity)
        )
        if user.organization_id:
            finding_count_stmt = finding_count_stmt.join(
                PullRequest, Review.pull_request_id == PullRequest.id
            ).join(Repository, PullRequest.repository_id == Repository.id).where(
                Repository.organization_id == user.organization_id
            )

        counts = (await self.session.execute(finding_count_stmt)).all()
        for sev, count in counts:
            sev_key = (sev.value if hasattr(sev, "value") else str(sev)).lower()
            if sev_key in findings_summary:
                findings_summary[sev_key] += count

        return {
            "total_prs": total_prs,
            "passed_prs": passed_prs,
            "blocked_prs": blocked_prs,
            "findings_summary": findings_summary,
            "highlights": highlights,
        }

    async def send_user_digest(
        self,
        user: User,
        period_label: str = "Last 24 Hours",
        days_window: int = 1,
    ) -> Dict[str, Any]:
        """Compile and deliver review digest for a single user respecting preferences."""
        prefs = await self.get_or_create_user_preferences(user.id)

        if not prefs.email_notifications_enabled or not prefs.email_daily_digest:
            logger.info(f"Skipping digest for user {user.email}: digest preferences disabled.")
            return {"status": "skipped", "reason": "preferences_disabled"}

        since = utc_now() - timedelta(days=days_window)
        digest_data = await self.compile_user_digest_data(user, since=since)

        html_body, text_body = render_review_digest(
            user_name=user.full_name or user.email.split("@")[0],
            period_label=period_label,
            total_prs=digest_data["total_prs"],
            passed_prs=digest_data["passed_prs"],
            blocked_prs=digest_data["blocked_prs"],
            findings_summary=digest_data["findings_summary"],
            highlights=digest_data["highlights"],
            action_url=f"{settings.FRONTEND_URL}/dashboard",
        )

        message = EmailMessage(
            to=user.email,
            subject=f"REVORA Review Digest — {period_label}",
            html_content=html_body,
            text_content=text_body,
            category="review_digest",
            severity="info",
            metadata={
                "user_id": user.id,
                "total_prs": digest_data["total_prs"],
                "period_label": period_label,
            },
        )

        delivery_res = await self.email_provider.send_email(message)

        if delivery_res.success:
            await self.audit_service.record_event(
                action="notification.digest_dispatched",
                resource_type="user",
                resource_id=user.id,
                details={
                    "recipient": user.email,
                    "message_id": delivery_res.message_id,
                    "provider": delivery_res.provider,
                    "total_prs": digest_data["total_prs"],
                },
                user_id=user.id,
                organization_id=user.organization_id,
            )
            return {"status": "delivered", "message_id": delivery_res.message_id}
        else:
            # Dead-letter handling: log failure without aborting caller transaction
            await self.audit_service.record_event(
                action="notification.email_delivery_failed",
                resource_type="user",
                resource_id=user.id,
                details={
                    "recipient": user.email,
                    "category": "review_digest",
                    "error": delivery_res.error_message,
                },
                user_id=user.id,
                organization_id=user.organization_id,
            )
            return {"status": "failed", "error": delivery_res.error_message}

    # ── Scheduled dispatch (Issues #181 daily, #200 weekly) ──

    async def _claim_digest(self, user_id: str, now: datetime, period_start: datetime) -> bool:
        """Atomically mark the user's digest as sent for the period that began at ``period_start``.

        Only one caller can win the conditional UPDATE, so concurrent or repeated runs in the same period
        (beat restart, manual run, duplicate beat) send at most one digest per user.
        """
        stmt = (
            update(NotificationPreference)
            .where(
                NotificationPreference.user_id == user_id,
                or_(
                    NotificationPreference.last_digest_sent_at.is_(None),
                    NotificationPreference.last_digest_sent_at < period_start,
                ),
            )
            .values(last_digest_sent_at=now)
            .execution_options(synchronize_session=False)
        )
        result = cast(CursorResult[Any], await self.session.execute(stmt))
        await self.session.commit()
        return result.rowcount == 1

    async def _release_digest_claim(
        self, user_id: str, claimed_at: datetime, previous: Optional[datetime]
    ) -> None:
        """Undo our own claim after a failed send so the next run retries this user.

        Matches on ``claimed_at`` so a concurrent claim from another run is never overwritten.
        """
        stmt = (
            update(NotificationPreference)
            .where(
                NotificationPreference.user_id == user_id,
                NotificationPreference.last_digest_sent_at == claimed_at,
            )
            .values(last_digest_sent_at=previous)
            .execution_options(synchronize_session=False)
        )
        await self.session.execute(stmt)
        await self.session.commit()

    async def dispatch_daily_digests(self) -> Dict[str, int]:
        """Send the daily digest once per UTC day to every active, subscribed, daily-frequency user."""
        return await self._dispatch_digests(
            frequency="daily", period_start=start_of_utc_day, period_label="Daily Summary", days_window=1
        )

    async def dispatch_weekly_digests(self) -> Dict[str, int]:
        """Send the weekly digest once per ISO week (Monday 00:00 UTC) to every weekly-frequency user.

        Scheduled daily: the first successful run of the week sends it (normally Monday), so a missed or
        failed Monday is caught up the next day instead of skipping the week.
        """
        return await self._dispatch_digests(
            frequency="weekly", period_start=start_of_iso_week, period_label="Weekly Summary", days_window=7
        )

    async def _dispatch_digests(
        self,
        *,
        frequency: str,
        period_start: Callable[[datetime], datetime],
        period_label: str,
        days_window: int,
    ) -> Dict[str, int]:
        """Send one digest per period to every active, subscribed user with the given ``digest_frequency``.

        Delivery is at-most-once: the claim is committed before sending, so a crash or an exception mid-send
        skips that user for the period rather than risking a duplicate email. Only a failure the provider
        reports cleanly (nothing was sent) releases the claim for a retry on the next run.

        Daily and weekly share ``last_digest_sent_at``. The week start is never later than the day start, so a
        digest sent today blocks both claims: a frequency change can never produce two digests in one day.
        """
        stmt = (
            select(User.id, NotificationPreference.last_digest_sent_at)
            .join(NotificationPreference, User.id == NotificationPreference.user_id)
            .where(
                NotificationPreference.email_notifications_enabled.is_(True),
                NotificationPreference.email_daily_digest.is_(True),
                NotificationPreference.digest_frequency == frequency,
                User.is_active.is_(True),
            )
            .order_by(User.id)
        )
        # Plain ids, not ORM objects: a rollback after one user's failure must not expire the others.
        candidates = (await self.session.execute(stmt)).all()
        summary = {"total_users": len(candidates), "sent": 0, "failed": 0, "skipped_already_sent": 0}

        for user_id, previous in candidates:
            now = utc_now()
            if not await self._claim_digest(user_id, now, period_start(now)):
                summary["skipped_already_sent"] += 1
                continue
            try:
                user = await self.session.get(User, user_id)
                if user is None:
                    result: Dict[str, Any] = {"status": "skipped"}
                else:
                    result = await self.send_user_digest(
                        user, period_label=period_label, days_window=days_window
                    )
            except Exception as exc:
                # The email may already have gone out (e.g. the audit write after sending failed), so keep
                # the claim: at-most-once means this user is skipped for the period rather than emailed twice.
                logger.error(
                    "digest_send_error frequency=%s user_id=%s error_type=%s",
                    frequency,
                    user_id,
                    type(exc).__name__,
                )
                await self.session.rollback()
                summary["failed"] += 1
                continue
            status = result.get("status")
            if status == "delivered":
                summary["sent"] += 1
            else:
                # A reported failure (or a skip) means nothing was sent: release so the next run retries.
                await self._release_digest_claim(user_id, now, previous)
                if status == "failed":
                    summary["failed"] += 1
        return summary
