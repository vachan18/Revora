"""Analytics Calculation Service."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.schemas.analytics import (
    CategoryBreakdown,
    DashboardAnalyticsRead,
    SeverityBreakdown,
)


class AnalyticsService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_dashboard_analytics(self) -> DashboardAnalyticsRead:
        # Total and pending reviews
        total_reviews = (
            await self.session.execute(select(func.count(Review.id)))
        ).scalar_one() or 0
        pending_reviews = (
            await self.session.execute(
                select(func.count(Review.id)).where(Review.status == "pending")
            )
        ).scalar_one() or 0

        # Avg duration
        avg_dur = (
            await self.session.execute(select(func.avg(Review.duration_ms)))
        ).scalar_one() or 0.0

        # Total findings
        total_findings = (
            await self.session.execute(select(func.count(ReviewFinding.id)))
        ).scalar_one() or 0

        # Active repos
        active_repos = (
            await self.session.execute(
                select(func.count(Repository.id)).where(Repository.is_active == True)
            )
        ).scalar_one() or 0

        # Severities breakdown
        sev_stmt = select(ReviewFinding.severity, func.count(ReviewFinding.id)).group_by(
            ReviewFinding.severity
        )
        sev_counts = dict((await self.session.execute(sev_stmt)).all())

        # Categories breakdown
        cat_stmt = select(ReviewFinding.category, func.count(ReviewFinding.id)).group_by(
            ReviewFinding.category
        )
        cat_counts = dict((await self.session.execute(cat_stmt)).all())

        return DashboardAnalyticsRead(
            total_reviews=total_reviews,
            total_findings=total_findings,
            pending_reviews=pending_reviews,
            average_review_duration_ms=float(avg_dur),
            severities=SeverityBreakdown(
                critical=sev_counts.get("critical", 0),
                high=sev_counts.get("high", 0),
                medium=sev_counts.get("medium", 0),
                low=sev_counts.get("low", 0),
                info=sev_counts.get("info", 0),
            ),
            categories=CategoryBreakdown(
                security=cat_counts.get("security", 0),
                performance=cat_counts.get("performance", 0),
                architecture=cat_counts.get("architecture", 0),
                code_quality=cat_counts.get("code_quality", 0),
            ),
            active_repositories=active_repos,
        )

