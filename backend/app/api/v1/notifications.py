"""Notifications API Router (Issue #91, #95).

Provides authenticated Server-Sent Events (SSE) live delivery, unread count queries,
notification history retrieval, and read state management.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    check_rate_limit,
    get_current_session,
    get_stream_session,
)
from app.core.database import get_db
from app.core.notification_stream_manager import notification_stream_manager
from app.schemas.auth import UserSession
from app.schemas.notification import (
    NotificationPreferenceRead,
    NotificationPreferenceUpdate,
    NotificationRead,
    NotificationUnreadCountResponse,
)
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"], dependencies=[Depends(check_rate_limit)])


@router.get("/stream", status_code=status.HTTP_200_OK)
async def stream_notifications(
    current_session: UserSession = Depends(get_stream_session),
) -> StreamingResponse:
    """Stream live user notifications via Server-Sent Events (SSE).

    Authentication is validated via HttpOnly session cookies, Authorization header,
    or one-time stream tickets, strictly bound to the authenticated user's ID
    to guarantee zero cross-user or cross-tenant event leakage.
    """
    user_id = current_session.user_id

    return StreamingResponse(
        notification_stream_manager.stream_for_user(user_id=user_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/unread-count", response_model=NotificationUnreadCountResponse, status_code=status.HTTP_200_OK)
async def get_unread_count(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> NotificationUnreadCountResponse:
    """Get total unread, active notifications count for the authenticated user."""
    service = NotificationService(db)
    count = await service.get_unread_count(current_session.user_id)
    return NotificationUnreadCountResponse(unread_count=count)


@router.get("", response_model=List[NotificationRead], status_code=status.HTTP_200_OK)
async def list_notifications(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    unread_only: bool = Query(False),
    category: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    include_archived: bool = Query(False),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> List[NotificationRead]:
    """List recent notifications for the authenticated user with optional filters."""
    service = NotificationService(db)
    items, _ = await service.list_notifications(
        user_id=current_session.user_id,
        org_id=current_session.organization_id,
        category=category,
        severity=severity,
        unread_only=unread_only,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    return [NotificationRead.model_validate(item) for item in items]


@router.patch("/{notification_id}/read", response_model=NotificationRead, status_code=status.HTTP_200_OK)
async def mark_notification_as_read(
    notification_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> NotificationRead:
    """Mark a specific notification as read. Enforces strict multi-tenant authorization."""
    service = NotificationService(db)
    notification = await service.mark_as_read(notification_id, current_session.user_id)
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    return NotificationRead.model_validate(notification)


@router.patch("/{notification_id}/archive", response_model=NotificationRead, status_code=status.HTTP_200_OK)
async def archive_notification(
    notification_id: str,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> NotificationRead:
    """Soft-archive a notification. Enforces strict multi-tenant authorization."""
    service = NotificationService(db)
    notification = await service.archive_notification(notification_id, current_session.user_id)
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    return NotificationRead.model_validate(notification)


@router.post("/mark-all-read", status_code=status.HTTP_200_OK)
async def mark_all_notifications_as_read(
    category: Optional[str] = Query(None),
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Mark all unread notifications as read for current user, with optional category filter."""
    service = NotificationService(db)
    updated_count = await service.mark_all_as_read(
        user_id=current_session.user_id,
        org_id=current_session.organization_id,
        category=category,
    )
    return {"status": "ok", "marked_read": updated_count}


# User preferences endpoints
@router.get("/preferences", response_model=NotificationPreferenceRead, status_code=status.HTTP_200_OK)
async def get_notification_preferences_alias(
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreferenceRead:
    """Convenience alias for GET /api/v1/settings/notifications."""
    service = NotificationService(db)
    pref = await service.get_or_create_preferences(current_session.user_id)
    return NotificationPreferenceRead.model_validate(pref)


@router.put("/preferences", response_model=NotificationPreferenceRead, status_code=status.HTTP_200_OK)
async def update_notification_preferences_alias(
    payload: NotificationPreferenceUpdate,
    current_session: UserSession = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreferenceRead:
    """Convenience alias for PUT /api/v1/settings/notifications."""
    service = NotificationService(db)
    pref = await service.update_preferences(current_session.user_id, payload)
    return NotificationPreferenceRead.model_validate(pref)
