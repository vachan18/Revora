"""Analytics Calculation Service."""

from typing import List, Optional

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding
from app.schemas.analytics import (
    CategoryBreakdown,
    DashboardAnalyticsRead,
    SeverityBreakdown,
)
from app.schemas.developer_intelligence import (
    DeveloperIntelligenceReport,
    HotspotFile,
    ModelTelemetry,
    RecurringIssue,
)


class AnalyticsService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_dashboard_analytics(
        self, organization_id: Optional[str] = None
    ) -> DashboardAnalyticsRead:
        # Base queries with optional organization filter
        rev_q = select(Review)
        rf_q = select(ReviewFinding)
        repo_q = select(Repository)

        if organization_id:
            rev_q = rev_q.join(Repository, Review.repository_id == Repository.id).where(
                Repository.organization_id == organization_id
            )
            rf_q = rf_q.join(Repository, ReviewFinding.repository_id == Repository.id).where(
                Repository.organization_id == organization_id
            )
            repo_q = repo_q.where(Repository.organization_id == organization_id)

        # Total and pending reviews
        total_reviews = (
            await self.session.execute(select(func.count()).select_from(rev_q.subquery()))
        ).scalar_one() or 0

        pending_rev_q = rev_q.where(Review.status == "pending")
        pending_reviews = (
            await self.session.execute(select(func.count()).select_from(pending_rev_q.subquery()))
        ).scalar_one() or 0

        # Avg duration
        avg_dur_stmt = select(func.avg(Review.duration_ms))
        if organization_id:
            avg_dur_stmt = avg_dur_stmt.join(Repository, Review.repository_id == Repository.id).where(
                Repository.organization_id == organization_id
            )
        avg_dur = (await self.session.execute(avg_dur_stmt)).scalar_one() or 0.0

        # Total findings
        total_findings = (
            await self.session.execute(select(func.count()).select_from(rf_q.subquery()))
        ).scalar_one() or 0

        # Active repos
        active_repo_q = repo_q.where(Repository.is_active.is_(True))
        active_repos = (
            await self.session.execute(select(func.count()).select_from(active_repo_q.subquery()))
        ).scalar_one() or 0

        # Severities breakdown
        sev_stmt = select(ReviewFinding.severity, func.count(ReviewFinding.id))
        if organization_id:
            sev_stmt = sev_stmt.join(Repository, ReviewFinding.repository_id == Repository.id).where(
                Repository.organization_id == organization_id
            )
        sev_stmt = sev_stmt.group_by(ReviewFinding.severity)
        sev_counts = dict((await self.session.execute(sev_stmt)).all())

        # Categories breakdown
        cat_stmt = select(ReviewFinding.category, func.count(ReviewFinding.id))
        if organization_id:
            cat_stmt = cat_stmt.join(Repository, ReviewFinding.repository_id == Repository.id).where(
                Repository.organization_id == organization_id
            )
        cat_stmt = cat_stmt.group_by(ReviewFinding.category)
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

    async def get_repository_developer_intelligence(self, repo_id: str) -> DeveloperIntelligenceReport:
        """Calculate real empirical telemetry and ground-truth accuracy from labeled outcomes."""
        # 1. Total Reviews and Turnaround
        review_stats = await self.session.execute(
            select(
                func.count(Review.id),
                func.coalesce(func.avg(Review.duration_ms), 0.0),
            ).where(Review.repository_id == repo_id)
        )
        total_revs, avg_dur_ms = review_stats.first() or (0, 0.0)

        # 2. Hotspot Files
        hotspot_stmt = (
            select(
                ReviewFinding.file_path,
                func.count(ReviewFinding.id).label("total_cnt"),
                func.sum(case((ReviewFinding.severity == "critical", 1), else_=0)).label("crit_cnt"),
            )
            .where(ReviewFinding.repository_id == repo_id)
            .group_by(ReviewFinding.file_path)
            .order_by(func.count(ReviewFinding.id).desc())
            .limit(10)
        )
        hotspots_raw = (await self.session.execute(hotspot_stmt)).all()
        hotspot_files = [
            HotspotFile(
                file_path=row.file_path,
                findings_count=int(row.total_cnt),
                critical_count=int(row.crit_cnt or 0),
            )
            for row in hotspots_raw
        ]

        # 3. Recurring Issues
        issue_stmt = (
            select(
                func.coalesce(ReviewFinding.rule_id, ReviewFinding.cwe_id, ReviewFinding.title).label("issue_key"),
                ReviewFinding.title,
                ReviewFinding.category,
                func.count(ReviewFinding.id).label("cnt"),
            )
            .where(ReviewFinding.repository_id == repo_id)
            .group_by(ReviewFinding.file_path, ReviewFinding.title, ReviewFinding.category, ReviewFinding.rule_id, ReviewFinding.cwe_id)
            .order_by(func.count(ReviewFinding.id).desc())
            .limit(10)
        )
        issues_raw = (await self.session.execute(issue_stmt)).all()
        recurring = [
            RecurringIssue(
                issue_type=row.issue_key,
                title=row.title,
                count=int(row.cnt),
                category=row.category,
            )
            for row in issues_raw
        ]

        # 4. Severity Breakdown & Security Total
        sev_stmt = (
            select(ReviewFinding.severity, func.count(ReviewFinding.id))
            .where(ReviewFinding.repository_id == repo_id)
            .group_by(ReviewFinding.severity)
        )
        sev_counts = dict((await self.session.execute(sev_stmt)).all())

        sec_total = (
            await self.session.execute(
                select(func.count(ReviewFinding.id)).where(
                    ReviewFinding.repository_id == repo_id,
                    ReviewFinding.category == "security",
                )
            )
        ).scalar_one() or 0

        # 5. Labeled Outcomes & False-Positive Rate (Strictly computed from confirmed vs dismissed)
        confirmed_cnt = (
            await self.session.execute(
                select(func.count(ReviewFinding.id)).where(
                    ReviewFinding.repository_id == repo_id,
                    ReviewFinding.finding_status == "confirmed",
                )
            )
        ).scalar_one() or 0

        dismissed_cnt = (
            await self.session.execute(
                select(func.count(ReviewFinding.id)).where(
                    ReviewFinding.repository_id == repo_id,
                    ReviewFinding.finding_status == "dismissed_false_positive",
                )
            )
        ).scalar_one() or 0

        total_labeled = confirmed_cnt + dismissed_cnt
        overall_fpr = round(dismissed_cnt / total_labeled, 4) if total_labeled > 0 else None

        # 6. Model Performance & Ground-Truth Accuracy per Provider Source
        model_stmt = (
            select(
                ReviewFinding.source,
                func.count(ReviewFinding.id).label("total_f"),
                func.sum(case((ReviewFinding.finding_status == "confirmed", 1), else_=0)).label("conf"),
                func.sum(case((ReviewFinding.finding_status == "dismissed_false_positive", 1), else_=0)).label("dism"),
            )
            .where(ReviewFinding.repository_id == repo_id)
            .group_by(ReviewFinding.source)
        )
        model_rows = (await self.session.execute(model_stmt)).all()
        model_perf: List[ModelTelemetry] = []

        for m in model_rows:
            m_total_f = int(m.total_f)
            m_conf = int(m.conf or 0)
            m_dism = int(m.dism or 0)
            m_labeled = m_conf + m_dism
            m_fpr = round(m_dism / m_labeled, 4) if m_labeled > 0 else None
            m_acc = round(m_conf / m_labeled, 4) if m_labeled > 0 else None

            model_perf.append(
                ModelTelemetry(
                    provider_name=m.source,
                    total_reviews=total_revs,
                    total_findings_generated=m_total_f,
                    confirmed_findings=m_conf,
                    dismissed_false_positives=m_dism,
                    labeled_outcomes_count=m_labeled,
                    false_positive_rate=m_fpr,
                    empirical_accuracy=m_acc,
                )
            )

        return DeveloperIntelligenceReport(
            repository_id=repo_id,
            total_reviews_analyzed=total_revs,
            average_review_turnaround_seconds=round(float(avg_dur_ms) / 1000.0, 2),
            hotspot_files=hotspot_files,
            recurring_issues=recurring,
            severity_breakdown={str(k): int(v) for k, v in sev_counts.items()},
            security_findings_total=sec_total,
            total_labeled_findings=total_labeled,
            overall_false_positive_rate=overall_fpr,
            model_performance=model_perf,
        )

