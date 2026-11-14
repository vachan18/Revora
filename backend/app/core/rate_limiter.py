"""Rate Limiting Utilities supporting IP and Token sliding-window enforcement."""

import hashlib
import time
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import RateLimitExceededError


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
            raise RateLimitExceededError(
                f"Rate limit exceeded ({max_requests} requests per minute). Please retry later."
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


# Global rate limiter instances tailored by endpoint sensitivity
rate_limiter = InMemoryRateLimiter(requests_per_minute=settings.RATE_LIMIT_PER_MINUTE)
ip_rate_limiter = InMemoryRateLimiter(requests_per_minute=settings.RATE_LIMIT_PER_MINUTE)
token_rate_limiter = InMemoryRateLimiter(requests_per_minute=300)
auth_rate_limiter = InMemoryRateLimiter(requests_per_minute=20)
webhook_rate_limiter = InMemoryRateLimiter(requests_per_minute=180)


def get_client_ip(request: Request) -> str:
    """Extract client IP address, safely parsing forward headers if available."""
    x_forwarded_for = request.headers.get("X-Forwarded-For")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    x_real_ip = request.headers.get("X-Real-IP")
    if x_real_ip:
        return x_real_ip.strip()
    return request.client.host if request.client else "127.0.0.1"


async def check_rate_limit(request: Request) -> None:
    """General API rate limiter: token-based if authenticated, IP-based otherwise."""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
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
