"""Pydantic schemas for notifications, preferences, and real-time streams (Issue #91, #95)."""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field


class NotificationPreferenceBase(BaseModel):
    notify_critical_findings: bool = Field(default=True, description="Alert on critical security findings")
    notify_high_findings: bool = Field(default=True, description="Alert on high severity security findings")
    notify_review_completed: bool = Field(default=True, description="Alert when pull request reviews complete")
    notify_review_failed: bool = Field(default=True, description="Alert when review pipeline execution fails")
    notify_repo_sync: bool = Field(default=False, description="Alert when repository sync begins or ends")
    notify_webhook_failures: bool = Field(default=True, description="Alert on webhook delivery and verification failures")
    notify_ai_failures: bool = Field(default=True, description="Alert on AI provider quotas and model fallbacks")
    email_notifications_enabled: bool = Field(default=False, description="Master switch for email delivery")
    email_daily_digest: bool = Field(default=False, description="Receive daily pull request review digests")
    digest_frequency: str = Field(default="daily", description="Digest schedule frequency ('daily', 'weekly', 'off')")


class NotificationPreferenceRead(NotificationPreferenceBase):
    id: str
    user_id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class NotificationPreferenceUpdate(BaseModel):
    notify_critical_findings: Optional[bool] = None
    notify_high_findings: Optional[bool] = None
    notify_review_completed: Optional[bool] = None
    notify_review_failed: Optional[bool] = None
    notify_repo_sync: Optional[bool] = None
    notify_webhook_failures: Optional[bool] = None
    notify_ai_failures: Optional[bool] = None
    email_notifications_enabled: Optional[bool] = None
    email_daily_digest: Optional[bool] = None
    digest_frequency: Optional[str] = None


class NotificationRead(BaseModel):
    id: str
    recipient_user_id: str
    organization_id: Optional[str] = None
    repository_id: Optional[str] = None
    pull_request_id: Optional[str] = None
    finding_id: Optional[str] = None
    event_type: str
    category: str
    severity: str
    title: str
    message: str
    source_module: str = "system"
    action_url: Optional[str] = None
    is_read: bool = False
    read_at: Optional[datetime] = None
    is_archived: bool = False
    archived_at: Optional[datetime] = None
    delivery_status: str = "delivered"
    details: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationUnreadCountResponse(BaseModel):
    unread_count: int


class NotificationStreamPayload(BaseModel):
    id: str
    event_type: str
    category: str
    severity: str
    title: str
    message: str
    action_url: Optional[str] = None
    created_at: str
    unread_count: int
    extra: Optional[Dict[str, Any]] = None
