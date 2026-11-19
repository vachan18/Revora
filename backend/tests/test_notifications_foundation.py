"""Unit & Integration Tests for Notification Foundation & Multi-Tenant Authorization (Issue #92).

Verifies:
1. Database Schema & Compound Index definitions.
2. Centralized Event Catalog definitions, validation, and metadata mapping.
3. Core Service transaction safety, idempotency deduplication, and filter engine.
4. REST API Endpoints with strict OWASP BOLA protection and multi-tenant isolation.
"""

import pytest
from sqlalchemy import Index, UniqueConstraint

from app.core.notification_catalog import (
    EVENT_CATALOG_REGISTRY,
    NotificationCategory,
    NotificationEventType,
    NotificationSeverity,
    NotificationSourceModule,
    get_event_metadata,
    validate_event_type,
)
from app.core.security import create_access_token
from app.models.notification import Notification
from app.models.organization import Organization
from app.models.user import User
from app.services.notification_service import NotificationService


def test_notification_model_indexes_and_constraints():
    """Verify notification table has all required compound indexes and unique idempotency constraint."""
    table_args = Notification.__table_args__
    index_names = {arg.name for arg in table_args if isinstance(arg, Index)}
    constraint_names = {arg.name for arg in table_args if isinstance(arg, UniqueConstraint)}

    # Verify compound indexes
    assert "ix_notifications_user_unread" in index_names
    assert "ix_notifications_user_archived" in index_names
    assert "ix_notifications_dedup" in index_names
    assert "ix_notifications_org_category" in index_names
    assert "ix_notifications_retention" in index_names

    # Verify unique idempotency constraint
    assert "uq_notifications_recipient_idempotency" in constraint_names


def test_notification_event_catalog():
    """Verify all event types in catalog are registered, valid, and have accurate metadata."""
    # Test valid security events
    assert validate_event_type(NotificationEventType.CRITICAL_FINDING.value) is True
    assert validate_event_type(NotificationEventType.SECRET_EXPOSED.value) is True
    assert validate_event_type(NotificationEventType.GATE_BLOCKED.value) is True

    # Test valid PR events
    assert validate_event_type(NotificationEventType.PR_OPENED.value) is True
    assert validate_event_type(NotificationEventType.REVIEW_COMPLETED.value) is True
    assert validate_event_type(NotificationEventType.REVIEW_FAILED.value) is True

    # Test valid repository events
    assert validate_event_type(NotificationEventType.APP_INSTALLED.value) is True
    assert validate_event_type(NotificationEventType.WEBHOOK_FAILED.value) is True

    # Test valid AI events
    assert validate_event_type(NotificationEventType.PROVIDER_FAILED.value) is True
    assert validate_event_type(NotificationEventType.QUOTA_EXCEEDED.value) is True

    # Test invalid event
    assert validate_event_type("nonexistent.event_type") is False

    # Verify metadata registry
    assert len(EVENT_CATALOG_REGISTRY) >= 20
    meta = get_event_metadata(NotificationEventType.SECRET_EXPOSED.value)
    assert meta is not None
    assert meta.category == NotificationCategory.SECURITY
    assert meta.default_severity == NotificationSeverity.CRITICAL
    assert meta.default_source_module == NotificationSourceModule.SECURITY_SCANNER
    assert "Secret" in meta.display_title


