"""Cycle 2: Distributed Redis Sliding-Window Rate Limiter Engine Tests."""

from unittest.mock import MagicMock

import pytest
from httpx import AsyncClient

from app.core.exceptions import RateLimitExceededError
from app.core.rate_limiter import (
    InMemoryRateLimiter,
    RedisSlidingWindowRateLimiter,
    auth_rate_limiter,
)


def test_in_memory_sliding_window_enforcement():
    limiter = InMemoryRateLimiter(requests_per_minute=3)
    key = "test_ip_1"
    limiter.reset(key)

    limiter.check(key)
    limiter.check(key)
    limiter.check(key)

    with pytest.raises(RateLimitExceededError) as exc_info:
        limiter.check(key)

    assert "Rate limit exceeded" in str(exc_info.value.message)
    assert exc_info.value.retry_after > 0
    assert exc_info.value.limit == 3
    assert exc_info.value.remaining == 0


def test_redis_sliding_window_with_fallback_on_unreachable_redis():
    """Ensure that if Redis is unavailable or disconnected, the rate limiter falls back seamlessly."""
    limiter = RedisSlidingWindowRateLimiter(
        requests_per_minute=2,
        redis_url="redis://nonexistent-host-99999.invalid:6379/0",
        key_prefix="test:failover",
    )
    key = "failover_key"
    limiter.reset(key)

    # First 2 requests succeed in fallback mode
    limiter.check(key)
    limiter.check(key)

    # 3rd request should raise RateLimitExceededError via fallback
    with pytest.raises(RateLimitExceededError) as exc_info:
        limiter.check(key)

    assert exc_info.value.limit == 2


def test_redis_sliding_window_lua_pipeline_simulation():
    """Simulate successful Redis evalsha script response."""
    limiter = RedisSlidingWindowRateLimiter(requests_per_minute=5, key_prefix="test:lua")
    mock_redis = MagicMock()
    # Mock evalsha returning: [allowed=1, count=1, reset_sec=60]
    mock_redis.evalsha.return_value = [1, 1, 60]
    limiter._client = mock_redis
    limiter._redis_healthy = True
    limiter._script_sha = "mock_sha_123"

    # Should not raise
    limiter.check("client_test_key")
    assert mock_redis.evalsha.called

    # Now simulate quota reached: [allowed=0, count=5, reset_sec=42]
    mock_redis.evalsha.return_value = [0, 5, 42]
    with pytest.raises(RateLimitExceededError) as exc_info:
        limiter.check("client_test_key")

    assert exc_info.value.retry_after == 42
    assert exc_info.value.limit == 5


@pytest.mark.asyncio
async def test_api_429_response_headers(client: AsyncClient):
    """Verify that HTTP 429 response contains Retry-After and X-RateLimit headers."""
    auth_rate_limiter.reset()

    # Repeatedly hit auth endpoint to trigger 429
    ip = "192.0.2.77"
    headers = {"X-Forwarded-For": ip}

    responses = []
    for _ in range(25):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "WrongPassword123!"},
            headers=headers,
        )
        responses.append(resp)
        if resp.status_code == 429:
            break

    last_resp = responses[-1]
    assert last_resp.status_code == 429
    assert "Retry-After" in last_resp.headers
    assert "X-RateLimit-Limit" in last_resp.headers
    assert "X-RateLimit-Reset" in last_resp.headers
    assert last_resp.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

    auth_rate_limiter.reset()
