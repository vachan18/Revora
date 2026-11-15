"""AI Provider Factory."""

from typing import Optional

from app.core.config import settings
from app.core.exceptions import RevoraException
from app.review_engine.providers.anthropic_provider import AnthropicProvider
from app.review_engine.providers.base import BaseAIProvider
from app.review_engine.providers.gemini_provider import GeminiProvider
from app.review_engine.providers.groq_provider import GroqProvider
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.providers.ollama_provider import OllamaProvider
from app.review_engine.providers.openai_provider import OpenAIProvider


def get_ai_provider(
    provider_name: Optional[str] = None,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
) -> BaseAIProvider:
    """Instantiate configured or requested AI provider."""
    target_provider = (provider_name or settings.AI_PROVIDER).lower()

    if target_provider == "gemini":
        return GeminiProvider(model_name=model_name, api_key=api_key)
    elif target_provider == "openai":
        return OpenAIProvider(model_name=model_name, api_key=api_key)
    elif target_provider == "anthropic":
        return AnthropicProvider(model_name=model_name, api_key=api_key)
    elif target_provider == "groq":
        return GroqProvider(model_name=model_name, api_key=api_key)
    elif target_provider == "ollama":
        return OllamaProvider(model_name=model_name, api_key=api_key)
    elif target_provider == "mock":
        return MockAIProvider(model_name=model_name or "mock-v1")
    else:
        raise RevoraException(
            f"Unsupported AI provider: '{target_provider}'. Supported: gemini, openai, anthropic, groq, ollama, mock.",
            status_code=400,
        )
