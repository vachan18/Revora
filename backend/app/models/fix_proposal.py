"""AI Fix Proposal Database Model (Phase 7)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.pull_request import PullRequest
    from app.models.repository import Repository
    from app.models.review_finding import ReviewFinding


class FixProposal(Base, TimestampMixin):
    """Stores AI-generated remediation patches with side-effect analysis and human approval state."""

    __tablename__ = "fix_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    finding_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("review_findings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pull_request_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )

    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    original_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    diff_patch: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    potential_side_effects: Mapped[str] = mapped_column(Text, nullable=False)

    # Human Approval Status: pending, approved, rejected, applied
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False, index=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    finding: Mapped["ReviewFinding"] = relationship("ReviewFinding")
    repository: Mapped["Repository"] = relationship("Repository")
    pull_request: Mapped[Optional["PullRequest"]] = relationship("PullRequest")

    __table_args__ = (
        Index("ix_fix_proposals_finding_status", "finding_id", "status"),
    )
