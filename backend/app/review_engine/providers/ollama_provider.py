"""Ollama Local Model Provider for REVORA Review Engine."""

import json
from typing import Optional
import httpx
from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.review_engine.providers.base import BaseAIProvider


class OllamaProvider(BaseAIProvider):
    def __init__(
        self,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        model = model_name or settings.OLLAMA_MODEL_NAME or "llama3"
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        super().__init__(model_name=model, api_key=api_key)

    @property
    def provider_name(self) -> str:
        return "ollama"

    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        body = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }

        if json_mode:
            body["format"] = "json"

        url = f"{self.base_url}/api/chat"
        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(url, json=body)
            except httpx.RequestError as exc:
                raise RevoraException(f"Failed to connect to Ollama at {self.base_url}: {exc}", status_code=503)

            if resp.status_code != 200:
                logger.error(f"Ollama API error ({resp.status_code}): {resp.text}")
                raise RevoraException(f"Ollama returned error: {resp.text}", status_code=resp.status_code)

            data = resp.json()
            message = data.get("message", {})
            content = message.get("content")
            if content is None:
                raise RevoraException("Ollama response missing message content.")
            return content

    async def check_health(self) -> bool:
        url = f"{self.base_url}/api/tags"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url)
                return resp.status_code == 200
        except Exception:
            return False
