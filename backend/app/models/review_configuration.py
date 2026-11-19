"""Review Configuration Database Model."""

from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.organization import Organization
    from app.models.repository import Repository
    from app.models.user import User


class ReviewConfiguration(Base, TimestampMixin):
    __tablename__ = "review_configurations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    repository_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), unique=True, index=True, nullable=True
    )
    organization_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=True
    )
    auto_review_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    publish_comments_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rules_profile: Mapped[str] = mapped_column(String(50), default="strict", nullable=False)  # strict, balanced, relaxed
    min_severity_to_comment: Mapped[str] = mapped_column(String(50), default="low", nullable=False)
    ignore_paths: Mapped[Optional[str]] = mapped_column(Text, default="*.md,docs/**,dist/**,node_modules/**", nullable=True)
    max_files_limit: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    custom_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Advanced Intelligence Configuration (Phase 7)
    enabled_categories: Mapped[Optional[str]] = mapped_column(Text, default="security,performance,architecture,bug,code_quality", nullable=True)
    ai_providers: Mapped[Optional[str]] = mapped_column(String(255), default="gemini", nullable=True)  # comma-separated list of providers
    language_rules: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON string of language specific settings
    strictness_level: Mapped[str] = mapped_column(String(50), default="balanced", nullable=False)  # lenient, balanced, strict

    # Issue #116: Policy Controls, Auditability, and Inheritance
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_diff_size_kb: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    auto_suggest_fixes: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    generate_unit_tests: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    overrides: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON serialized list of overridden keys
    last_updated_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    repository: Mapped[Optional["Repository"]] = relationship("Repository", back_populates="review_configuration")
    organization: Mapped[Optional["Organization"]] = relationship("Organization")
    last_updated_by: Mapped[Optional["User"]] = relationship("User")
