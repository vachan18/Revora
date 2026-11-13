"""Google Gemini API Provider for REVORA Review Engine."""

import json
from typing import Optional
import httpx
from app.core.config import settings
from app.core.exceptions import RevoraException
from app.core.logging import logger
from app.review_engine.providers.base import BaseAIProvider

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider(BaseAIProvider):
    def __init__(self, model_name: Optional[str] = None, api_key: Optional[str] = None):
        model = model_name or settings.AI_MODEL_NAME or "gemini-1.5-pro"
        key = api_key or settings.GEMINI_API_KEY
        super().__init__(model_name=model, api_key=key)

    @property
    def provider_name(self) -> str:
        return "gemini"

    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        json_mode: bool = True,
        temperature: float = 0.2,
    ) -> str:
        if not self.api_key:
            raise RevoraException("GEMINI_API_KEY is not configured.", status_code=500)

        url = f"{GEMINI_BASE_URL}/{self.model_name}:generateContent?key={self.api_key}"
        
        contents = [{"role": "user", "parts": [{"text": prompt}]}]
        body = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
            },
        }

        if system_prompt:
            body["systemInstruction"] = {
                "parts": [{"text": system_prompt}]
            }

        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=body)
            if resp.status_code != 200:
                logger.error(f"Gemini API error ({resp.status_code}): {resp.text}")
                raise RevoraException(f"Gemini API returned error: {resp.text}", status_code=resp.status_code)
            
            data = resp.json()
            try:
                candidates = data.get("candidates", [])
                if not candidates:
                    raise RevoraException("Gemini returned no response candidates.")
                return candidates[0]["content"]["parts"][0]["text"]
            except (KeyError, IndexError) as err:
                raise RevoraException(f"Malformed Gemini API response: {err}")

    async def check_health(self) -> bool:
        if not self.api_key:
            return False
        try:
            res = await self.complete("Say 'healthy'", json_mode=False)
            return bool(res)
        except Exception:
            return False
