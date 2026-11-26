"""Finding Identity: one tracked issue on a pull request, stable across pushes (Issue #115).

A ``ReviewFinding`` is one occurrence of an issue in one review. A ``FindingIdentity``
links those occurrences across commits so a fixed issue can be resolved, a recurring
issue keeps its identity (and its single GitHub comment), and a dismissed issue stays
suppressed on later pushes.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, generate_uuid

IDENTITY_STATUSES = ("open", "resolved", "suppressed")
GITHUB_RESOLUTION_STATES = ("none", "replied", "resolved", "failed")


class FindingIdentity(Base, TimestampMixin):
    __tablename__ = "finding_identities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    pull_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    anchor_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)  # open, resolved, suppressed

    # Latest known location and description
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    line_start: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[str] = mapped_column(String(50), default="medium", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)

    first_seen_review_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True
    )
    first_seen_commit_sha: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_seen_review_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True
    )
    last_seen_commit_sha: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    resolved_review_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True
    )
    resolved_commit_sha: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reopened_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # GitHub inline comment tracking (comment dedupe + thread resolution)
    github_comment_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    github_thread_node_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    github_resolution_state: Mapped[str] = mapped_column(String(16), default="none", nullable=False)

    __table_args__ = (
        UniqueConstraint("pull_request_id", "fingerprint", name="uq_finding_identities_pr_fingerprint"),
        Index("ix_finding_identities_pr_status", "pull_request_id", "status"),
    )
