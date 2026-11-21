"""Review Finding Database Model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.repository import Repository
    from app.models.review import Review


class ReviewFinding(Base, TimestampMixin):
    __tablename__ = "review_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    review_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    line_start: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    severity: Mapped[str] = mapped_column(String(50), default="medium", nullable=False, index=True)  # critical, high, medium, low, info
    category: Mapped[str] = mapped_column(String(50), default="code_quality", nullable=False, index=True)  # security, performance, architecture, code_quality
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    remediation_snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(100), default="static", nullable=False, index=True)
    rule_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    cwe_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    owasp_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    finding_status: Mapped[str] = mapped_column(String(50), default="open", nullable=False, index=True)  # open, confirmed, dismissed_false_positive, resolved, provisional
    dismissal_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    github_comment_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    # Stable identity across pushes (Issue #115)
    fingerprint: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    anchor_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    identity_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("finding_identities.id", ondelete="SET NULL"), nullable=True, index=True
    )
    occurrence_state: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # new, recurring, reopened
    # Provider/model that produced an AI finding, for per-model quality (Issue #117). Null for static-only.
    ai_provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ai_model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)

    # Relationships
    review: Mapped["Review"] = relationship("Review", back_populates="findings")
    repository: Mapped["Repository"] = relationship("Repository")

    __table_args__ = (
        Index("ix_findings_sev_cat", "severity", "category"),
        Index("ix_findings_review_file", "review_id", "file_path"),
    )

