"""Analytics API."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_rate_limit, get_current_session, verify_repository_access
from app.core.database import get_db
from app.schemas.analytics import DashboardAnalyticsRead
from app.schemas.auth import UserSession
from app.schemas.developer_intelligence import DeveloperIntelligenceReport
from app.services.analytics_service import AnalyticsService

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

