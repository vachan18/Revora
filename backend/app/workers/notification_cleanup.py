"""Notification Retention and Archival Service (Issue #96)."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from sqlalchemy import and_, delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.notification import Notification
from app.services.audit_service import AuditService

logger = logging.getLogger("revora.notification.retention")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NotificationRetentionManager:
    """Enforces enterprise data lifecycle retention rules while preserving security audit integrity."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.audit_service = AuditService(session)

    async def execute_retention_cycle(
        self,
        retention_days: int = settings.NOTIFICATION_RETENTION_DAYS,
        prune_days: int = settings.NOTIFICATION_ARCHIVE_PRUNE_DAYS,
    ) -> Dict[str, Any]:
        """Execute automated retention policy:

        1. Soft-Archive: Mark read non-security notifications older than `retention_days` as archived.
        2. Hard-Prune: Delete archived non-security notifications older than `prune_days`.
        3. Compliance Guard: Critical and High security findings are strictly preserved indefinitely.
        """
        now = utc_now()
        soft_archive_cutoff = now - timedelta(days=retention_days)
        hard_prune_cutoff = now - timedelta(days=prune_days)

        logger.info(
            f"[Retention] Running notification retention cycle (soft-archive cutoff: {soft_archive_cutoff.isoformat()}, "
            f"hard-prune cutoff: {hard_prune_cutoff.isoformat()})"
        )

        # ── 1. Soft-Archive Read Non-Security Notifications ──
        # Conditions: is_read=True, is_archived=False, category != 'security', created_at < cutoff
        soft_archive_stmt = (
            update(Notification)
            .where(
                and_(
                    Notification.is_read.is_(True),
                    Notification.is_archived.is_(False),
                    Notification.category != "security",
                    Notification.severity.notin_(["critical", "high"]),
                    Notification.created_at < soft_archive_cutoff,
                )
            )
            .values(
                is_archived=True,
                archived_at=now,
            )
        )
        soft_res = await self.session.execute(soft_archive_stmt)
        soft_archived_count = soft_res.rowcount or 0

        # ── 2. Hard-Prune Aged Archived Non-Security Notifications ──
        # Conditions: is_archived=True, category != 'security', created_at < hard_prune_cutoff
        hard_prune_stmt = (
            delete(Notification)
            .where(
                and_(
                    Notification.is_archived.is_(True),
                    Notification.category != "security",
                    Notification.severity.notin_(["critical", "high"]),
                    Notification.created_at < hard_prune_cutoff,
                )
            )
        )
        hard_res = await self.session.execute(hard_prune_stmt)
        hard_pruned_count = hard_res.rowcount or 0

        await self.session.commit()

        metrics = {
            "soft_archived_count": soft_archived_count,
            "hard_pruned_count": hard_pruned_count,
            "retention_days": retention_days,
            "prune_days": prune_days,
            "timestamp": now.isoformat(),
        }

        logger.info(
            f"[Retention] Notification retention completed: {soft_archived_count} soft-archived, "
            f"{hard_pruned_count} hard-pruned (Security findings protected)."
        )

        # Record audit log
        await self.audit_service.record_event(
            action="notification.retention_prune_executed",
            resource_type="system",
            details=metrics,
        )

        return metrics
