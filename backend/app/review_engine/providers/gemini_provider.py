"""Google Gemini API Provider for REVORA Review Engine."""

import re
import string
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

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

# Gemini model ids are short tokens such as "gemini-2.5-pro" or "gemini-1.5-flash-002". The id
# becomes a URL path segment, so anything else (slashes, "..", "?", "#", "%", whitespace) is
# rejected rather than allowed to change which endpoint on the API host is called.
_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
_MODEL_NAME_ALPHABET = {ch: ch for ch in string.ascii_letters + string.digits + "._-"}


def gemini_model_url(model_name: str) -> str:
    """Build the generateContent URL for a validated model id."""
    if not isinstance(model_name, str) or not _MODEL_NAME_RE.fullmatch(model_name) or ".." in model_name:
        raise RevoraException("Invalid Gemini model name.", status_code=400)
    # Rebuild the segment from the fixed alphabet, so the path can only ever contain these
    # characters (defence in depth on top of the check above).
    segment = "".join(_MODEL_NAME_ALPHABET[ch] for ch in model_name)
    return f"{GEMINI_BASE_URL}/{segment}:generateContent"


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
            raise RevoraException("GEMINI_API_KEY is not configured.", status_code=500)

        # The key travels in a header, never the URL, so it cannot leak through
        # httpx exception messages or access logs that record request URLs.
        url = gemini_model_url(self.model_name)
        headers = {"x-goog-api-key": self.api_key}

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

        async with get_ssrf_safe_client(timeout=60.0) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code != 200:
                raise_provider_http_error("Gemini", resp)

            data = resp.json()
            try:
                candidates = data.get("candidates", [])
                if not candidates:
                    raise RevoraException("Gemini returned no response candidates.")
                usage = data.get("usageMetadata") or {}
                return ProviderCompletion(
                    text=candidates[0]["content"]["parts"][0]["text"],
                    input_tokens=coerce_token_count(usage.get("promptTokenCount")),
                    output_tokens=coerce_token_count(usage.get("candidatesTokenCount")),
                    finish_reason=candidates[0].get("finishReason"),
                )
            except (KeyError, IndexError) as err:
                raise RevoraException(f"Malformed Gemini API response: {type(err).__name__}") from err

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
