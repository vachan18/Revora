"""Ollama Local Model Provider for REVORA Review Engine."""

from typing import Optional

import httpx

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.network import get_ssrf_safe_client
from app.review_engine.providers.base import (
    BaseAIProvider,
    ProviderCompletion,
    coerce_token_count,
    raise_provider_http_error,
)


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
        async with get_ssrf_safe_client(timeout=120.0, allow_loopback=not settings.is_hosted) as client:
            try:
                resp = await client.post(url, json=body)
            except httpx.RequestError as exc:
                raise RevoraException(
                    f"Failed to connect to Ollama ({type(exc).__name__})", status_code=503
                ) from exc

            if resp.status_code != 200:
                raise_provider_http_error("Ollama", resp)

            data = resp.json()
            message = data.get("message", {})
            content = message.get("content")
            if content is None:
                raise RevoraException("Ollama response missing message content.")
            return ProviderCompletion(
                text=content,
                input_tokens=coerce_token_count(data.get("prompt_eval_count")),
                output_tokens=coerce_token_count(data.get("eval_count")),
                finish_reason=data.get("done_reason"),
            )

    async def check_health(self) -> bool:
        url = f"{self.base_url}/api/tags"
        try:
            async with get_ssrf_safe_client(timeout=5.0, allow_loopback=not settings.is_hosted) as client:
                resp = await client.get(url)
                return resp.status_code == 200
        except Exception:
            return False
