"""Notification Preference Database Model (Issue #91, #95, #96)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.user import User


class NotificationPreference(Base, TimestampMixin):
    __tablename__ = "notification_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )

    email_notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_daily_digest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    digest_frequency: Mapped[str] = mapped_column(String(16), default="daily", nullable=False)  # "daily", "weekly", "off"
    # Internal dedupe marker (Issue #181): claimed atomically before a digest is sent, so a second run on
    # the same UTC day sends nothing. Not exposed through the API.
    last_digest_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    notify_critical_findings: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_high_findings: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_review_completed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_review_failed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_repo_sync: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notify_webhook_failures: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_ai_failures: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])
