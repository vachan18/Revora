"""Unit tests for database resilience and reconnection recovery."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.database import check_db_connection
from app.main import app


@pytest.mark.asyncio
async def test_check_db_connection_success():
    """Verify check_db_connection returns True against active database."""
    result = await check_db_connection(max_retries=1)
    assert result is True


@pytest.mark.asyncio
async def test_check_db_connection_recovery_after_drop():
    """Verify check_db_connection automatically recovers after transient connection drops."""
    mock_engine = MagicMock()

    mock_cm_fail = MagicMock()
    mock_cm_fail.__aenter__.side_effect = Exception("Connection reset by peer")
    mock_cm_fail.__aexit__ = AsyncMock(return_value=None)

    mock_cm_ok = MagicMock()
    mock_conn = AsyncMock()
    mock_cm_ok.__aenter__.return_value = mock_conn
    mock_cm_ok.__aexit__ = AsyncMock(return_value=None)

    mock_engine.connect.side_effect = [mock_cm_fail, mock_cm_ok]

    with patch("app.core.database.engine", mock_engine):
        result = await check_db_connection(max_retries=2, backoff=0.01)
        assert result is True
        assert mock_engine.connect.call_count == 2


@pytest.mark.asyncio
async def test_readiness_probe_dynamic_recovery():
    """Verify /health/ready probe returns 503 on DB drop and recovers to 200 dynamically."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Healthy state
        resp1 = await client.get("/api/v1/health/ready")
        assert resp1.status_code == 200
        assert resp1.json()["status"] == "ready"

        # 2. Transient DB outage
        with patch("app.api.v1.health.check_db_connection", new_callable=AsyncMock) as mock_check:
            mock_check.return_value = False
            resp2 = await client.get("/api/v1/health/ready")
            assert resp2.status_code == 503
            assert resp2.json()["status"] == "not_ready"

        # 3. Dynamic recovery without service restart
        resp3 = await client.get("/api/v1/health/ready")
        assert resp3.status_code == 200
        assert resp3.json()["status"] == "ready"
