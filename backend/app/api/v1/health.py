"""Health, Liveness, and Readiness Monitoring API."""

from typing import Any, Dict

from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.core.database import check_db_connection
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def check_health() -> HealthResponse:
    """Basic health check verifying application and database connectivity."""
    db_healthy = await check_db_connection()
    return HealthResponse(
        status="healthy" if db_healthy else "degraded",
        environment=settings.ENVIRONMENT,
        database="connected" if db_healthy else "disconnected",
        version="0.1.0",
    )


@router.get("/live", status_code=status.HTTP_200_OK)
async def liveness_probe() -> Dict[str, str]:
    """Kubernetes / Docker container liveness probe."""
    return {"status": "alive"}


@router.get("/ready", response_model=ReadinessResponse, status_code=status.HTTP_200_OK)
async def readiness_probe(response: Response) -> ReadinessResponse:
    """Readiness probe checking database and redis dependencies without exposing secrets."""
    db_healthy = await check_db_connection(max_retries=2, backoff=0.2)
    checks: Dict[str, Any] = {
        "database": "connected" if db_healthy else "disconnected",
        "redis": "skipped",
    }

    if settings.REDIS_URL and settings.ENVIRONMENT in ("uat", "production", "prod"):
        try:
            import redis.asyncio as aioredis
            r = aioredis.from_url(settings.REDIS_URL, socket_connect_timeout=2)
            await r.ping()
            await r.aclose()
            checks["redis"] = "connected"
        except Exception:
            checks["redis"] = "disconnected"

    is_ready = db_healthy and checks["redis"] != "disconnected"
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        environment=settings.ENVIRONMENT,
        checks=checks,
    )
