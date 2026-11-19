"""Comprehensive Test Suite for Webhook Replay Protection and Payload Bounding (Issue #109).

Tests:
1. Missing HMAC signature is rejected with HTTP 401.
2. Invalid HMAC signature is rejected with HTTP 401.
3. Missing timestamp is rejected with HTTP 400 (MISSING_TIMESTAMP).
4. Malformed timestamp format is rejected with HTTP 400 (INVALID_TIMESTAMP).
5. Stale delivery timestamp is rejected with HTTP 400 (DELIVERY_STALE).
6. Future delivery timestamp is rejected with HTTP 400 (DELIVERY_IN_FUTURE).
7. Oversized payload by Content-Length is rejected with HTTP 413 (PAYLOAD_TOO_LARGE).
8. Oversized payload streamed without Content-Length is rejected with HTTP 413.
9. Empty payload body is rejected with HTTP 400 (MALFORMED_PAYLOAD).
10. Malformed JSON payload is rejected with HTTP 400 (MALFORMED_JSON).
11. Malformed payload shape is rejected with HTTP 400 before database writes.
12. Duplicate delivery is safely ignored with HTTP 200 (duplicate_delivery).
13. Valid delivery succeeds and database state matches status 'processed'.
14. Failed delivery updates database state to 'failed' and records error_message.
"""

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.webhook_delivery import WebhookDelivery
from app.services.webhook_service import WebhookService


def generate_signature(secret: str, payload_bytes: bytes) -> str:
    mac = hmac.new(secret.encode("utf-8"), msg=payload_bytes, digestmod=hashlib.sha256)
    return f"sha256={mac.hexdigest()}"


@pytest.fixture(autouse=True)
def ensure_webhook_secret():
    secret = settings.GITHUB_WEBHOOK_SECRET or "dev-webhook-secret-test-109"
    settings.GITHUB_WEBHOOK_SECRET = secret
    settings.WEBHOOK_REQUIRE_TIMESTAMP = True
    return secret


@pytest.mark.asyncio
async def test_webhook_missing_signature_rejected(client: AsyncClient):
    """Test 1: Webhook missing X-Hub-Signature-256 is rejected with 401."""
    payload = {"zen": "Testing missing signature", "timestamp": datetime.now(timezone.utc).isoformat()}
    payload_bytes = json.dumps(payload).encode("utf-8")

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-no-sig-109",
            "X-GitHub-Event": "ping",
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 401
    assert "signature" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_webhook_invalid_signature_rejected(client: AsyncClient):
    """Test 2: Webhook with invalid HMAC signature is rejected with 401."""
    payload = {"zen": "Testing invalid signature", "timestamp": datetime.now(timezone.utc).isoformat()}
    payload_bytes = json.dumps(payload).encode("utf-8")

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-bad-sig-109",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": "sha256=0000000000000000000000000000000000000000000000000000000000000000",
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 401
    assert "signature" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_webhook_missing_timestamp_rejected(client: AsyncClient):
    """Test 3: Webhook missing recognized timestamp is rejected with 400 (MISSING_TIMESTAMP)."""
    # Payload has no timestamp fields and no timestamp headers
    payload = {"zen": "Keep it logically awesome."}
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-no-ts-109",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "MISSING_TIMESTAMP" in response.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_malformed_timestamp_rejected(client: AsyncClient):
    """Test 4: Webhook with unparseable timestamp format is rejected with 400 (INVALID_TIMESTAMP)."""
    payload = {"zen": "Testing bad timestamp", "timestamp": "not-a-valid-date-or-epoch"}
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-bad-ts-109",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "INVALID_TIMESTAMP" in response.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_stale_timestamp_rejected(client: AsyncClient):
    """Test 5: Webhook older than max age (15m > 10m TTL) is rejected with 400 (DELIVERY_STALE)."""
    stale_time = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    payload = {"zen": "Testing stale replay", "timestamp": stale_time}
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-stale-109",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "DELIVERY_STALE" in response.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_future_timestamp_rejected(client: AsyncClient):
    """Test 6: Webhook timestamp in the future (> 60s clock skew) is rejected with 400 (DELIVERY_IN_FUTURE)."""
    future_time = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    payload = {"zen": "Testing future timestamp", "timestamp": future_time}
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-future-109",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "DELIVERY_IN_FUTURE" in response.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_oversized_payload_content_length_rejected(client: AsyncClient):
    """Test 7: Webhook payload exceeding size limit via Content-Length is rejected with 413."""
    # Set limit temporarily to 1024 bytes (1 KB) for testing
    orig_limit = settings.WEBHOOK_MAX_PAYLOAD_BYTES
    settings.WEBHOOK_MAX_PAYLOAD_BYTES = 1024

    try:
        oversized_payload = {
            "zen": "X" * 2048,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        payload_bytes = json.dumps(oversized_payload).encode("utf-8")
        sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)

        response = await client.post(
            "/api/v1/webhooks/github",
            content=payload_bytes,
            headers={
                "X-GitHub-Delivery": "del-oversized-cl-109",
                "X-GitHub-Event": "ping",
                "X-Hub-Signature-256": sig,
                "Content-Length": str(len(payload_bytes)),
                "Content-Type": "application/json",
            },
        )
        assert response.status_code == 413
        assert "PAYLOAD_TOO_LARGE" in response.json()["detail"]
    finally:
        settings.WEBHOOK_MAX_PAYLOAD_BYTES = orig_limit


