"""Review Job Database Model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.pull_request import PullRequest
    from app.models.repository import Repository
    from app.models.review import Review


class ReviewJob(Base, TimestampMixin):
    __tablename__ = "review_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pull_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    review_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True, index=True
    )
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, index=True, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="queued", nullable=False, index=True)  # queued, processing, completed, failed, cancelled, dead_letter
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, server_default="5", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    queued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    lease_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    dead_lettered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    # Last recovery of this job from a dead worker (Issue #183): when, and seconds since its last heartbeat.
    last_lease_recovered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_lease_recovery_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    repository: Mapped["Repository"] = relationship("Repository", back_populates="jobs")
    pull_request: Mapped["PullRequest"] = relationship("PullRequest", back_populates="jobs")
    review: Mapped[Optional["Review"]] = relationship("Review", back_populates="jobs")

    __table_args__ = (
        Index("ix_review_jobs_status_repo", "repository_id", "status"),
    )

