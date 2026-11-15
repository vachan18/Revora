"""Analytics API."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_rate_limit, get_current_session, verify_repository_access
from app.core.database import get_db
from app.schemas.analytics import DashboardAnalyticsRead
from app.schemas.auth import UserSession
from app.schemas.developer_intelligence import DeveloperIntelligenceReport
from app.services.analytics_service import AnalyticsService
from app.services.export_service import ExportService

router = APIRouter(prefix="/analytics", tags=["Analytics"], dependencies=[Depends(check_rate_limit)])


@router.get("/dashboard", response_model=DashboardAnalyticsRead, status_code=status.HTTP_200_OK)
async def get_dashboard_analytics(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> DashboardAnalyticsRead:
    service = AnalyticsService(db)
    return await service.get_dashboard_analytics(organization_id=current_session.organization_id)


@router.get("/repositories/{repository_id}/developer-intelligence", response_model=DeveloperIntelligenceReport, status_code=status.HTTP_200_OK)
async def get_repository_developer_intelligence(
    repository_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> DeveloperIntelligenceReport:
    """Retrieve verified developer intelligence metrics, recurring defects, and empirically derived model accuracy."""
    await verify_repository_access(repository_id, current_session, db)
    service = AnalyticsService(db)
    return await service.get_repository_developer_intelligence(repository_id)


@router.get("/export", status_code=status.HTTP_200_OK)
async def export_analytics_data(
    format: str = Query("csv", pattern="^(csv|json)$"),
    repository_id: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    """Export review findings and vulnerability compliance metrics in CSV or JSON format."""
    if repository_id:
        await verify_repository_access(repository_id, current_session, db)

    service = ExportService(db)
    if format == "csv":
        csv_content = await service.export_findings_csv(
            organization_id=current_session.organization_id,
            repository_id=repository_id,
            date_from=date_from,
            date_to=date_to,
        )
        filename = f"revora-findings-{datetime.now().strftime('%Y%m%d%H%M')}.csv"
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    json_content = await service.export_findings_json(
        organization_id=current_session.organization_id,
        repository_id=repository_id,
        date_from=date_from,
        date_to=date_to,
    )
    return json_content


@router.get("/export/audit-report", response_class=HTMLResponse, status_code=status.HTTP_200_OK)
async def export_audit_report_html(
    repository_id: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    """Generate printable executive compliance audit report (SOC2 / ISO 27001 view)."""
    if repository_id:
        await verify_repository_access(repository_id, current_session, db)

    service = ExportService(db)
    return await service.export_audit_report_html(
        organization_id=current_session.organization_id,
        repository_id=repository_id,
        date_from=date_from,
        date_to=date_to,
    )


