"""GitHub Webhook API Router."""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_webhook_rate_limit
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import AuthenticationError
from app.core.logging import logger
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/webhooks", tags=["Webhooks"], dependencies=[Depends(check_webhook_rate_limit)])


@router.post("/github", status_code=status.HTTP_200_OK)
async def github_webhook_handler(
    request: Request,
    x_github_delivery: Optional[str] = Header(None, alias="X-GitHub-Delivery"),
    x_github_event: Optional[str] = Header(None, alias="X-GitHub-Event"),
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
    x_hub_timestamp: Optional[str] = Header(None, alias="X-Hub-Timestamp"),
    x_github_delivery_time: Optional[str] = Header(None, alias="X-GitHub-Delivery-Time"),
    date_header: Optional[str] = Header(None, alias="Date"),
    content_length: Optional[int] = Header(None, alias="Content-Length"),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest, verify, bound, deduplicate, and process incoming GitHub webhooks (Issue #109)."""
    if not x_github_delivery:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required header: X-GitHub-Delivery",
        )

    if not x_github_event:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required header: X-GitHub-Event",
        )

    if not x_hub_signature_256:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing GitHub webhook signature.",
        )

    # 1. Bounded payload preflight check via Content-Length header
    if content_length is not None and content_length > settings.WEBHOOK_MAX_PAYLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"PAYLOAD_TOO_LARGE: Webhook payload size {content_length} bytes exceeds "
                f"maximum allowed limit of {settings.WEBHOOK_MAX_PAYLOAD_BYTES} bytes."
            ),
        )

    # 2. Bounded stream reading to prevent unbounded memory consumption
    body_chunks = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > settings.WEBHOOK_MAX_PAYLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=(
                    f"PAYLOAD_TOO_LARGE: Webhook payload exceeds "
                    f"maximum allowed limit of {settings.WEBHOOK_MAX_PAYLOAD_BYTES} bytes."
                ),
            )
        body_chunks.append(chunk)

    body_bytes = b"".join(body_chunks)
    if not body_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MALFORMED_PAYLOAD: Empty webhook payload body.",
        )

    service = WebhookService(db)

    try:
        result = await service.process_webhook(
            event_type=x_github_event,
            payload_bytes=body_bytes,
            signature_header=x_hub_signature_256,
            delivery_id=x_github_delivery,
            timestamp_header=x_hub_timestamp,
            delivery_time_header=x_github_delivery_time,
            date_header=date_header,
        )
        return result
    except AuthenticationError as auth_err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(auth_err.message),
        ) from auth_err
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        ) from val_err
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in webhook processing: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error processing webhook",
        ) from e
