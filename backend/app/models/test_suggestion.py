"""AI Test Suggestion Database Model (Phase 7)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.pull_request import PullRequest
    from app.models.repository import Repository
    from app.models.review import Review


class TestSuggestion(Base, TimestampMixin):
    """Stores AI-generated unit and integration tests with human review tracking."""

    __tablename__ = "test_suggestions"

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

    target_file: Mapped[str] = mapped_column(String(500), nullable=False)
    target_function: Mapped[str] = mapped_column(String(255), nullable=False)
    framework: Mapped[str] = mapped_column(String(50), default="pytest", nullable=False)  # pytest, vitest, jest
    test_code: Mapped[str] = mapped_column(Text, nullable=False)
    edge_cases_description: Mapped[str] = mapped_column(Text, nullable=False)
    security_considerations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Human Review Status: draft, reviewed, accepted, rejected
    review_status: Mapped[str] = mapped_column(String(50), default="draft", nullable=False, index=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    feedback_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    repository: Mapped["Repository"] = relationship("Repository")
    pull_request: Mapped["PullRequest"] = relationship("PullRequest")
    review: Mapped[Optional["Review"]] = relationship("Review")

    __table_args__ = (
        Index("ix_test_suggestions_pr_status", "pull_request_id", "review_status"),
    )
