"""Unit & Integration Tests for Real-Time Delivery & Notification Preferences (Issue #95)."""

import pytest

from app.core.notification_stream_manager import NotificationStreamManager, notification_stream_manager
from app.core.security import create_access_token
from app.models.notification import Notification
from app.models.organization import Organization
from app.models.user import User
from app.schemas.notification import NotificationPreferenceUpdate
from app.services.notification_service import NotificationService


@pytest.mark.asyncio
async def test_notification_stream_manager_isolation_and_broadcast():
    """Verify stream manager dispatches strictly to targeted user with zero cross-user leakage."""
    manager = NotificationStreamManager()

    user_a = "user-uuid-aaa"
    user_b = "user-uuid-bbb"

    # Register subscriber queues
    queue_a1 = await manager.register_subscriber(user_a)
    queue_a2 = await manager.register_subscriber(user_a)
    queue_b = await manager.register_subscriber(user_b)

    assert manager.get_active_connection_count(user_a) == 2
    assert manager.get_active_connection_count(user_b) == 1
    assert manager.get_active_connection_count() == 3

    # Broadcast event to User A
    payload_a = {"title": "PR Review Passed", "severity": "low"}
    delivered = await manager.broadcast_to_user(user_a, payload_a, event_name="notification")
    assert delivered == 2

    # Verify User A received the message on both tabs/queues
    event_a1 = queue_a1.get_nowait()
    event_a2 = queue_a2.get_nowait()
    assert "PR Review Passed" in event_a1
    assert "PR Review Passed" in event_a2

    # Verify User B queue remains EMPTY (zero leakage)
    assert queue_b.empty()

    # Unregister subscribers
    await manager.unregister_subscriber(user_a, queue_a1)
    await manager.unregister_subscriber(user_a, queue_a2)
    await manager.unregister_subscriber(user_b, queue_b)

    assert manager.get_active_connection_count() == 0