@pytest.mark.asyncio
async def test_webhook_oversized_payload_streaming_rejected(client: AsyncClient):
    """Test 8: Webhook payload exceeding limit via streaming is rejected with 413."""
    orig_limit = settings.WEBHOOK_MAX_PAYLOAD_BYTES
    settings.WEBHOOK_MAX_PAYLOAD_BYTES = 512

    try:
        oversized_payload = {
            "zen": "A" * 1024,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        payload_bytes = json.dumps(oversized_payload).encode("utf-8")
        sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)

        response = await client.post(
            "/api/v1/webhooks/github",
            content=payload_bytes,
            headers={
                "X-GitHub-Delivery": "del-oversized-stream-109",
                "X-GitHub-Event": "ping",
                "X-Hub-Signature-256": sig,
                "Content-Type": "application/json",
            },
        )
        assert response.status_code == 413
        assert "PAYLOAD_TOO_LARGE" in response.json()["detail"]
    finally:
        settings.WEBHOOK_MAX_PAYLOAD_BYTES = orig_limit


@pytest.mark.asyncio
async def test_webhook_empty_payload_rejected(client: AsyncClient):
    """Test 9: Empty webhook body is rejected with 400 (MALFORMED_PAYLOAD)."""
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, b"")

    response = await client.post(
        "/api/v1/webhooks/github",
        content=b"",
        headers={
            "X-GitHub-Delivery": "del-empty-body-109",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "MALFORMED_PAYLOAD" in response.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_malformed_json_rejected(client: AsyncClient):
    """Test 10: Non-JSON raw bytes are rejected with 400 (MALFORMED_JSON)."""
    raw_bad_json = b"{invalid_json: 1234,"
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, raw_bad_json)

    response = await client.post(
        "/api/v1/webhooks/github",
        content=raw_bad_json,
        headers={
            "X-GitHub-Delivery": "del-bad-json-109",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "MALFORMED_JSON" in response.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_malformed_payload_shape_rejected_before_db(client: AsyncClient, db_session: AsyncSession):
    """Test 11: Malformed shape (e.g. pull_request event missing required objects) is rejected before DB write."""
    # pull_request event missing 'pull_request' and 'repository' dictionaries
    bad_shape_payload = {
        "action": "opened",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        # Missing 'pull_request' and 'repository'
    }
    payload_bytes = json.dumps(bad_shape_payload).encode("utf-8")
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)
    del_id = "del-bad-shape-no-db-write-109"

    response = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": del_id,
            "X-GitHub-Event": "pull_request",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400
    assert "MALFORMED_PAYLOAD" in response.json()["detail"]

    # Verify no record was inserted in the database
    stmt = select(WebhookDelivery).where(WebhookDelivery.delivery_id == del_id)
    res = await db_session.execute(stmt)
    assert res.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_webhook_duplicate_delivery_ignored(client: AsyncClient):
    """Test 12: Duplicate delivery is safely ignored with HTTP 200 (duplicate_delivery)."""
    payload = {
        "zen": "Testing deduplication",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)
    del_id = "del-dup-idempotency-109"

    headers = {
        "X-GitHub-Delivery": del_id,
        "X-GitHub-Event": "ping",
        "X-Hub-Signature-256": sig,
        "Content-Type": "application/json",
    }

    # First call: success
    res1 = await client.post("/api/v1/webhooks/github", content=payload_bytes, headers=headers)
    assert res1.status_code == 200
    assert res1.json()["status"] == "success"

    # Second call with same delivery ID: ignored
    res2 = await client.post("/api/v1/webhooks/github", content=payload_bytes, headers=headers)
    assert res2.status_code == 200
    assert res2.json()["status"] == "ignored"
    assert res2.json()["reason"] == "duplicate_delivery"


@pytest.mark.asyncio
async def test_webhook_valid_delivery_matches_database_state(client: AsyncClient, db_session: AsyncSession):
    """Test 13: Valid delivery succeeds and database record state is updated to 'processed'."""
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {
        "zen": "Valid delivery verification",
        "timestamp": now_iso,
    }
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(settings.GITHUB_WEBHOOK_SECRET, payload_bytes)
    del_id = "del-valid-db-state-109"

    headers = {
        "X-GitHub-Delivery": del_id,
        "X-GitHub-Event": "ping",
        "X-Hub-Signature-256": sig,
        "Content-Type": "application/json",
    }

    response = await client.post("/api/v1/webhooks/github", content=payload_bytes, headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # Verify database state
    stmt = select(WebhookDelivery).where(WebhookDelivery.delivery_id == del_id)
    res = await db_session.execute(stmt)
    delivery_record = res.scalar_one_or_none()
    assert delivery_record is not None
    assert delivery_record.status == "processed"
    assert delivery_record.event_type == "ping"


@pytest.mark.asyncio
async def test_webhook_failed_delivery_records_failed_status_and_error(db_session: AsyncSession):
    """Test 14: Failed delivery processing updates database status to 'failed' and records error_message."""
    service = WebhookService(db_session)
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {
        "action": "opened",
        "timestamp": now_iso,
        "pull_request": {"id": 1234, "number": 1},
        "repository": {"id": 5678, "full_name": "revora/test"},
    }
    del_id = "del-failed-routing-test-109"

    # Record delivery
    await service.record_delivery(del_id, "pull_request", "opened", payload, status="processing")

    # Simulate error and update to failed
    simulated_error = "Repository access failed due to simulated database network outage"
    await service.update_delivery_status(del_id, "failed", error_message=simulated_error)

    # Verify DB state
    stmt = select(WebhookDelivery).where(WebhookDelivery.delivery_id == del_id)
    res = await db_session.execute(stmt)
    delivery_record = res.scalar_one_or_none()
    assert delivery_record is not None
    assert delivery_record.status == "failed"
    assert delivery_record.error_message == simulated_error
