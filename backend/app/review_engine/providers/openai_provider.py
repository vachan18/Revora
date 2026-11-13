"""OpenAI API Provider for REVORA Review Engine."""

import json
from typing import Optional
import httpx
from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.review_engine.providers.base import BaseAIProvider

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"


class OpenAIProvider(BaseAIProvider):
    def __init__(self, model_name: Optional[str] = None, api_key: Optional[str] = None):
        model = model_name or settings.OPENAI_MODEL_NAME or "gpt-4o-mini"
        key = api_key or settings.OPENAI_API_KEY
        super().__init__(model_name=model, api_key=key)

    @property
    def provider_name(self) -> str:
        return "openai"

    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        if not self.api_key:
            raise RevoraException("OPENAI_API_KEY is not configured.", status_code=500)

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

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

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(OPENAI_CHAT_URL, headers=headers, json=body)
            if resp.status_code != 200:
                logger.error(f"OpenAI API error ({resp.status_code}): {resp.text}")
                raise RevoraException(f"OpenAI API returned error: {resp.text}", status_code=resp.status_code)

            data = resp.json()
            try:
                choices = data.get("choices", [])
                if not choices:
                    raise RevoraException("OpenAI returned no completion choices.")
                return choices[0]["message"]["content"]
            except (KeyError, IndexError) as err:
                raise RevoraException(f"Malformed OpenAI API response: {err}")

    async def check_health(self) -> bool:
        if not self.api_key:
            return False
        try:
            res = await self.complete("Say 'healthy'", json_mode=False)
            return bool(res)
        except Exception:
            return False
