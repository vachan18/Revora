"""Redis-outage policy for rate limiting: per-tier fail-closed vs. fail-open (Issue #222)."""

from typing import Iterator

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core import rate_limiter as rl
from app.core.config import settings
from app.core.exceptions import RateLimitUnavailableError, register_exception_handlers


def _redis_down(limiter: rl.RedisSlidingWindowRateLimiter) -> None:
    """Simulate a Redis outage inside the 10 s re-probe window (no network involved)."""
    limiter._client = None
    limiter._redis_healthy = False
    limiter._last_health_check = 10**12  # far future: _get_client() keeps returning None


@pytest.fixture
def hosted(monkeypatch) -> Iterator[None]:
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "RATE_LIMIT_FAIL_CLOSED", None)
    yield


@pytest.fixture
def development(monkeypatch) -> Iterator[None]:
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "RATE_LIMIT_FAIL_CLOSED", None)
    yield


@pytest.fixture(autouse=True)
def _restore_limiters() -> Iterator[None]:
    """Snapshot the module-level limiters' health so tests cannot leak an 'outage' into others."""
    limiters = [
        rl.rate_limiter,
        rl.ip_rate_limiter,
        rl.token_rate_limiter,
        rl.auth_rate_limiter,
        rl.webhook_rate_limiter,
        rl.org_rate_limiter,
        rl.repo_rate_limiter,
    ]
    saved = [(lim, lim._client, lim._redis_healthy, lim._last_health_check) for lim in limiters]
    yield
    for lim, client, healthy, last in saved:
        lim._client, lim._redis_healthy, lim._last_health_check = client, healthy, last
        lim.fallback.reset()


# --- Policy resolution -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("environment", "explicit", "expected"),
    [
        ("production", None, True),
        ("prod", None, True),
        ("uat", None, True),
        ("staging", None, True),
        ("development", None, False),
        ("test", None, False),
        ("production", False, False),  # explicit opt-out is honoured (and warned about)
        ("development", True, True),
    ],
)
def test_effective_policy(monkeypatch, environment, explicit, expected):
    monkeypatch.setattr(settings, "ENVIRONMENT", environment)
    monkeypatch.setattr(settings, "RATE_LIMIT_FAIL_CLOSED", explicit)
    assert settings.rate_limit_fail_closed is expected
    assert rl.auth_rate_limiter.should_fail_closed() is expected


@pytest.mark.parametrize("limiter_name", ["webhook_rate_limiter", "org_rate_limiter", "repo_rate_limiter"])
def test_ingestion_tiers_are_pinned_fail_open(monkeypatch, limiter_name):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "RATE_LIMIT_FAIL_CLOSED", True)
    assert getattr(rl, limiter_name).should_fail_closed() is False


# --- Behaviour during an outage --------------------------------------------------------------


@pytest.mark.parametrize("limiter_name", ["auth_rate_limiter", "token_rate_limiter", "ip_rate_limiter"])
def test_security_tiers_reject_with_503_when_hosted_and_redis_down(hosted, limiter_name):
    limiter = getattr(rl, limiter_name)
    _redis_down(limiter)
    with pytest.raises(RateLimitUnavailableError) as exc:
        limiter.check(f"{limiter_name}:client")
    assert exc.value.status_code == 503
    assert exc.value.code == "RATE_LIMIT_UNAVAILABLE"
    assert exc.value.retry_after == 30


def test_security_tiers_fall_back_in_memory_in_development(development):
    _redis_down(rl.auth_rate_limiter)
    rl.auth_rate_limiter.check("auth:ip:dev-client")  # no exception


def test_webhook_ingestion_keeps_flowing_when_hosted_and_redis_down(hosted):
    for limiter in (rl.webhook_rate_limiter, rl.org_rate_limiter, rl.repo_rate_limiter):
        _redis_down(limiter)
    for _ in range(3):
        rl.webhook_rate_limiter.check("webhook:ip:140.82.112.1")
        rl.check_repository_rate_limit("123456")
        rl.check_account_rate_limit("org-1")


def test_in_memory_fallback_still_enforces_limits(hosted):
    """Fail-open is degradation, not no limit: the per-process limiter still rejects floods."""
    limiter = rl.RedisSlidingWindowRateLimiter(requests_per_minute=3, tier="webhook", fail_closed=False)
    _redis_down(limiter)
    for _ in range(3):
        limiter.check("flood")
    with pytest.raises(rl.RateLimitExceededError) as exc:
        limiter.check("flood")
    assert exc.value.status_code == 429


# --- HTTP contract ---------------------------------------------------------------------------


def _app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)

    @app.post("/login")
    async def login(request: Request):
        await rl.check_auth_rate_limit(request)
        return {"ok": True}

    @app.post("/webhook")
    async def webhook(request: Request):
        await rl.check_webhook_rate_limit(request)
        return {"ok": True}

    return app


def test_auth_endpoint_returns_503_with_retry_after_during_hosted_outage(hosted):
    _redis_down(rl.auth_rate_limiter)
    resp = TestClient(_app()).post("/login")
    assert resp.status_code == 503
    assert resp.headers["Retry-After"] == "30"
    assert resp.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"


def test_webhook_endpoint_still_accepts_during_hosted_outage(hosted):
    _redis_down(rl.webhook_rate_limiter)
    resp = TestClient(_app()).post("/webhook")
    assert resp.status_code == 200


# --- Observability ---------------------------------------------------------------------------


def test_degradation_counter_rendered_for_metrics(hosted):
    before = dict(rl._degraded_counts)
    _redis_down(rl.auth_rate_limiter)
    _redis_down(rl.webhook_rate_limiter)
    with pytest.raises(RateLimitUnavailableError):
        rl.auth_rate_limiter.check("auth:ip:metrics")
    rl.webhook_rate_limiter.check("webhook:ip:metrics")

    assert rl._degraded_counts[("auth", "rejected")] == before.get(("auth", "rejected"), 0) + 1
    assert rl._degraded_counts[("webhook", "fallback")] == before.get(("webhook", "fallback"), 0) + 1
    text = rl.render_metrics()
    assert "# TYPE revora_rate_limit_degraded_total counter" in text
    assert 'revora_rate_limit_degraded_total{tier="auth",outcome="rejected"}' in text
    assert 'revora_rate_limit_degraded_total{tier="webhook",outcome="fallback"}' in text
