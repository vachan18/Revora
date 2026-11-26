"""AI provider call telemetry (Issue #117).

One row per provider attempt (including failover attempts, skipped providers and
cache hits). Rows deliberately have no free-text columns: prompts, responses and
provider error text are never stored, only categorised metadata.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, generate_uuid, utc_now


class AICallEvent(Base):
    __tablename__ = "ai_call_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Correlation. Nullable: CLI benchmark runs and some system calls have no tenant.
    organization_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    review_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True
    )
    repository_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True
    )
    review_job_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    job_attempt: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    benchmark_run_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)

    # What was called.
    operation: Mapped[str] = mapped_column(String(32), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)

    # Failover position within one logical request.
    failover_chain_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    failover_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Result.
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    error_category: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cache_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # Usage, cost and latency.
    input_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 6), nullable=True)
    pricing_status: Mapped[str] = mapped_column(String(16), nullable=False)
    pricing_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        Index("ix_ai_call_events_org_created", "organization_id", "created_at"),
        Index("ix_ai_call_events_review", "review_id"),
    )
