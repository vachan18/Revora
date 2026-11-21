"""Multi-Provider Dynamic Failover and Circuit Breaker Engine (Issue #58)."""

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from app.core.exceptions import RevoraException
from app.core.logging import logger, scrub_sensitive_data
from app.review_engine.providers.base import BaseAIProvider
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.telemetry import (
    OUTCOME_SKIPPED_CIRCUIT_OPEN,
    OUTCOME_SKIPPED_UNCONFIGURED,
    failover_attempt,
    record_skipped_provider,
)

# Error text from providers can contain request echoes or credentials; it is
# scrubbed and bounded before it reaches logs, error trails, or 503 messages.
_ERROR_TEXT_LIMIT = 200


def _safe_error_text(exc: BaseException) -> str:
    return scrub_sensitive_data(f"{type(exc).__name__}: {exc}")[:_ERROR_TEXT_LIMIT]


class CircuitState(str, Enum):
    CLOSED = "closed"        # Healthy, requests flow normally
    OPEN = "open"            # Failing, fast-fail or skip provider
    HALF_OPEN = "half_open"  # Cooldown elapsed, trial request allowed


@dataclass
class CircuitMetrics:
    failure_count: int = 0
    success_count: int = 0
    consecutive_failures: int = 0
    last_failure_time: Optional[float] = None
    state: CircuitState = CircuitState.CLOSED
    last_state_change: float = field(default_factory=time.time)


@dataclass
class FailoverExecutionResult:
    response: Any
    provider_used: str
    model_used: str
    fallback_occurred: bool
    fallback_chain: List[str]
    duration_ms: int
    error_trail: Dict[str, str] = field(default_factory=dict)


class CircuitBreaker:
    """Tracks provider failure rates and enforces circuit trip / recovery transitions."""

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout_seconds: float = 300.0,  # 5 minutes
        half_open_success_threshold: int = 1,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout_seconds = recovery_timeout_seconds
        self.half_open_success_threshold = half_open_success_threshold
        self._metrics: Dict[str, CircuitMetrics] = {}

    def get_metrics(self, provider_name: str) -> CircuitMetrics:
        if provider_name not in self._metrics:
            self._metrics[provider_name] = CircuitMetrics()
        return self._metrics[provider_name]

    def get_state(self, provider_name: str) -> CircuitState:
        metrics = self.get_metrics(provider_name)
        now = time.time()

        if metrics.state == CircuitState.OPEN:  # noqa: SIM102
            if metrics.last_failure_time and (now - metrics.last_failure_time) >= self.recovery_timeout_seconds:
                # Transition to HALF_OPEN to attempt recovery
                metrics.state = CircuitState.HALF_OPEN
                metrics.last_state_change = now
                logger.info(f"Circuit breaker for provider '{provider_name}' transitioned from OPEN to HALF_OPEN")

        return metrics.state

    def can_execute(self, provider_name: str) -> bool:
        state = self.get_state(provider_name)
        return state in (CircuitState.CLOSED, CircuitState.HALF_OPEN)

    def record_success(self, provider_name: str) -> None:
        metrics = self.get_metrics(provider_name)
        metrics.success_count += 1
        metrics.consecutive_failures = 0

        if metrics.state == CircuitState.HALF_OPEN:
            metrics.state = CircuitState.CLOSED
            metrics.last_state_change = time.time()
            metrics.failure_count = 0
            logger.info(f"Circuit breaker for provider '{provider_name}' recovered to CLOSED state.")

    def record_failure(self, provider_name: str, error: Optional[Exception] = None) -> None:
        metrics = self.get_metrics(provider_name)
        now = time.time()
        metrics.failure_count += 1
        metrics.consecutive_failures += 1
        metrics.last_failure_time = now

        err_msg = f" ({_safe_error_text(error)})" if error else ""
        if metrics.state == CircuitState.HALF_OPEN:
            # Immediate trip back to OPEN
            metrics.state = CircuitState.OPEN
            metrics.last_state_change = now
            logger.warning(f"Circuit breaker for provider '{provider_name}' tripped back to OPEN after test failure{err_msg}")
        elif metrics.consecutive_failures >= self.failure_threshold:
            metrics.state = CircuitState.OPEN
            metrics.last_state_change = now
            logger.warning(
                f"Circuit breaker tripped to OPEN for provider '{provider_name}' after {metrics.consecutive_failures} "
                f"consecutive failures{err_msg}. Trip duration: {self.recovery_timeout_seconds}s"
            )

    def reset(self, provider_name: Optional[str] = None) -> None:
        if provider_name:
            self._metrics[provider_name] = CircuitMetrics()
        else:
            self._metrics.clear()


