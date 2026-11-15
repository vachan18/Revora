"""Tests for Issue #58: Multi-Provider Dynamic Failover & Circuit Breaker Engine."""

import pytest

from app.core.exceptions import RevoraException
from app.review_engine.failover import (
    CircuitBreaker,
    CircuitState,
    FailoverProviderRouter,
)
from app.review_engine.providers.mock_provider import MockAIProvider


def test_circuit_breaker_transitions():
    """Verify circuit breaker transitions: CLOSED -> OPEN after 3 failures, and resets on success."""
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout_seconds=0.1)

    assert cb.get_state("gemini") == CircuitState.CLOSED
    assert cb.can_execute("gemini") is True

    # Record 2 failures -> should remain closed
    cb.record_failure("gemini", Exception("429 Too Many Requests"))
    cb.record_failure("gemini", Exception("503 Service Unavailable"))
    assert cb.get_state("gemini") == CircuitState.CLOSED

    # 3rd failure -> trips to OPEN
    cb.record_failure("gemini", Exception("500 Internal Server Error"))
    assert cb.get_state("gemini") == CircuitState.OPEN
    assert cb.can_execute("gemini") is False

    # Wait for recovery timeout
    import time
    time.sleep(0.15)
    assert cb.get_state("gemini") == CircuitState.HALF_OPEN
    assert cb.can_execute("gemini") is True

    # Trial success closes the circuit
    cb.record_success("gemini")
    assert cb.get_state("gemini") == CircuitState.CLOSED


@pytest.mark.asyncio
async def test_failover_router_automatic_secondary_routing():
    """Verify router automatically fails over from primary to secondary when primary raises 429."""
    class FailingPrimaryProvider(MockAIProvider):
        @property
        def provider_name(self) -> str:
            return "primary_failing"

        async def complete(self, *args, **kwargs):
            raise RevoraException("429 Resource has been exhausted (rate limit).", status_code=429)

    class HealthySecondaryProvider(MockAIProvider):
        @property
        def provider_name(self) -> str:
            return "secondary_healthy"

        async def complete(self, *args, **kwargs):
            return '{"findings": []}'

    failing = FailingPrimaryProvider()
    healthy = HealthySecondaryProvider()

    router = FailoverProviderRouter(
        providers=[failing, healthy],
        priority_order=["primary_failing", "secondary_healthy"],
        allow_mock_fallback=False,
    )

    async def sample_op(p):
        return await p.complete("test prompt")

    res = await router.execute_with_failover(sample_op)

    assert res.provider_used == "secondary_healthy"
    assert res.fallback_occurred is True
    assert "primary_failing" in res.fallback_chain
    assert "secondary_healthy" in res.fallback_chain
    assert res.response == '{"findings": []}'


@pytest.mark.asyncio
async def test_failover_router_mock_fallback_when_all_fail():
    """Verify router falls back to MockAIProvider if all configured providers fail."""
    class AlwaysFailingProvider(MockAIProvider):
        @property
        def provider_name(self) -> str:
            return "broken_p1"

        async def complete(self, *args, **kwargs):
            raise RevoraException("503 Service Unavailable", status_code=503)

    broken = AlwaysFailingProvider()
    router = FailoverProviderRouter(
        providers=[broken],
        priority_order=["broken_p1"],
        allow_mock_fallback=True,
    )

    async def sample_op(p):
        return await p.complete("test prompt")

    res = await router.execute_with_failover(sample_op)
    assert res.provider_used == "mock"
    assert res.fallback_occurred is True
