"""Review Publication ledger: records what has been published to GitHub per review.

One row per (review, kind) makes GitHub publication idempotent across retries,
redelivery, and crashes between a GitHub call and job finalization.
"""

from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.review import Review

PUBLICATION_KINDS = ("check_run", "review")
PUBLICATION_STATES = ("pending", "published")


class ReviewPublication(Base, TimestampMixin):
    __tablename__ = "review_publications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    review_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # check_run, review
    state: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)  # pending, published
    external_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    review: Mapped["Review"] = relationship("Review")

    __table_args__ = (
        UniqueConstraint("review_id", "kind", name="uq_review_publications_review_kind"),
    )
