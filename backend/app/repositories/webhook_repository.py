"""Webhook Delivery Repository for Idempotency and Retention Pruning."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.webhook_delivery import WebhookDelivery
from app.repositories.base import BaseRepository


class WebhookRepository(BaseRepository[WebhookDelivery]):
    def __init__(self, session: AsyncSession):
        super().__init__(WebhookDelivery, session)

    async def get_by_delivery_id(self, delivery_id: str) -> Optional[WebhookDelivery]:
        stmt = select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def prune_expired_webhook_deliveries(self, days: int = 30) -> int:
        """Prune webhook delivery logs older than the specified retention threshold.

        Returns the number of deleted records.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        stmt = (
            delete(WebhookDelivery)
            .where(WebhookDelivery.created_at < cutoff)
        )
        result = await self.session.execute(stmt)
        await self.session.commit()
        return result.rowcount or 0