class FailoverProviderRouter:
    """Priority router that tries primary provider and falls back to secondary on 429/500/503/timeout."""

    DEFAULT_PRIORITY_ORDER = ["gemini", "anthropic", "openai", "groq"]

    def __init__(
        self,
        providers: Optional[List[BaseAIProvider]] = None,
        priority_order: Optional[List[str]] = None,
        circuit_breaker: Optional[CircuitBreaker] = None,
        allow_mock_fallback: bool = True,
    ):
        self.circuit_breaker = circuit_breaker or CircuitBreaker()
        self.allow_mock_fallback = allow_mock_fallback

        self._providers_map: Dict[str, BaseAIProvider] = {}
        if providers:
            for p in providers:
                self._providers_map[p.provider_name.lower()] = p

        self.priority_order = [p.lower() for p in (priority_order or self.DEFAULT_PRIORITY_ORDER)]

    def register_provider(self, provider: BaseAIProvider) -> None:
        self._providers_map[provider.provider_name.lower()] = provider

    def get_provider(self, provider_name: str) -> Optional[BaseAIProvider]:
        p_name = provider_name.lower()
        if p_name in self._providers_map:
            return self._providers_map[p_name]
        try:
            prov = get_ai_provider(provider_name=p_name)
            self._providers_map[p_name] = prov
            return prov
        except Exception:
            return None

    async def execute_with_failover(
        self,
        operation: Callable[[BaseAIProvider], Any],
        preferred_provider: Optional[str] = None,
    ) -> FailoverExecutionResult:
        """Execute async operation against healthy providers in priority order with circuit breaking."""
        start_time = time.perf_counter()

        # Build execution order
        chain: List[str] = []
        if preferred_provider:
            chain.append(preferred_provider.lower())
        for p in self.priority_order:
            if p not in chain:
                chain.append(p)

        error_trail: Dict[str, str] = {}
        attempted_chain: List[str] = []
        # Telemetry: one chain id per logical request; position 0 is the preferred provider.
        chain_id = str(uuid.uuid4())

        for position, provider_name in enumerate(chain):
            if not self.circuit_breaker.can_execute(provider_name):
                logger.info(f"Skipping provider '{provider_name}' - circuit breaker is OPEN")
                error_trail[provider_name] = "Circuit breaker OPEN"
                registered = self._providers_map.get(provider_name)
                record_skipped_provider(
                    provider_name,
                    registered.model_name if registered else None,
                    OUTCOME_SKIPPED_CIRCUIT_OPEN,
                    chain_id,
                    position,
                )
                continue

            provider = self.get_provider(provider_name)
            if not provider:
                error_trail[provider_name] = "Provider not configured"
                record_skipped_provider(provider_name, None, OUTCOME_SKIPPED_UNCONFIGURED, chain_id, position)
                continue

            attempted_chain.append(provider_name)

            try:
                with failover_attempt(chain_id, position, is_fallback=position > 0):
                    result = await operation(provider)
                self.circuit_breaker.record_success(provider_name)

                duration_ms = int((time.perf_counter() - start_time) * 1000)
                fallback_occurred = len(attempted_chain) > 1

                if fallback_occurred:
                    logger.warning(
                        f"AI review failover succeeded with provider '{provider_name}' "
                        f"after failures on: {attempted_chain[:-1]}"
                    )

                return FailoverExecutionResult(
                    response=result,
                    provider_used=provider_name,
                    model_used=provider.model_name,
                    fallback_occurred=fallback_occurred,
                    fallback_chain=attempted_chain,
                    duration_ms=duration_ms,
                    error_trail=error_trail,
                )
            except Exception as exc:
                err_str = _safe_error_text(exc)
                logger.warning(f"Provider '{provider_name}' call failed: {err_str}")
                error_trail[provider_name] = err_str
                self.circuit_breaker.record_failure(provider_name, exc)

        # If all real providers failed or were open, check mock fallback
        if self.allow_mock_fallback:
            mock_prov = self.get_provider("mock")
            if mock_prov:
                logger.warning("All primary/secondary AI providers failed. Falling back to MockAIProvider.")
                try:
                    with failover_attempt(chain_id, len(chain), is_fallback=True):
                        result = await operation(mock_prov)
                    duration_ms = int((time.perf_counter() - start_time) * 1000)
                    return FailoverExecutionResult(
                        response=result,
                        provider_used="mock",
                        model_used=mock_prov.model_name,
                        fallback_occurred=True,
                        fallback_chain=attempted_chain + ["mock"],
                        duration_ms=duration_ms,
                        error_trail=error_trail,
                    )
                except Exception as m_exc:
                    error_trail["mock"] = _safe_error_text(m_exc)

        duration_ms = int((time.perf_counter() - start_time) * 1000)
        raise RevoraException(
            f"All AI providers in failover chain exhausted: {error_trail}",
            status_code=503,
        )
