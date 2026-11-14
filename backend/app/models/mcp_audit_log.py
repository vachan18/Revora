"""Model Context Protocol (MCP) Audit Log Model (Phase 7)."""

from typing import Optional

from sqlalchemy import Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, generate_uuid


class McpAuditLog(Base, TimestampMixin):
    """Audit log tracking every tool execution through the Model Context Protocol (MCP) interface."""

    __tablename__ = "mcp_audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    caller_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    permission_scope: Mapped[str] = mapped_column(String(100), nullable=False)
    arguments_summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="success", nullable=False, index=True)  # success, error, unauthorized
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        Index("ix_mcp_audit_tool_caller", "tool_name", "caller_id"),
    )
