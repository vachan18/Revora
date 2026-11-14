"""Test Rate Limiting."""

import pytest

from app.core.exceptions import RateLimitExceededError
from app.core.rate_limiter import InMemoryRateLimiter


def test_rate_limiter_threshold():
    limiter = InMemoryRateLimiter(requests_per_minute=3)
    key = "192.168.1.100"

    # 3 allowed requests
    limiter.check(key)
    limiter.check(key)
    limiter.check(key)

    # 4th request must raise RateLimitExceededError
    with pytest.raises(RateLimitExceededError):
        limiter.check(key)

