"""GitHub Webhook API Router."""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_webhook_rate_limit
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
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest, verify, deduplicate, and process incoming GitHub webhooks."""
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

    body_bytes = await request.body()
    service = WebhookService(db)

    try:
        result = await service.process_webhook(
            event_type=x_github_event,
            payload_bytes=body_bytes,
            signature_header=x_hub_signature_256,
            delivery_id=x_github_delivery,
            timestamp_header=x_hub_timestamp,
        )
        return result
    except AuthenticationError as auth_err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(auth_err.message),
        )
    except ValueError as val_err:
        err_msg = str(val_err)
        if "DELIVERY_STALE" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="DELIVERY_STALE: Webhook delivery payload is older than 10 minutes.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=err_msg,
        )
    except Exception as e:
        logger.error(f"Unexpected error in webhook processing: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error processing webhook",
        )
