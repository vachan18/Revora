"""Anthropic Claude API Provider for REVORA Review Engine."""

import json
import re
from typing import Optional

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.network import get_ssrf_safe_client
from app.review_engine.providers.base import (
    BaseAIProvider,
    ProviderCompletion,
    coerce_token_count,
    raise_provider_http_error,
)

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_API_VERSION = "2023-06-01"


class AnthropicProvider(BaseAIProvider):
    """Anthropic Claude API provider implementing BaseAIProvider interface."""

    def __init__(self, model_name: Optional[str] = None, api_key: Optional[str] = None):
        model = model_name or settings.ANTHROPIC_MODEL_NAME or "claude-3-5-sonnet-20241022"
        key = api_key or settings.ANTHROPIC_API_KEY
        super().__init__(model_name=model, api_key=key)

    @property
    def provider_name(self) -> str:
        return "anthropic"

    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        completion = await self.generate(
            prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            temperature=temperature,
        )
        return completion.text

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> ProviderCompletion:
        if not self.api_key:
            raise RevoraException("ANTHROPIC_API_KEY is not configured.", status_code=500)

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
            "content-type": "application/json",
        }

        effective_system = system_prompt
        if json_mode:
            json_instruction = "\nCRITICAL: You must return ONLY a single valid JSON object. Do not include markdown code fences or explanatory text outside the JSON."
            effective_system = (system_prompt + json_instruction).strip()

        body = {
            "model": self.model_name,
            "max_tokens": 4096,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if effective_system:
            body["system"] = effective_system

        async with get_ssrf_safe_client(timeout=60.0) as client:
            resp = await client.post(ANTHROPIC_MESSAGES_URL, headers=headers, json=body)
            if resp.status_code != 200:
                raise_provider_http_error("Anthropic", resp)

            data = resp.json()
            usage = data.get("usage") or {}

            def _completion(text: str) -> ProviderCompletion:
                return ProviderCompletion(
                    text=text,
                    input_tokens=coerce_token_count(usage.get("input_tokens")),
                    output_tokens=coerce_token_count(usage.get("output_tokens")),
                    finish_reason=data.get("stop_reason"),
                )

            try:
                content_blocks = data.get("content", [])
                if not content_blocks:
                    raise RevoraException("Anthropic returned no response content blocks.")
                text_content = content_blocks[0].get("text", "")

                if json_mode:
                    # Clean markdown code blocks if present
                    cleaned = re.sub(r"^```(?:json)?\s*", "", text_content.strip())
                    cleaned = re.sub(r"\s*```$", "", cleaned.strip())
                    # Validate JSON parseability
                    json.loads(cleaned)
                    return _completion(cleaned)

                return _completion(text_content)
            except json.JSONDecodeError:
                # Return cleaned or raw text so downstream validators can attempt recovery
                return _completion(text_content)
            except (KeyError, IndexError) as err:
                raise RevoraException(f"Malformed Anthropic API response: {type(err).__name__}") from err

    async def check_health(self) -> bool:
        if not self.api_key:
            return False
        try:
            # Imported lazily: telemetry imports the provider package. Health checks are paid
            # calls, so they are recorded like any other.
            from app.review_engine.telemetry import instrumented_generate

            res = await instrumented_generate(self, "Say 'healthy'", json_mode=False)
            return bool(res)
        except Exception:
            return False
