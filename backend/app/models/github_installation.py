"""GitHub Installation Database Model."""

from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid

if TYPE_CHECKING:
    from app.models.organization import Organization
    from app.models.repository import Repository


class GitHubInstallation(Base, TimestampMixin):
    __tablename__ = "github_installations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    installation_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_login: Mapped[str] = mapped_column(String(255), nullable=False)
    account_type: Mapped[str] = mapped_column(String(50), default="Organization", nullable=False)
    repository_selection: Mapped[str] = mapped_column(String(50), default="all", nullable=False)
    access_tokens_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    organization: Mapped["Organization"] = relationship("Organization", back_populates="installations")
    repositories: Mapped[List["Repository"]] = relationship("Repository", back_populates="installation")

    __table_args__ = (
        Index("ix_gh_install_org", "organization_id", "is_active"),
    )

