"""Groq API Provider for REVORA Review Engine (Ultra-low latency inference)."""

from typing import Optional

import httpx

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.review_engine.providers.base import BaseAIProvider

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqProvider(BaseAIProvider):
    """Groq LPU API provider implementing BaseAIProvider interface."""

    def __init__(self, model_name: Optional[str] = None, api_key: Optional[str] = None):
        model = model_name or settings.GROQ_MODEL_NAME or "llama-3.3-70b-versatile"
        key = api_key or settings.GROQ_API_KEY
        super().__init__(model_name=model, api_key=key)

    @property
    def provider_name(self) -> str:
        return "groq"

    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        if not self.api_key:
            raise RevoraException("GROQ_API_KEY is not configured.", status_code=500)

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # Groq strict requirement: If response_format is json_object,
        # at least one message must explicitly contain the word 'json'.
        if json_mode:
            has_json = any("json" in m["content"].lower() for m in messages)
            if not has_json:
                messages[0]["content"] += "\n\nOutput format must be valid JSON."

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        body = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
        }

        if json_mode:
            body["response_format"] = {"type": "json_object"}

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(GROQ_CHAT_URL, headers=headers, json=body)
            if resp.status_code != 200:
                logger.error(f"Groq API error ({resp.status_code}): {resp.text}")
                raise RevoraException(f"Groq API returned error: {resp.text}", status_code=resp.status_code)

            data = resp.json()
            try:
                choices = data.get("choices", [])
                if not choices:
                    raise RevoraException("Groq returned no completion choices.")
                return choices[0]["message"]["content"]
            except (KeyError, IndexError) as err:
                raise RevoraException(f"Malformed Groq API response: {err}") from err

    async def check_health(self) -> bool:
        if not self.api_key:
            return False
        try:
            res = await self.complete("Say 'healthy'", json_mode=False)
            return bool(res)
        except Exception:
            return False
