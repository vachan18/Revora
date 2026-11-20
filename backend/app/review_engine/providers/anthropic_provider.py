"""Anthropic Claude API Provider for REVORA Review Engine."""

import json
import re
from typing import Optional

import httpx

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.review_engine.providers.base import BaseAIProvider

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

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(ANTHROPIC_MESSAGES_URL, headers=headers, json=body)
            if resp.status_code != 200:
                logger.error(f"Anthropic API error ({resp.status_code}): {resp.text}")
                raise RevoraException(f"Anthropic API returned error: {resp.text}", status_code=resp.status_code)

            data = resp.json()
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
                    return cleaned

                return text_content
            except json.JSONDecodeError:
                # Return cleaned or raw text so downstream validators can attempt recovery
                return text_content
            except (KeyError, IndexError) as err:
                raise RevoraException(f"Malformed Anthropic API response: {err}") from err

    async def check_health(self) -> bool:
        if not self.api_key:
            return False
        try:
            res = await self.complete("Say 'healthy'", json_mode=False)
            return bool(res)
        except Exception:
            return False
