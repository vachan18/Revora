"""Tests for proxy-aware distributed rate limiting, spoofing defense, and outage behavior (Issue #108)."""

import pytest
from starlette.requests import Request

from app.core.exceptions import RateLimitExceededError
from app.core.rate_limiter import (
    RedisSlidingWindowRateLimiter,
    _clean_ip_string,
    check_account_rate_limit,
    check_repository_rate_limit,
    get_client_ip,
    is_trusted_proxy,
    org_rate_limiter,
    repo_rate_limiter,
)


def make_mock_request(
    client_host: str = "127.0.0.1",
    headers: dict = None,
) -> Request:
    """Helper to create a lightweight mock Starlette Request."""
    headers = headers or {}
    # Convert header dict into raw ASGI scope headers (list of 2-tuples of bytes)
    scope_headers = [
        (k.lower().encode("latin-1"), v.encode("latin-1"))
        for k, v in headers.items()
    ]
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "headers": scope_headers,
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_clean_ip_string():
    """Verify IP normalization for ports and brackets."""
    assert _clean_ip_string("  192.168.1.1  ") == "192.168.1.1"
    assert _clean_ip_string("[2001:db8::1]") == "2001:db8::1"
    assert _clean_ip_string("192.168.1.1:8080") == "192.168.1.1"
    assert _clean_ip_string("::1") == "::1"


def test_is_trusted_proxy():
    """Verify trusted proxy network and hostname detection."""
    assert is_trusted_proxy("127.0.0.1") is True
    assert is_trusted_proxy("::1") is True
    assert is_trusted_proxy("10.0.5.20") is True  # 10.0.0.0/8
    assert is_trusted_proxy("172.16.1.100") is True  # 172.16.0.0/12
    assert is_trusted_proxy("192.168.1.50") is True  # 192.168.0.0/16
    assert is_trusted_proxy("testclient") is True

    # Untrusted public IPs
    assert is_trusted_proxy("203.0.113.195") is False
    assert is_trusted_proxy("8.8.8.8") is False
    assert is_trusted_proxy(None) is False
    assert is_trusted_proxy("") is False


def test_untrusted_direct_peer_ignores_spoofed_headers():
    """Direct connection from untrusted peer must ignore X-Forwarded-For and X-Real-IP."""
    req = make_mock_request(
        client_host="203.0.113.195",
        headers={
            "X-Forwarded-For": "1.1.1.1, 8.8.8.8",
            "X-Real-IP": "10.0.0.1",
        },
    )
    # Peer is not trusted, so headers are ignored
    assert get_client_ip(req) == "203.0.113.195"


def test_trusted_proxy_single_hop():
    """Trusted proxy hop forwards client IP correctly."""
    req = make_mock_request(
        client_host="10.0.1.5",
        headers={"X-Forwarded-For": "203.0.113.50"},
    )
    assert get_client_ip(req) == "203.0.113.50"


def test_trusted_proxy_multi_hop_right_to_left_defense():
    """Right-to-left parsing peels back trusted hops and isolates the first untrusted IP, ignoring spoofed prefixes."""
    # Chain: [spoofed_ip, legitimate_client_ip, intermediate_trusted_proxy] -> direct peer (trusted)
    req = make_mock_request(
        client_host="127.0.0.1",
        headers={"X-Forwarded-For": "8.8.8.8, 203.0.113.77, 10.0.0.1"},
    )
    # Traversal from right:
    # 1. 10.0.0.1 is trusted proxy -> peel back
    # 2. 203.0.113.77 is untrusted -> legitimate client IP!
    # 3. 8.8.8.8 was spoofed by client -> ignored!
    assert get_client_ip(req) == "203.0.113.77"


def test_trusted_proxy_all_hops_trusted_fallback():
    """If all hops in XFF chain are trusted, return the leftmost valid hop."""
    req = make_mock_request(
        client_host="127.0.0.1",
        headers={"X-Forwarded-For": "10.0.0.1, 192.168.1.1"},
    )
    assert get_client_ip(req) == "10.0.0.1"


def test_trusted_proxy_fallback_to_x_real_ip():
    """When X-Forwarded-For is absent, trusted proxy may supply X-Real-IP."""
    req = make_mock_request(
        client_host="172.16.0.2",
        headers={"X-Real-IP": "203.0.113.99"},
    )
    assert get_client_ip(req) == "203.0.113.99"


def test_malformed_ip_headers_safe_fallback():
    """Malformed headers do not crash and fall back safely to peer IP."""
    req = make_mock_request(
        client_host="10.0.0.5",
        headers={"X-Forwarded-For": "<script>alert(1)</script>, not-an-ip"},
    )
    assert get_client_ip(req) == "10.0.0.5"


def test_account_and_repository_rate_limit_partitioning():
    """Verify that org and repo rate limiters partition correctly and enforce quotas."""
    org_rate_limiter.reset()
    repo_rate_limiter.reset()

    org_id = "test-org-42"
    repo_id = "test-repo-99"

    # Enforce org limit
    for _ in range(5):
        check_account_rate_limit(org_id)

    # Enforce repo limit
    for _ in range(5):
        check_repository_rate_limit(repo_id)

    # Verify triggering threshold with custom small limit
    with pytest.raises(RateLimitExceededError) as exc_org:
        org_rate_limiter.check(f"org:{org_id}", limit=5)
    assert exc_org.value.status_code == 429
    assert exc_org.value.limit == 5

    with pytest.raises(RateLimitExceededError) as exc_repo:
        repo_rate_limiter.check(f"repo:{repo_id}", limit=5)
    assert exc_repo.value.status_code == 429
    assert exc_repo.value.limit == 5


def test_outage_fail_closed_behavior():
    """Fail-closed policy raises 503 when Redis is unavailable, while fail-open falls back to in-memory.

    Issue #222: an unavailable limiter is a service outage (503 RATE_LIMIT_UNAVAILABLE), not the client
    exceeding a limit (429), so the status contract changed from 429 to 503.
    """
    # Fail-closed limiter with unreachable Redis
    limiter_fail_closed = RedisSlidingWindowRateLimiter(
        requests_per_minute=10,
        redis_url="redis://unreachable-host-9999.invalid:6379/0",
        key_prefix="test:failclosed",
        fail_closed=True,
    )
    limiter_fail_closed._client = None
    limiter_fail_closed._redis_healthy = False

    with pytest.raises(RateLimitExceededError) as exc_info:
        limiter_fail_closed.check("client_fail_closed_key")
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "RATE_LIMIT_UNAVAILABLE"
    assert "Rate limit service temporarily unavailable" in exc_info.value.message
    assert exc_info.value.retry_after == 30

    # Fail-open / graceful degradation limiter with unreachable Redis
    limiter_fail_open = RedisSlidingWindowRateLimiter(
        requests_per_minute=5,
        redis_url="redis://unreachable-host-9999.invalid:6379/0",
        key_prefix="test:failopen",
        fail_closed=False,
    )
    limiter_fail_open._client = None
    limiter_fail_open._redis_healthy = False
    limiter_fail_open.reset("client_fail_open_key")

    # Should not raise; safely uses in-memory fallback
    limiter_fail_open.check("client_fail_open_key")
