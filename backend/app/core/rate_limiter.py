"""Distributed Redis-Backed Sliding-Window Rate Limiter Engine with Seamless Local Fallback.

Supports:
- Distributed synchronization across multiple API workers/containers via Redis ZSET.
- Atomic Lua script execution to prevent race conditions under high concurrent load.
- Redis-outage policy per tier (Issue #222): security tiers (auth, token, IP) fail closed in hosted
  environments (503 RATE_LIMIT_UNAVAILABLE); webhook ingestion tiers always degrade to the local
  InMemoryRateLimiter so verified GitHub deliveries are never dropped.
- Tiered limiters: IP, Token/User, Auth (brute-force defense), and Webhook ingestion.
- HTTP 429 response metadata: Retry-After, X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset.
"""

import hashlib
import ipaddress
import threading
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import RateLimitExceededError, RateLimitUnavailableError
from app.core.logging import logger

# Per-process counts of requests decided while Redis was unavailable, keyed by (tier, outcome)
# where outcome is "rejected" (fail-closed) or "fallback" (in-memory). Rendered on /metrics.
_degraded_counts: Dict[Tuple[str, str], int] = defaultdict(int)
_degraded_lock = threading.Lock()


def _record_degraded(tier: str, outcome: str) -> None:
    with _degraded_lock:
        _degraded_counts[(tier, outcome)] += 1


def render_metrics() -> str:
    """Prometheus text for rate-limiter degradation (per process)."""
    lines = [
        "# HELP revora_rate_limit_degraded_total Requests decided while the Redis rate-limit backend was unavailable.",
        "# TYPE revora_rate_limit_degraded_total counter",
    ]
    with _degraded_lock:
        snapshot = sorted(_degraded_counts.items())
    for (tier, outcome), count in snapshot:
        lines.append(f'revora_rate_limit_degraded_total{{tier="{tier}",outcome="{outcome}"}} {count}')
    return "\n".join(lines) + "\n"

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    redis = None
    REDIS_AVAILABLE = False


# Atomic Lua script for sliding window counter
LUA_SLIDING_WINDOW_SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local req_id = ARGV[4]
local window_start = now - window

-- Prune requests older than the sliding window
redis.call('ZREMRANGEBYSCORE', key, 0, window_start)

-- Count remaining requests in current window
local count = redis.call('ZCARD', key)

if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local oldest_ts = now
    if #oldest > 1 then
        oldest_ts = tonumber(oldest[2])
    end
    local reset = math.max(1, math.ceil(window - (now - oldest_ts)))
    return {0, count, reset}
end

