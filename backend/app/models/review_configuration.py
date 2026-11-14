"""Review Configuration Database Model."""

from typing import TYPE_CHECKING, Optional
from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.repository import Repository


class ReviewConfiguration(Base, TimestampMixin):
    __tablename__ = "review_configurations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    auto_review_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    publish_comments_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rules_profile: Mapped[str] = mapped_column(String(50), default="strict", nullable=False)  # strict, balanced, relaxed
    min_severity_to_comment: Mapped[str] = mapped_column(String(50), default="low", nullable=False)
    ignore_paths: Mapped[Optional[str]] = mapped_column(Text, default="*.md,docs/**,dist/**,node_modules/**", nullable=True)
    max_files_limit: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    custom_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    repository: Mapped["Repository"] = relationship("Repository", back_populates="review_configuration")

