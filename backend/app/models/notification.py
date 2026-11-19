"""Notification Database Model (Issue #91, #92, #96)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.organization import Organization
    from app.models.pull_request import PullRequest
    from app.models.repository import Repository
    from app.models.review_finding import ReviewFinding
    from app.models.user import User


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    recipient_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    repository_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=True, index=True
    )
    pull_request_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    finding_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("review_findings.id", ondelete="SET NULL"), nullable=True, index=True
    )

    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    source_module: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    action_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    delivery_status: Mapped[str] = mapped_column(String(32), default="delivered", nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON-encoded payload details

    # Relationships
    recipient: Mapped["User"] = relationship("User", foreign_keys=[recipient_user_id])
    organization: Mapped[Optional["Organization"]] = relationship("Organization", foreign_keys=[organization_id])
    repository: Mapped[Optional["Repository"]] = relationship("Repository", foreign_keys=[repository_id])
    pull_request: Mapped[Optional["PullRequest"]] = relationship("PullRequest", foreign_keys=[pull_request_id])
    finding: Mapped[Optional["ReviewFinding"]] = relationship("ReviewFinding", foreign_keys=[finding_id])

    __table_args__ = (
        Index("ix_notifications_user_unread", "recipient_user_id", "is_read", "created_at"),
        Index("ix_notifications_user_archived", "recipient_user_id", "is_archived", "created_at"),
        Index("ix_notifications_dedup", "recipient_user_id", "idempotency_key"),
        Index("ix_notifications_org_category", "organization_id", "category", "severity"),
        Index("ix_notifications_retention", "is_archived", "category", "severity", "created_at"),
        UniqueConstraint("recipient_user_id", "idempotency_key", name="uq_notifications_recipient_idempotency"),
    )