-- Add current request and reset expiration
redis.call('ZADD', key, now, req_id)
redis.call('EXPIRE', key, math.ceil(window + 5))
return {1, count + 1, math.ceil(window)}
"""


class InMemoryRateLimiter:
    """Sliding-window in-memory rate limiter per IP address, user identifier, or client token."""

    def __init__(self, requests_per_minute: int = 120):
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, List[float]] = defaultdict(list)

    def check(self, key: str, limit: Optional[int] = None) -> None:
        """Check and record a request. Raises RateLimitExceededError if threshold is reached."""
        max_requests = limit if limit is not None else self.requests_per_minute
        now = time.time()
        window_start = now - 60.0

        # Evict timestamps older than 60 seconds
        self.requests[key] = [t for t in self.requests[key] if t > window_start]

        if len(self.requests[key]) >= max_requests:
            oldest = self.requests[key][0] if self.requests[key] else now
            reset_seconds = max(1, int(60.0 - (now - oldest)))
            raise RateLimitExceededError(
                f"Rate limit exceeded ({max_requests} requests per minute). Please retry later.",
                retry_after=reset_seconds,
                limit=max_requests,
                remaining=0,
            )

        self.requests[key].append(now)

    def get_info(self, key: str, limit: Optional[int] = None) -> Tuple[int, int, int]:
        """Return (limit, remaining, reset_seconds)."""
        max_requests = limit if limit is not None else self.requests_per_minute
        now = time.time()
        window_start = now - 60.0
        active_requests = [t for t in self.requests.get(key, []) if t > window_start]
        remaining = max(0, max_requests - len(active_requests))
        reset_seconds = int(60.0 - (now - active_requests[0])) if active_requests else 0
        return max_requests, remaining, max(0, reset_seconds)

    def reset(self, key: Optional[str] = None) -> None:
        """Clear rate limit history for a key or all keys (useful for test suites)."""
        if key:
            self.requests.pop(key, None)
        else:
            self.requests.clear()


class RedisSlidingWindowRateLimiter:
    """Distributed Redis sliding-window rate limiter with automatic in-memory fallback."""

    def __init__(
        self,
        requests_per_minute: int = 120,
        redis_url: Optional[str] = None,
        key_prefix: str = "revora:ratelimit",
        fail_closed: Optional[bool] = None,
        tier: str = "api",
    ):
        """``fail_closed=None`` follows ``settings.rate_limit_fail_closed`` (hosted → closed);
        ``False`` pins a tier to in-memory degradation (webhook ingestion)."""
        self.requests_per_minute = requests_per_minute
        self.redis_url = redis_url or settings.REDIS_URL
        self.key_prefix = key_prefix
        self.fail_closed = fail_closed
        self.tier = tier
        self.fallback = InMemoryRateLimiter(requests_per_minute=requests_per_minute)

        self._client: Optional[Any] = None
        self._script_sha: Optional[str] = None
        self._redis_healthy = True
        self._last_health_check = 0.0

    def should_fail_closed(self) -> bool:
        """Effective outage policy for this limiter (evaluated per call so config changes apply)."""
        return self.fail_closed if self.fail_closed is not None else settings.rate_limit_fail_closed

    def _get_client(self) -> Optional[Any]:
        if not REDIS_AVAILABLE:
            return None

        now = time.time()
        # If Redis marked unhealthy, retry connection probing every 10 seconds
        if not self._redis_healthy and (now - self._last_health_check < 10.0):
            return None

        if self._client is None:
            try:
                self._client = redis.Redis.from_url(
                    self.redis_url,
                    socket_connect_timeout=0.2,
                    socket_timeout=0.2,
                    decode_responses=True,
                )
                self._script_sha = self._client.script_load(LUA_SLIDING_WINDOW_SCRIPT)
                self._redis_healthy = True
            except Exception as e:
                self._redis_healthy = False
                self._last_health_check = now
                logger.warning(
                    f"Redis rate limiter unavailable at {self.redis_url} ({e}). "
                    "Operating in seamless local in-memory fallback mode."
                )
                return None

        return self._client

    def check(self, key: str, limit: Optional[int] = None, window_seconds: float = 60.0) -> None:
        """Atomically enforce sliding window limit. Falls back to in-memory on any Redis fault."""
        max_requests = limit if limit is not None else self.requests_per_minute
        client = self._get_client()

        if client is not None:
            redis_key = f"{self.key_prefix}:{key}"
            now = time.time()
            req_id = str(uuid4())

            try:
                if not self._script_sha:
                    self._script_sha = client.script_load(LUA_SLIDING_WINDOW_SCRIPT)

                # Returns: {allowed (0 or 1), count, reset_seconds}
                res = client.evalsha(
                    self._script_sha,
                    1,
                    redis_key,
                    now,
                    window_seconds,
                    max_requests,
                    req_id,
                )

                allowed = int(res[0])
                _count = int(res[1])
                reset_sec = int(res[2])

                if allowed == 0:
                    raise RateLimitExceededError(
                        f"Rate limit exceeded ({max_requests} requests per minute). Please retry later.",
                        retry_after=reset_sec,
                        limit=max_requests,
                        remaining=0,
                    )
                return
            except RateLimitExceededError:
                raise
            except Exception as exc:
                self._redis_healthy = False
                self._last_health_check = time.time()
                logger.warning(
                    f"Redis error during rate check for '{key}' ({exc}). Falling back to in-memory limiter."
                )

        # Outage handling (Issues #108, #222): security tiers follow the environment policy
        # (hosted → fail closed); ingestion tiers are pinned to in-memory degradation.
        if self.should_fail_closed():
            _record_degraded(self.tier, "rejected")
            logger.error(
                "Redis rate limiter unavailable; fail-closed policy rejected a '%s' tier request.",
                self.tier,
            )
            raise RateLimitUnavailableError(retry_after=30, limit=max_requests)

        _record_degraded(self.tier, "fallback")

        # Fallback in-memory check
        self.fallback.check(key, limit=max_requests)

    def get_info(self, key: str, limit: Optional[int] = None) -> Tuple[int, int, int]:
        max_requests = limit if limit is not None else self.requests_per_minute
        client = self._get_client()
        if client is not None:
            redis_key = f"{self.key_prefix}:{key}"
            try:
                now = time.time()
                window_start = now - 60.0
                pipe = client.pipeline()
                pipe.zremrangebyscore(redis_key, 0, window_start)
                pipe.zcard(redis_key)
                pipe.zrange(redis_key, 0, 0, withscores=True)
                _, count, oldest = pipe.execute()
                remaining = max(0, max_requests - count)
                reset_sec = max(0, int(60.0 - (now - oldest[0][1]))) if oldest else 0
                return max_requests, remaining, reset_sec
            except Exception:  # noqa: S110
                pass
        return self.fallback.get_info(key, limit=max_requests)

    def reset(self, key: Optional[str] = None) -> None:
        """Clear rate limit history in Redis and local fallback."""
        self.fallback.reset(key)
        client = self._get_client()
        if client is not None:
            try:
                if key:
                    client.delete(f"{self.key_prefix}:{key}")
                else:
                    keys = client.keys(f"{self.key_prefix}:*")
                    if keys:
                        client.delete(*keys)
            except Exception:  # noqa: S110
                pass


# Global distributed rate limiter instances tailored by endpoint sensitivity & domain (Issue #108).
# Security tiers follow the environment outage policy (fail closed when hosted). Webhook ingestion
# tiers (webhook IP, repository, organization) are pinned fail-open: deliveries are HMAC-verified and
# GitHub does not retry failed deliveries automatically, so a Redis outage must not drop them (#222).
rate_limiter = RedisSlidingWindowRateLimiter(requests_per_minute=settings.RATE_LIMIT_PER_MINUTE, tier="api")
ip_rate_limiter = RedisSlidingWindowRateLimiter(requests_per_minute=settings.RATE_LIMIT_PER_MINUTE, tier="ip")
token_rate_limiter = RedisSlidingWindowRateLimiter(requests_per_minute=settings.RATE_LIMIT_TOKEN_PER_MINUTE, tier="token")
auth_rate_limiter = RedisSlidingWindowRateLimiter(requests_per_minute=settings.RATE_LIMIT_AUTH_PER_MINUTE, tier="auth")
webhook_rate_limiter = RedisSlidingWindowRateLimiter(
    requests_per_minute=settings.RATE_LIMIT_WEBHOOK_PER_MINUTE, tier="webhook", fail_closed=False
)
org_rate_limiter = RedisSlidingWindowRateLimiter(
    requests_per_minute=settings.RATE_LIMIT_ORG_PER_MINUTE, tier="org", fail_closed=False
)
repo_rate_limiter = RedisSlidingWindowRateLimiter(
    requests_per_minute=settings.RATE_LIMIT_REPO_PER_MINUTE, tier="repo", fail_closed=False
)

if settings.is_hosted and settings.RATE_LIMIT_FAIL_CLOSED is False:
    logger.warning(
        "RATE_LIMIT_FAIL_CLOSED=false in hosted environment '%s': auth and API rate limits fall back to "
        "per-process in-memory counters during Redis outages (brute-force protection is weakened).",
        settings.ENVIRONMENT,
    )


def _clean_ip_string(raw: str) -> str:
    """Normalize raw IP string by stripping whitespace, IPv6 brackets, and trailing port numbers."""
    cleaned = raw.strip().strip("[]")
    if ":" in cleaned and "." in cleaned:
        # IPv4 with port e.g. 192.168.1.1:8080
        parts = cleaned.split(":")
        if len(parts) == 2 and parts[1].isdigit():
            cleaned = parts[0]
    return cleaned


def parse_trusted_proxies(trusted_str: str) -> List[Any]:
    """Parse comma-separated CIDR blocks, IPs, or hostnames into network objects or string literals."""
    entries: List[Any] = []
    for raw in trusted_str.split(","):
        item = _clean_ip_string(raw)
        if not item:
            continue
        try:
            net = ipaddress.ip_network(item, strict=False)
            entries.append(net)
        except ValueError:
            entries.append(item.lower())
    return entries


def is_trusted_proxy(ip_or_host: Optional[str]) -> bool:
    """Check if an IP address or hostname belongs to the trusted reverse proxy list."""
    if not ip_or_host:
        return False
    clean = _clean_ip_string(ip_or_host)
    trusted_entries = parse_trusted_proxies(settings.TRUSTED_PROXIES)

    # Literal hostname match (e.g., 'testclient', 'localhost')
    if clean.lower() in [e for e in trusted_entries if isinstance(e, str)]:
        return True

    try:
        addr = ipaddress.ip_address(clean)
        for entry in trusted_entries:
            if isinstance(entry, (ipaddress.IPv4Network, ipaddress.IPv6Network)):  # noqa: SIM102
                if addr in entry:
                    return True
    except ValueError:
        pass
    return False


def get_client_ip(request: Request) -> str:
    """Extract client IP address by strictly validating proxy hops (Issue #108).

    1. If the direct socket peer (request.client.host) is not a trusted proxy,
       all forwarding headers (X-Forwarded-For, X-Real-IP) are untrusted and IGNORED
       to prevent spoofing.
    2. If the peer is a trusted proxy, X-Forwarded-For is parsed from right to left,
       peeling back trusted proxies. The first untrusted IP is the legitimate client IP.
    3. Malformed IP strings are rejected and fall back safely to peer IP.
    """
    raw_peer = request.client.host if request.client and request.client.host else "127.0.0.1"
    peer_ip = _clean_ip_string(raw_peer)

    # Direct connection from untrusted client: reject forwarding headers
    if not is_trusted_proxy(peer_ip):
        return peer_ip

    # Peer is a trusted proxy: parse X-Forwarded-For
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        hops = [_clean_ip_string(h) for h in xff.split(",") if _clean_ip_string(h)]
        # Traverse from right to left (closest proxy to furthest client)
        for hop in reversed(hops):
            try:
                ipaddress.ip_address(hop)
            except ValueError:
                continue
            if not is_trusted_proxy(hop):
                return hop
        # If all hops in chain were trusted proxies, return the leftmost valid hop
        if hops:
            try:
                ipaddress.ip_address(hops[0])
                return hops[0]
            except ValueError:
                pass

    # Fallback to X-Real-IP if peer is trusted
    x_real_ip = request.headers.get("X-Real-IP")
    if x_real_ip:
        clean_real = _clean_ip_string(x_real_ip)
        try:
            ipaddress.ip_address(clean_real)
            return clean_real
        except ValueError:
            pass

    return peer_ip


async def check_rate_limit(request: Request) -> None:
    """General API rate limiter: token-based if authenticated, IP-based otherwise."""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
        token_rate_limiter.check(f"token:{token_hash}")
    else:
        cookie_token = request.cookies.get("revora_access_token")
        if cookie_token:
            token_hash = hashlib.sha256(cookie_token.encode("utf-8")).hexdigest()[:16]
            token_rate_limiter.check(f"token:{token_hash}")
        else:
            client_ip = get_client_ip(request)
            ip_rate_limiter.check(f"ip:{client_ip}")


async def check_auth_rate_limit(request: Request) -> None:
    """Strict IP-based rate limiter for login and registration endpoints to prevent brute force."""
    client_ip = get_client_ip(request)
    auth_rate_limiter.check(f"auth:ip:{client_ip}")


async def check_webhook_rate_limit(request: Request) -> None:
    """Dedicated rate limiter for webhook ingestion endpoints."""
    client_ip = get_client_ip(request)
    webhook_rate_limiter.check(f"webhook:ip:{client_ip}")


def check_account_rate_limit(org_id: str) -> None:
    """Per-account/organization rate limiter to prevent tenant starvation."""
    if org_id:
        org_rate_limiter.check(f"org:{org_id}")


def check_repository_rate_limit(repo_id: str) -> None:
    """Per-repository rate limiter to control webhook and review job throughput."""
    if repo_id:
        repo_rate_limiter.check(f"repo:{repo_id}")
