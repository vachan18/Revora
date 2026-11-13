"""Health and System Status API."""

from fastapi import APIRouter, Depends, status
from app.core.config import settings
from app.core.database import check_db_connection
from app.schemas.common import HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def check_health() -> HealthResponse:
    db_healthy = await check_db_connection()
    return HealthResponse(
        status="healthy" if db_healthy else "degraded",
        environment=settings.ENVIRONMENT,
        database="connected" if db_healthy else "disconnected",
        version="0.1.0",
    )

