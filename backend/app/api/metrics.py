"""Operational metrics endpoint (Prometheus text format)."""

import hmac
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limiter
from app.core.config import settings
from app.core.database import get_db
from app.services import ai_metrics, queue_metrics

router = APIRouter(include_in_schema=False)


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics(
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> PlainTextResponse:
    """Queue depth, job duration and AI provider call/cost/latency/budget metrics.

    Protected by ``METRICS_TOKEN`` (bearer). In hosted environments the endpoint is disabled (404) until a
    token is configured, so queue internals are never exposed unauthenticated.
    """
    token = settings.METRICS_TOKEN
    if not token:
        if settings.is_hosted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    else:
        supplied = (authorization or "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(supplied.encode(), token.encode()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing metrics token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
    body = queue_metrics.render(await queue_metrics.collect(db))
    body += ai_metrics.render(await ai_metrics.collect(db))
    body += rate_limiter.render_metrics()
    return PlainTextResponse(body, media_type="text/plain; version=0.0.4; charset=utf-8")
