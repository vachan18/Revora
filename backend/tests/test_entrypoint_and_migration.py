"""Unit tests for container entrypoint and database readiness waiter."""

from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import settings
from scripts.wait_for_db import wait_for_database


@pytest.mark.asyncio
async def test_wait_for_database_success_immediate():
    """Test wait_for_database when connection succeeds immediately."""
    with patch("scripts.wait_for_db.check_db_connection", new_callable=AsyncMock) as mock_check:
        mock_check.return_value = True
        result = await wait_for_database(max_retries=3, delay_seconds=0.01)
        assert result is True
        assert mock_check.call_count == 1


@pytest.mark.asyncio
async def test_wait_for_database_success_after_retries():
    """Test wait_for_database recovers after transient failures."""
    with patch("scripts.wait_for_db.check_db_connection", new_callable=AsyncMock) as mock_check:
        mock_check.side_effect = [False, False, True]
        result = await wait_for_database(max_retries=5, delay_seconds=0.01)
        assert result is True
        assert mock_check.call_count == 3


@pytest.mark.asyncio
async def test_wait_for_database_failure_exhausted():
    """Test wait_for_database returns False after exceeding max retries."""
    with patch("scripts.wait_for_db.check_db_connection", new_callable=AsyncMock) as mock_check:
        mock_check.return_value = False
        result = await wait_for_database(max_retries=3, delay_seconds=0.01)
        assert result is False
        assert mock_check.call_count == 3


def test_auto_migrate_setting_default():
    """Test AUTO_MIGRATE is configurable and defaults to True."""
    assert hasattr(settings, "AUTO_MIGRATE")
    assert settings.AUTO_MIGRATE is True
