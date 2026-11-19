"""Digest Compilation and Dispatch Engine (Issue #96)."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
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