@pytest.mark.asyncio
async def test_notification_service_idempotent_creation(db_session):
    """Verify emitting duplicate events with the same idempotency key returns existing row without duplication."""
    user = User(
        id="user-idemp-1",
        email="idemp@revora.test",
        full_name="Idemp User",
        hashed_password="pw",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    service = NotificationService(db_session)

    # 1. First dispatch
    notif1 = await service.create_notification(
        recipient_user_id=user.id,
        event_type="security.critical_finding",
        category="security",
        severity="critical",
        title="SQL Injection Detected",
        message="A high-risk SQL vulnerability was detected.",
        idempotency_key="dedup-token-12345",
    )
    assert notif1 is not None
    assert notif1.id is not None

    # 2. Second dispatch with identical key
    notif2 = await service.create_notification(
        recipient_user_id=user.id,
        event_type="security.critical_finding",
        category="security",
        severity="critical",
        title="SQL Injection Detected",
        message="Duplicate call that should be ignored.",
        idempotency_key="dedup-token-12345",
    )
    assert notif2.id == notif1.id
    assert notif2.message == notif1.message  # Keeps initial record message

    # 3. Third dispatch for DIFFERENT user with same key succeeds as separate notification
    user2 = User(
        id="user-idemp-2",
        email="idemp2@revora.test",
        full_name="Idemp User 2",
        hashed_password="pw",
        is_active=True,
    )
    db_session.add(user2)
    await db_session.commit()

    notif3 = await service.create_notification(
        recipient_user_id=user2.id,
        event_type="security.critical_finding",
        category="security",
        severity="critical",
        title="SQL Injection Detected",
        message="Different user receives separate notification.",
        idempotency_key="dedup-token-12345",
    )
    assert notif3.id != notif1.id
    assert notif3.recipient_user_id == user2.id


@pytest.mark.asyncio
async def test_notification_service_filtering_and_archival(db_session):
    """Verify notification filtering by category, severity, unread, and archival lifecycle."""
    user = User(
        id="filter-user-1",
        email="filter@revora.test",
        full_name="Filter User",
        hashed_password="pw",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    service = NotificationService(db_session)

    # Seed 3 notifications with different attributes
    n1 = await service.create_notification(
        recipient_user_id=user.id,
        event_type="security.critical_finding",
        category="security",
        severity="critical",
        title="Critical finding",
        message="Msg 1",
    )
    n2 = await service.create_notification(
        recipient_user_id=user.id,
        event_type="pr.review_completed",
        category="pull_request",
        severity="low",
        title="PR completed",
        message="Msg 2",
    )
    n3 = await service.create_notification(
        recipient_user_id=user.id,
        event_type="system.maintenance",
        category="system",
        severity="info",
        title="Maintenance",
        message="Msg 3",
    )

    # 1. Filter by category
    sec_items, sec_count = await service.list_notifications(user_id=user.id, category="security")
    assert sec_count == 1
    assert sec_items[0].id == n1.id

    # 2. Filter by severity
    crit_items, crit_count = await service.list_notifications(user_id=user.id, severity="critical")
    assert crit_count == 1
    assert crit_items[0].id == n1.id

    # 3. Mark n2 as read and check unread filter
    await service.mark_as_read(n2.id, user.id)
    unread_items, unread_count = await service.list_notifications(user_id=user.id, unread_only=True)
    assert unread_count == 2
    assert {item.id for item in unread_items} == {n1.id, n3.id}

    # 4. Archive n1
    archived = await service.archive_notification(n1.id, user.id)
    assert archived is not None
    assert archived.is_archived is True

    # 5. Default list should exclude archived
    active_items, active_count = await service.list_notifications(user_id=user.id, include_archived=False)
    assert active_count == 2
    assert n1.id not in {item.id for item in active_items}

    # 6. Include archived should return all 3
    all_items, all_count = await service.list_notifications(user_id=user.id, include_archived=True)
    assert all_count == 3
    assert n1.id in {item.id for item in all_items}


@pytest.mark.asyncio
async def test_multi_tenant_authorization_and_owasp_bola(db_session, client):
    """Strict OWASP BOLA tests: Users can never read, modify, count, or archive other users' notifications."""
    # Org A & User A
    org_a = Organization(id="org-tenant-a", name="Tenant A", slug="tenant-a", billing_plan="pro")
    user_a = User(
        id="user-tenant-a",
        email="user_a@tenant-a.test",
        full_name="User A",
        hashed_password="pw",
        organization_id=org_a.id,
        is_active=True,
    )
    # Org B & User B
    org_b = Organization(id="org-tenant-b", name="Tenant B", slug="tenant-b", billing_plan="pro")
    user_b = User(
        id="user-tenant-b",
        email="user_b@tenant-b.test",
        full_name="User B",
        hashed_password="pw",
        organization_id=org_b.id,
        is_active=True,
    )
    db_session.add_all([org_a, user_a, org_b, user_b])
    await db_session.commit()

    service = NotificationService(db_session)

    # Create notifications for User A
    notif_a = await service.create_notification(
        recipient_user_id=user_a.id,
        organization_id=org_a.id,
        event_type="security.critical_finding",
        category="security",
        severity="critical",
        title="User A Secret Leak",
        message="User A secret found.",
    )

    # Create notification for User B
    notif_b = await service.create_notification(
        recipient_user_id=user_b.id,
        organization_id=org_b.id,
        event_type="pr.review_completed",
        category="pull_request",
        severity="low",
        title="User B Review Passed",
        message="User B review passed.",
    )

    # Authenticate as User B
    token_b = create_access_token(
        subject=user_b.id,
        role="developer",
        organization_id=org_b.id,
        email=user_b.email,
    )
    client.cookies.set("revora_access_token", token_b)

    # 1. User B lists notifications: MUST ONLY receive User B's notifications
    list_resp = await client.get("/api/v1/notifications")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == notif_b.id
    assert items[0]["title"] == "User B Review Passed"

    # 2. User B gets unread count: strictly reflects User B (1), zero leakage from User A
    unread_resp = await client.get("/api/v1/notifications/unread-count")
    assert unread_resp.status_code == 200
    assert unread_resp.json()["unread_count"] == 1

    # 3. BOLA Attack: User B attempts to mark User A's notification as read
    # Must return HTTP 404 Not Found (never 200 or 403 leaking presence)
    attack_read_resp = await client.patch(f"/api/v1/notifications/{notif_a.id}/read")
    assert attack_read_resp.status_code == 404
    assert attack_read_resp.json()["detail"] == "Notification not found"

    # Verify User A's notification was NOT mutated
    await db_session.refresh(notif_a)
    assert notif_a.is_read is False

    # 4. BOLA Attack: User B attempts to archive User A's notification
    attack_archive_resp = await client.patch(f"/api/v1/notifications/{notif_a.id}/archive")
    assert attack_archive_resp.status_code == 404
    assert attack_archive_resp.json()["detail"] == "Notification not found"

    # Verify User A's notification was NOT archived
    await db_session.refresh(notif_a)
    assert notif_a.is_archived is False

    # 5. User B marks all read: only updates User B's notifications
    mark_all_resp = await client.post("/api/v1/notifications/mark-all-read")
    assert mark_all_resp.status_code == 200
    assert mark_all_resp.json()["marked_read"] == 1

    await db_session.refresh(notif_b)
    assert notif_b.is_read is True

    # User A's notification still unread
    await db_session.refresh(notif_a)
    assert notif_a.is_read is False

    # 6. User B archives their own notification successfully
    archive_b_resp = await client.patch(f"/api/v1/notifications/{notif_b.id}/archive")
    assert archive_b_resp.status_code == 200
    assert archive_b_resp.json()["is_archived"] is True
