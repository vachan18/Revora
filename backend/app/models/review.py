"""Review Database Model."""

from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import BigInteger, ForeignKey, Index, Integer, String, Text, UniqueConstraint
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
