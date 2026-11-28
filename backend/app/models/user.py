"""User Database Model."""

from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.audit_log import AuditLog
    from app.models.organization import Organization
    from app.models.review import Review


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(50), default="member", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    organization_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Issue #145: post-sign-in onboarding state. Rows that predate migration 0013 are backfilled as completed.
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    onboarding_step: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # GitHub username for pull request attribution; verified only when captured from GitHub OAuth.
    github_login: Mapped[Optional[str]] = mapped_column(String(39), unique=True, index=True, nullable=True)
    github_login_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)

    # Relationships
    organization: Mapped[Optional["Organization"]] = relationship("Organization", back_populates="users")
    reviews: Mapped[List["Review"]] = relationship("Review", back_populates="triggered_by_user")
    audit_logs: Mapped[List["AuditLog"]] = relationship("AuditLog", back_populates="user")

    __table_args__ = (
        Index("ix_users_org_role", "organization_id", "role"),
    )

