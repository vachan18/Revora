"""Organization Database Model."""

from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.ai_provider import AIProvider
    from app.models.audit_log import AuditLog
    from app.models.github_installation import GitHubInstallation
    from app.models.repository import Repository
    from app.models.user import User


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    billing_plan: Mapped[str] = mapped_column(String(50), default="free", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    users: Mapped[List["User"]] = relationship("User", back_populates="organization", cascade="all, delete-orphan")
    repositories: Mapped[List["Repository"]] = relationship("Repository", back_populates="organization", cascade="all, delete-orphan")
    installations: Mapped[List["GitHubInstallation"]] = relationship("GitHubInstallation", back_populates="organization", cascade="all, delete-orphan")
    audit_logs: Mapped[List["AuditLog"]] = relationship("AuditLog", back_populates="organization", cascade="all, delete-orphan")
    ai_providers: Mapped[List["AIProvider"]] = relationship("AIProvider", back_populates="organization", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_org_slug_active", "slug", "is_active"),
    )

