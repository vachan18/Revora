"""Cycle 2: Webhook Reliability, Replay Defense TTL & Retention Pruning Tests."""

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.webhook_delivery import WebhookDelivery
from app.repositories.webhook_repository import WebhookRepository


def generate_signature(secret: str, payload_bytes: bytes) -> str:
    mac = hmac.new(secret.encode("utf-8"), msg=payload_bytes, digestmod=hashlib.sha256)
    return f"sha256={mac.hexdigest()}"


@pytest.mark.asyncio
async def test_webhook_hmac_signature_validation(client: AsyncClient, db_session: AsyncSession):
    """Verify HMAC signature is strictly required and enforced."""
    secret = settings.GITHUB_WEBHOOK_SECRET or "dev-webhook-secret-12345"
    settings.GITHUB_WEBHOOK_SECRET = secret

    payload = {
        "zen": "Keep it logically awesome.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    payload_bytes = json.dumps(payload).encode("utf-8")
    valid_sig = generate_signature(secret, payload_bytes)

    # 1. Missing signature -> 401
    resp_no_sig = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-no-sig-1",
            "X-GitHub-Event": "ping",
            "Content-Type": "application/json",
        },
    )
    assert resp_no_sig.status_code == 401

    # 2. Invalid signature -> 401
    resp_bad_sig = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-bad-sig-2",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": "sha256=invalidhex00000000000000000000000000000000000000000000000000000000",
            "Content-Type": "application/json",
        },
    )
    assert resp_bad_sig.status_code == 401

    # 3. Valid signature -> 200
    resp_valid = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-valid-sig-3",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": valid_sig,
            "Content-Type": "application/json",
        },
    )
    assert resp_valid.status_code == 200
    assert resp_valid.json()["status"] == "success"


@pytest.mark.asyncio
async def test_webhook_replay_defense_stale_rejection(client: AsyncClient, db_session: AsyncSession):
    """Verify webhooks older than 10 minutes are rejected with HTTP 400 DELIVERY_STALE."""
    secret = settings.GITHUB_WEBHOOK_SECRET or "dev-webhook-secret-12345"
    settings.GITHUB_WEBHOOK_SECRET = secret

    # Payload with timestamp 15 minutes in the past
    stale_timestamp = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    payload = {
        "zen": "Testing replay attack",
        "timestamp": stale_timestamp,
    }
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(secret, payload_bytes)

    resp = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": "del-stale-replay-attack-99",
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert resp.status_code == 400
    assert "DELIVERY_STALE" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_webhook_delivery_idempotency_deduplication(client: AsyncClient, db_session: AsyncSession):
    """Verify duplicate deliveries are ignored and not re-executed."""
    secret = settings.GITHUB_WEBHOOK_SECRET or "dev-webhook-secret-12345"
    settings.GITHUB_WEBHOOK_SECRET = secret

    payload = {
        "zen": "Idempotency test",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    payload_bytes = json.dumps(payload).encode("utf-8")
    sig = generate_signature(secret, payload_bytes)
    del_id = "del-idempotency-unique-123"

    # First delivery: success
    resp1 = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": del_id,
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert resp1.status_code == 200
    assert resp1.json()["status"] == "success"

    # Second delivery with same delivery ID: ignored
    resp2 = await client.post(
        "/api/v1/webhooks/github",
        content=payload_bytes,
        headers={
            "X-GitHub-Delivery": del_id,
            "X-GitHub-Event": "ping",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "ignored"
    assert resp2.json()["reason"] == "duplicate_delivery"


@pytest.mark.asyncio
async def test_prune_expired_webhook_deliveries(db_session: AsyncSession):
    """Verify database cleanup daemon prunes records older than 30 days and retains recent ones."""
    repo = WebhookRepository(db_session)

    now = datetime.now(timezone.utc)
    # Old delivery from 45 days ago
    old_delivery = WebhookDelivery(
        delivery_id="del-old-45-days",
        event_type="pull_request",
        status="processed",
        created_at=now - timedelta(days=45),
    )
    # Recent delivery from 5 days ago
    recent_delivery = WebhookDelivery(
        delivery_id="del-recent-5-days",
        event_type="pull_request",
        status="processed",
        created_at=now - timedelta(days=5),
    )
    db_session.add_all([old_delivery, recent_delivery])
    await db_session.commit()

    # Run pruning for records older than 30 days
    pruned_count = await repo.prune_expired_webhook_deliveries(days=30)
    assert pruned_count >= 1

    # Verify old delivery is deleted and recent delivery remains
    old_record = await repo.get_by_delivery_id("del-old-45-days")
    recent_record = await repo.get_by_delivery_id("del-recent-5-days")

    assert old_record is None
    assert recent_record is not None
