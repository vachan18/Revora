"""Abstract Base AI Provider for REVORA Review Engine."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.core.exceptions import RevoraException
from app.core.logging import logger, scrub_sensitive_data

# Upper bound on how much of a provider error body is ever logged. Error bodies
# are only logged (scrubbed), never placed in exception messages, because
# exception text flows into failover error trails and API responses.
_ERROR_BODY_LOG_LIMIT = 200

# RevoraException.code for a non-2xx provider response; telemetry classifies these by HTTP status.
PROVIDER_HTTP_ERROR_CODE = "AI_PROVIDER_HTTP_ERROR"


@dataclass(frozen=True)
class ProviderCompletion:
    """Completion text plus the provider-reported usage, when available.

    Token counts are ``None`` when the provider did not report usage, which
    keeps "unknown" distinct from a genuine zero.
    """

    text: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    finish_reason: Optional[str] = None


def coerce_token_count(value: Any) -> Optional[int]:
    """Return a non-negative int token count, or None for missing/invalid values."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    return None


def raise_provider_http_error(provider_label: str, resp: httpx.Response) -> None:
    """Log a scrubbed, truncated error body and raise a body-free exception."""
    body = scrub_sensitive_data(resp.text or "")[:_ERROR_BODY_LOG_LIMIT]
    logger.error(f"{provider_label} API error ({resp.status_code}): {body}")
    raise RevoraException(
        f"{provider_label} API returned HTTP {resp.status_code}",
        code=PROVIDER_HTTP_ERROR_CODE,
        status_code=resp.status_code,
    )


class BaseAIProvider(ABC):
    def __init__(self, model_name: str, api_key: Optional[str] = None):
        self.model_name = model_name
        self.api_key = api_key

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the provider (e.g. 'gemini', 'openai', 'ollama', 'mock')."""
        pass

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        """Generate text completion from prompt."""
        pass

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> ProviderCompletion:
        """Generate a completion with usage metadata.

        Providers that can report token usage override this. The default keeps
        providers that only implement ``complete`` working, with unknown usage.
        """
        text = await self.complete(
            prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            temperature=temperature,
        )
        return ProviderCompletion(text=text)

    @abstractmethod
    async def check_health(self) -> bool:
        """Check provider connectivity and credentials."""
        pass