@pytest.mark.asyncio
async def test_notification_preferences_get_and_update(db_session, client):
    """Test GET and PUT /settings/notifications endpoints with database persistence."""
    # Create test user and organization
    user = User(
        id="pref-user-1",
        email="dev@revora.test",
        full_name="Revora Dev",
        hashed_password="hashed_pw_test",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    org = Organization(
        id="pref-org-1",
        name="Pref Org",
        slug="pref-org",
        billing_plan="pro",
    )
    db_session.add(org)
    user.organization_id = org.id
    await db_session.commit()

    token = create_access_token(
        subject=user.id,
        role="admin",
        organization_id=org.id,
        email=user.email,
    )
    client.cookies.set("revora_access_token", token)

    # 1. Fetch preferences (should automatically create default preferences)
    resp = await client.get("/api/v1/settings/notifications")
    assert resp.status_code == 200
    data = resp.json()
    assert data["user_id"] == user.id
    assert data["notify_critical_findings"] is True
    assert data["notify_repo_sync"] is False
    assert data["email_notifications_enabled"] is False

    # 2. Update preferences
    update_payload = {
        "notify_repo_sync": True,
        "notify_review_completed": False,
        "email_notifications_enabled": True,
        "digest_frequency": "weekly",
    }
    update_resp = await client.put("/api/v1/settings/notifications", json=update_payload)
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["notify_repo_sync"] is True
    assert updated["notify_review_completed"] is False
    assert updated["email_notifications_enabled"] is True
    assert updated["digest_frequency"] == "weekly"

    # 3. Verify persistence on subsequent GET
    verify_resp = await client.get("/api/v1/settings/notifications")
    assert verify_resp.status_code == 200
    assert verify_resp.json()["notify_repo_sync"] is True
    assert verify_resp.json()["notify_review_completed"] is False


@pytest.mark.asyncio
async def test_critical_security_alerts_never_suppressed_rule(db_session):
    """Verify acceptance criterion: Critical security alerts are NEVER suppressed by preferences."""
    user = User(
        id="sec-compliance-user",
        email="security@revora.test",
        full_name="Security Auditor",
        hashed_password="pw",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    service = NotificationService(db_session)
    # Explicitly configure user preferences with toggles set to False
    pref = await service.get_or_create_preferences(user.id)
    await service.update_preferences(
        user.id,
        NotificationPreferenceUpdate(
            notify_critical_findings=False,
            notify_high_findings=False,
            notify_review_completed=False,
            notify_repo_sync=False,
        ),
    )

    # 1. Non-critical event should be filtered out
    suppressed = service.should_deliver_notification(
        preference=pref,
        category="pull_request",
        severity="low",
        event_type="review_completed",
    )
    assert suppressed is False

    # 2. Critical security finding must NEVER be suppressed
    critical_allowed = service.should_deliver_notification(
        preference=pref,
        category="security",
        severity="critical",
        event_type="vulnerability_detected",
    )
    assert critical_allowed is True

    # 3. Blocker security finding must NEVER be suppressed
    blocker_allowed = service.should_deliver_notification(
        preference=pref,
        category="security",
        severity="blocker",
        event_type="gate_blocked",
    )
    assert blocker_allowed is True


@pytest.mark.asyncio
async def test_notification_creation_and_live_stream_dispatch(db_session):
    """Test end-to-end notification dispatch with real-time SSE broadcast and unread count."""
    user = User(
        id="dispatch-test-user",
        email="alice@revora.test",
        full_name="Alice Dev",
        hashed_password="pw",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    service = NotificationService(db_session)

    # Subscribe an in-memory queue to global notification_stream_manager
    test_queue = await notification_stream_manager.register_subscriber(user.id)

    try:
        # Create and dispatch notification
        created = await service.create_and_dispatch(
            recipient_user_id=user.id,
            event_type="review_completed",
            category="pull_request",
            severity="low",
            title="PR #42 Approved",
            message="All automated quality gates passed cleanly.",
            action_url="/pull-requests/42",
        )
        assert created is not None
        assert created.title == "PR #42 Approved"

        # Verify live event was pushed to subscriber queue
        raw_event = test_queue.get_nowait()
        assert "event: notification" in raw_event
        assert "PR #42 Approved" in raw_event
        assert "unread_count" in raw_event

        # Verify unread count is 1
        unread_count = await service.get_unread_count(user.id)
        assert unread_count == 1

        # Mark notification as read
        await service.mark_as_read(created.id, user.id)
        unread_after = await service.get_unread_count(user.id)
        assert unread_after == 0

    finally:
        await notification_stream_manager.unregister_subscriber(user.id, test_queue)


@pytest.mark.asyncio
async def test_unread_count_and_mark_all_read_endpoints(db_session, client):
    """Verify /notifications/unread-count, list, and mark-all-read endpoints."""
    user = User(
        id="unread-test-user",
        email="bob@revora.test",
        full_name="Bob Coder",
        hashed_password="pw",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    org = Organization(
        id="unread-org-1",
        name="Bob Org",
        slug="bob-org",
        billing_plan="free",
    )
    db_session.add(org)
    user.organization_id = org.id
    await db_session.commit()

    # Seed 3 unread notifications
    for i in range(1, 4):
        notif = Notification(
            recipient_user_id=user.id,
            organization_id=org.id,
            event_type=f"event_{i}",
            category="system",
            severity="info",
            title=f"Notification {i}",
            message=f"Message body {i}",
            is_read=False,
            is_archived=False,
        )
        db_session.add(notif)
    await db_session.commit()

    token = create_access_token(
        subject=user.id,
        role="developer",
        organization_id=org.id,
        email=user.email,
    )
    client.cookies.set("revora_access_token", token)

    # Check unread count
    count_resp = await client.get("/api/v1/notifications/unread-count")
    assert count_resp.status_code == 200
    assert count_resp.json()["unread_count"] == 3

    # List notifications
    list_resp = await client.get("/api/v1/notifications?limit=10")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 3

    # Mark all read
    mark_resp = await client.post("/api/v1/notifications/mark-all-read")
    assert mark_resp.status_code == 200
    assert mark_resp.json()["status"] == "ok"

    # Check unread count is now 0
    after_count = await client.get("/api/v1/notifications/unread-count")
    assert after_count.status_code == 200
    assert after_count.json()["unread_count"] == 0
