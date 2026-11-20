"""Tests for opt-in error tracking and request-ID correlation (#185)."""

from unittest.mock import patch

import pytest
from httpx import AsyncClient

from app.core import error_tracking
from app.core.config import settings


def test_resolve_request_id_accepts_well_formed_value():
    assert error_tracking.resolve_request_id("abc12345-req.ID_1") == "abc12345-req.ID_1"


@pytest.mark.parametrize("bad", [None, "", "short", "has space in it 123", "inj\r\nected-header", "x" * 65])
def test_resolve_request_id_replaces_unsafe_or_missing_value(bad):
    generated = error_tracking.resolve_request_id(bad)
    assert generated != bad
    assert len(generated) == 32 and generated.isalnum()


def test_scrub_event_filters_credentials_and_body():
    event = {
        "request": {
            "headers": {"Authorization": "Bearer secret", "Accept": "application/json", "Cookie": "a=b"},
            "cookies": {"a": "b"},
            "data": {"password": "hunter2"},
        }
    }

    scrubbed = error_tracking._scrub_event(event, {})["request"]

    assert scrubbed["headers"]["Authorization"] == "[Filtered]"
    assert scrubbed["headers"]["Cookie"] == "[Filtered]"
    assert scrubbed["headers"]["Accept"] == "application/json"
    assert "cookies" not in scrubbed and "data" not in scrubbed


def test_init_is_noop_without_dsn(monkeypatch):
    monkeypatch.setattr(error_tracking, "_initialized", False)
    monkeypatch.setattr(settings, "SENTRY_DSN", None)

    with patch("sentry_sdk.init") as init:
        assert error_tracking.init_error_tracking("api") is False

    init.assert_not_called()


def test_init_configures_privacy_safe_sentry(monkeypatch):
    monkeypatch.setattr(error_tracking, "_initialized", False)
    monkeypatch.setattr(settings, "SENTRY_DSN", "https://key@example.invalid/1")
    monkeypatch.setattr(settings, "SENTRY_TRACES_SAMPLE_RATE", 5.0)  # out of range -> clamped

    with patch("sentry_sdk.init") as init, patch("sentry_sdk.set_tag"):
        assert error_tracking.init_error_tracking("worker") is True

    kwargs = init.call_args.kwargs
    assert kwargs["send_default_pii"] is False
    assert kwargs["max_request_body_size"] == "never"
    assert kwargs["traces_sample_rate"] == 1.0
    assert kwargs["before_send"] is error_tracking._scrub_event
    monkeypatch.setattr(error_tracking, "_initialized", False)


def test_init_failure_does_not_crash_startup(monkeypatch):
    monkeypatch.setattr(error_tracking, "_initialized", False)
    monkeypatch.setattr(settings, "SENTRY_DSN", "https://key@example.invalid/1")

    with patch("sentry_sdk.init", side_effect=RuntimeError("bad dsn")):
        assert error_tracking.init_error_tracking("api") is False


@pytest.mark.asyncio
async def test_response_carries_generated_and_echoed_request_id(client: AsyncClient):
    generated = await client.get("/api/v1/health/live")
    assert len(generated.headers["X-Request-ID"]) == 32

    echoed = await client.get("/api/v1/health/live", headers={"X-Request-ID": "trace-abc-12345"})
    assert echoed.headers["X-Request-ID"] == "trace-abc-12345"

    rejected = await client.get("/api/v1/health/live", headers={"X-Request-ID": "bad id!"})
    assert rejected.headers["X-Request-ID"] != "bad id!"
