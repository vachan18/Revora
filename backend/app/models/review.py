"""Review Database Model."""

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.pull_request import PullRequest
    from app.models.repository import Repository
    from app.models.review_finding import ReviewFinding
    from app.models.review_job import ReviewJob
    from app.models.user import User


class Review(Base, TimestampMixin):
    __tablename__ = "reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    pull_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    triggered_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)  # pending, in_progress, completed, failed
    conclusion: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # approved, changes_requested, comment, neutral
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    github_review_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    total_findings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critical_findings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    high_findings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Incremental re-review (Issue #115)
    review_scope: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # full, incremental
    base_review_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True
    )
    base_commit_sha: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    new_findings_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recurring_findings_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resolved_findings_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reopened_findings_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Set once per review when finding identities are reconciled; a retried job reuses this
    # snapshot instead of re-running analysis, so identity state changes exactly once.
    reconciled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reconciliation_snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Relationships
    pull_request: Mapped["PullRequest"] = relationship("PullRequest", back_populates="reviews")
    repository: Mapped["Repository"] = relationship("Repository", back_populates="reviews")
    triggered_by_user: Mapped[Optional["User"]] = relationship("User", back_populates="reviews")
    findings: Mapped[List["ReviewFinding"]] = relationship("ReviewFinding", back_populates="review", cascade="all, delete-orphan", lazy="selectin")
    jobs: Mapped[List["ReviewJob"]] = relationship("ReviewJob", back_populates="review", cascade="all, delete-orphan", lazy="selectin")

    __table_args__ = (
        UniqueConstraint("pull_request_id", "commit_sha", name="uq_reviews_pr_commit"),
        Index("ix_reviews_pr_status", "pull_request_id", "status"),
        Index("ix_reviews_repo_status", "repository_id", "status"),
    )
