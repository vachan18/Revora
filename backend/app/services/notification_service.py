"""Notification Service & Preferences Engine (Issue #91, #95).

Handles user notification preferences persistence, filtering decision engine,
notification record persistence, and real-time SSE stream dispatching.
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.notification_stream_manager import notification_stream_manager
from app.core.sanitizer import sanitize_log_value, sanitize_notification_text
from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference
from app.schemas.notification import NotificationPreferenceUpdate

logger = logging.getLogger(__name__)


class NotificationService:
    """Core domain service for user notification preferences and delivery dispatching."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_or_create_preferences(self, user_id: str) -> NotificationPreference:
        """Fetch user preferences or initialize default row if none exists."""
        stmt = select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        result = await self.db.execute(stmt)
        pref = result.scalars().first()

        if not pref:
            pref = NotificationPreference(
                user_id=user_id,
                notify_critical_findings=True,
                notify_high_findings=True,
                notify_review_completed=True,
                notify_review_failed=True,
                notify_repo_sync=False,
                notify_webhook_failures=True,
                notify_ai_failures=True,
                email_notifications_enabled=False,
                email_daily_digest=False,
                digest_frequency="daily",
            )
            self.db.add(pref)
            await self.db.commit()
            await self.db.refresh(pref)

        return pref

    async def update_preferences(
        self,
        user_id: str,
        payload: NotificationPreferenceUpdate,
    ) -> NotificationPreference:
        """Update and persist user notification preferences."""
        pref = await self.get_or_create_preferences(user_id)

        update_dict = payload.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            if hasattr(pref, field) and value is not None:
                setattr(pref, field, value)

        await self.db.commit()
        await self.db.refresh(pref)
        logger.info("Updated notification preferences for user %s: %s", user_id, update_dict)
        return pref

    def should_deliver_notification(
        self,
        preference: NotificationPreference,
        category: str,
        severity: str,
        event_type: str,
    ) -> bool:
        """Evaluate if notification should be dispatched based on preferences and compliance rules.

        COMPLIANCE REQUIREMENT (Issue #95 Acceptance Criteria):
        Critical security alerts are NEVER silently suppressed from persistent history or real-time broadcast.
        """
        sev = severity.lower()
        cat = category.lower()
        evt = event_type.lower()

        # 1. Critical security alerts are NEVER suppressed
        if sev == "critical" or (cat == "security" and sev in ("critical", "blocker")):
            return True

        # 2. High severity findings
        if sev == "high" or (cat == "security" and sev == "high"):
            return preference.notify_high_findings

        # 3. Pull Request Review outcomes
        if evt in ("review_completed", "pull_request_reviewed", "gate_passed") or (
            cat == "pull_request" and "fail" not in evt
        ):
            return preference.notify_review_completed

        if evt in ("review_failed", "gate_blocked") or "fail" in evt:
            return preference.notify_review_failed

        # 4. Repository Sync events
        if (cat == "repository" and "sync" in evt) or "repo_sync" in evt or "repo.sync" in evt:
            return preference.notify_repo_sync

        # 5. Webhook failures
        if cat == "webhook" or "webhook" in evt:
            return preference.notify_webhook_failures

        # 6. AI engine failures
        if cat == "ai" or "ai_" in evt or "ai." in evt:
            return preference.notify_ai_failures

        # Default to True for other system messages
        return True

    async def get_unread_count(self, user_id: str, org_id: Optional[str] = None) -> int:
        """Query total unread, non-archived notifications for a user, optionally scoped to an organization."""
        filters = [
            Notification.recipient_user_id == user_id,
            Notification.is_read.is_(False),
            Notification.is_archived.is_(False),
        ]
        if org_id:
            filters.append(Notification.organization_id == org_id)

        stmt = select(func.count(Notification.id)).where(*filters)
        result = await self.db.execute(stmt)
        return int(result.scalar_one_or_none() or 0)

    async def create_notification(
        self,
        recipient_user_id: str,
        event_type: str,
        category: str,
        severity: str,
        title: str,
        message: str,
        organization_id: Optional[str] = None,
        repository_id: Optional[str] = None,
        pull_request_id: Optional[str] = None,
        finding_id: Optional[str] = None,
        action_url: Optional[str] = None,
        source_module: str = "system",
        details: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        delivery_status: str = "delivered",
    ) -> Notification:
        """Transaction-safe insertion with idempotency check and concurrency protection."""
        safe_title = sanitize_notification_text(title, max_length=255, single_line=True)
        safe_message = sanitize_notification_text(message, max_length=2000, single_line=False)

        # 1. Idempotency deduplication check
        if idempotency_key:
            stmt = select(Notification).where(
                Notification.recipient_user_id == recipient_user_id,
                Notification.idempotency_key == idempotency_key,
            )
            existing = (await self.db.execute(stmt)).scalars().first()
            if existing:
                logger.debug(
                    "Idempotent notification hit for user %s, key %s",
                    sanitize_log_value(recipient_user_id),
                    sanitize_log_value(idempotency_key),
                )
                return existing

        # 2. Persist notification entity
        notification = Notification(
            recipient_user_id=recipient_user_id,
            organization_id=organization_id,
            repository_id=repository_id,
            pull_request_id=pull_request_id,
            finding_id=finding_id,
            event_type=event_type,
            category=category,
            severity=severity,
            title=safe_title,
            message=safe_message,
            source_module=source_module,
            action_url=action_url,
            details=details,
            idempotency_key=idempotency_key,
            delivery_status=delivery_status,
            is_read=False,
            is_archived=False,
        )
        self.db.add(notification)
        try:
            await self.db.commit()
            await self.db.refresh(notification)
            return notification
        except IntegrityError:
            await self.db.rollback()
            if idempotency_key:
                stmt = select(Notification).where(
                    Notification.recipient_user_id == recipient_user_id,
                    Notification.idempotency_key == idempotency_key,
                )
                existing = (await self.db.execute(stmt)).scalars().first()
                if existing:
                    return existing
            raise

    async def create_and_dispatch(
        self,
        recipient_user_id: str,
        event_type: str,
        category: str,
        severity: str,
        title: str,
        message: str,
        organization_id: Optional[str] = None,
        repository_id: Optional[str] = None,
        pull_request_id: Optional[str] = None,
        finding_id: Optional[str] = None,
        action_url: Optional[str] = None,
        source_module: str = "system",
        details: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Optional[Notification]:
        """Create notification, check preferences, persist to database, and broadcast via SSE."""
        # 1. Check idempotency if key provided
        if idempotency_key:
            stmt = select(Notification).where(
                Notification.recipient_user_id == recipient_user_id,
                Notification.idempotency_key == idempotency_key,
            )
            existing = (await self.db.execute(stmt)).scalars().first()
            if existing:
                logger.debug(
                    "Idempotent notification hit for user %s, key %s",
                    sanitize_log_value(recipient_user_id),
                    sanitize_log_value(idempotency_key),
                )
                return existing

        # 2. Check user preferences
        pref = await self.get_or_create_preferences(recipient_user_id)
        should_deliver = self.should_deliver_notification(
            preference=pref,
            category=category,
            severity=severity,
            event_type=event_type,
        )

        if not should_deliver:
            logger.info(
                "Notification (%s/%s/%s) filtered out by preferences for user %s",
                category,
                severity,
                event_type,
                recipient_user_id,
            )
            return None

        # 3. Persist notification using transaction-safe create_notification
        notification = await self.create_notification(
            recipient_user_id=recipient_user_id,
            organization_id=organization_id,
            repository_id=repository_id,
            pull_request_id=pull_request_id,
            finding_id=finding_id,
            event_type=event_type,
            category=category,
            severity=severity,
            title=title,
            message=message,
            source_module=source_module,
            action_url=action_url,
            details=details,
            idempotency_key=idempotency_key,
            delivery_status="delivered",
        )

        # 4. Dispatch live event via SSE
        unread_count = await self.get_unread_count(recipient_user_id)
        stream_payload = {
            "id": str(notification.id),
            "event_type": str(notification.event_type),
            "category": str(notification.category),
            "severity": str(notification.severity),
            "title": str(notification.title),
            "message": str(notification.message),
            "action_url": notification.action_url,
            "created_at": notification.created_at.isoformat()
            if notification.created_at
            else datetime.now(timezone.utc).isoformat(),
            "unread_count": unread_count,
        }

        delivered_listeners = await notification_stream_manager.broadcast_to_user(
            user_id=recipient_user_id,
            payload=stream_payload,
            event_name="notification",
        )
        logger.debug(
            "Dispatched live notification %s to user %s (%d active listeners)",
            notification.id,
            recipient_user_id,
            delivered_listeners,
        )

        return notification

    async def list_notifications(
        self,
        user_id: str,
        org_id: Optional[str] = None,
        category: Optional[str] = None,
        severity: Optional[str] = None,
        unread_only: bool = False,
        include_archived: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Notification], int]:
        """Fetch paginated notifications and total count for a user with category, severity, unread, and org filters."""
        filters = [
            Notification.recipient_user_id == user_id,
        ]
        if not include_archived:
            filters.append(Notification.is_archived.is_(False))
        if unread_only:
            filters.append(Notification.is_read.is_(False))
        if org_id:
            filters.append(Notification.organization_id == org_id)
        if category:
            filters.append(Notification.category == category)
        if severity:
            filters.append(Notification.severity == severity)

        count_stmt = select(func.count(Notification.id)).where(*filters)
        total_count = int((await self.db.execute(count_stmt)).scalar_one_or_none() or 0)

        data_stmt = (
            select(Notification).where(*filters).order_by(Notification.created_at.desc()).limit(limit).offset(offset)
        )
        items = list((await self.db.execute(data_stmt)).scalars().all())
        return items, total_count

    async def mark_as_read(self, notification_id: str, user_id: str) -> Optional[Notification]:
        """Mark a single notification as read with strict multi-tenant ownership verification."""
        stmt = select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_user_id == user_id,
        )
        notification = (await self.db.execute(stmt)).scalars().first()
        if not notification:
            return None

        notification.is_read = True
        notification.read_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(notification)
        return notification

    async def mark_all_as_read(
        self,
        user_id: str,
        org_id: Optional[str] = None,
        category: Optional[str] = None,
    ) -> int:
        """Mark all unread notifications as read for a user with optional org and category scoping."""
        filters = [
            Notification.recipient_user_id == user_id,
            Notification.is_read.is_(False),
        ]
        if org_id:
            filters.append(Notification.organization_id == org_id)
        if category:
            filters.append(Notification.category == category)

        stmt = (
            update(Notification)
            .where(*filters)
            .values(
                is_read=True,
                read_at=datetime.now(timezone.utc),
            )
        )
        result = await self.db.execute(stmt)
        await self.db.commit()
        return result.rowcount

    async def archive_notification(self, notification_id: str, user_id: str) -> Optional[Notification]:
        """Soft-archive a notification with strict multi-tenant ownership verification."""
        stmt = select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_user_id == user_id,
        )
        notification = (await self.db.execute(stmt)).scalars().first()
        if not notification:
            return None

        notification.is_archived = True
        notification.archived_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(notification)
        return notification

    async def notify_organization_members(
        self,
        organization_id: str,
        event_type: str,
        category: str,
        severity: str,
        title: str,
        message: str,
        repository_id: Optional[str] = None,
        pull_request_id: Optional[str] = None,
        finding_id: Optional[str] = None,
        action_url: Optional[str] = None,
        source_module: str = "system",
        details: Optional[str] = None,
        idempotency_key_prefix: Optional[str] = None,
    ) -> List[Notification]:
        """Dispatch a notification to all active users in an organization without blocking calling pipelines."""
        try:
            from app.models.user import User

            stmt = select(User).where(
                User.organization_id == organization_id,
                User.is_active.is_(True),
            )
            users = (await self.db.execute(stmt)).scalars().all()
            if not users:
                logger.debug("No active users found for organization %s to notify", organization_id)
                return []

            created_notifications: List[Notification] = []
            for user in users:
                dedup_key = f"{idempotency_key_prefix}_{user.id}" if idempotency_key_prefix else None
                notif = await self.create_and_dispatch(
                    recipient_user_id=user.id,
                    event_type=event_type,
                    category=category,
                    severity=severity,
                    title=title,
                    message=message,
                    organization_id=organization_id,
                    repository_id=repository_id,
                    pull_request_id=pull_request_id,
                    finding_id=finding_id,
                    action_url=action_url,
                    source_module=source_module,
                    details=details,
                    idempotency_key=dedup_key,
                )
                if notif:
                    created_notifications.append(notif)
            return created_notifications
        except Exception as e:
            logger.warning("Failed to dispatch organization notification (%s): %s", event_type, e, exc_info=True)
            return []
