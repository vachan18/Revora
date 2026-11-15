"""Smoke tests simulating UAT post-deployment verification."""

import os
import sys
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

# Ensure repo root is on sys.path for infrastructure scripts
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from infrastructure.scripts.smoke_test_uat import run_smoke_tests

from app.main import app


@pytest.mark.asyncio
async def test_smoke_liveness_and_readiness_endpoints():
    """Verify core health endpoints conform to smoke test expectations."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        live = await client.get("/api/v1/health/live")
        assert live.status_code == 200
        assert live.json() == {"status": "alive"}

        ready = await client.get("/api/v1/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_smoke_webhook_hmac_rejection():
    """Verify unauthorized webhook payloads are rejected with 401."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/webhooks/github",
            content=b'{"action":"ping"}',
            headers={
                "Content-Type": "application/json",
                "X-GitHub-Delivery": "smoke-test-uuid",
                "X-GitHub-Event": "ping",
            },
        )
        assert resp.status_code == 401


def test_run_smoke_tests_success_mocked():
    """Verify run_smoke_tests runner returns True when endpoints respond cleanly."""
    with patch("httpx.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        # Mock responses for live, ready, webhook, and frontend
        live_resp = MagicMock(status_code=200)
        live_resp.json.return_value = {"status": "alive"}

        ready_resp = MagicMock(status_code=200)
        ready_resp.json.return_value = {"status": "ready", "checks": {"database": "connected"}}

        webhook_resp = MagicMock(status_code=401)

        fe_resp = MagicMock(status_code=200, text="<html><title>REVORA</title></html>")

        mock_client.get.side_effect = [live_resp, ready_resp, fe_resp]
        mock_client.post.return_value = webhook_resp

        result = run_smoke_tests("http://localhost")
        assert result is True
