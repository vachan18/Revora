"""Rate Limiting Utilities."""

import time
from collections import defaultdict
from typing import Dict, List

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import RateLimitExceededError


class InMemoryRateLimiter:
    """Sliding-window in-memory rate limiter per IP address or client token."""

    def __init__(self, requests_per_minute: int = 120):
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, List[float]] = defaultdict(list)

    def check(self, key: str) -> None:
        now = time.time()
        window_start = now - 60.0

        # Evict timestamps older than 60 seconds
        self.requests[key] = [t for t in self.requests[key] if t > window_start]

        if len(self.requests[key]) >= self.requests_per_minute:
            raise RateLimitExceededError()

        self.requests[key].append(now)


rate_limiter = InMemoryRateLimiter(requests_per_minute=settings.RATE_LIMIT_PER_MINUTE)


async def check_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "127.0.0.1"
    rate_limiter.check(client_ip)

