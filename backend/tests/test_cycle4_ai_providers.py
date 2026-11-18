"""Tests for Cycle 4 AI Providers Contract & Factory."""

import json
from unittest.mock import AsyncMock, patch

import pytest
import httpx

from app.core.exceptions import RevoraException
from app.review_engine.providers.anthropic_provider import AnthropicProvider
from app.review_engine.providers.factory import get_ai_provider
from app.review_engine.providers.gemini_provider import GeminiProvider
from app.review_engine.providers.groq_provider import GroqProvider
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.providers.ollama_provider import OllamaProvider
from app.review_engine.providers.openai_provider import OpenAIProvider


def test_factory_supported_providers():
    """Verify all advertised providers instantiate correctly with standard interfaces."""
    gemini = get_ai_provider("gemini", api_key="test_gemini_key")
    assert isinstance(gemini, GeminiProvider)
    assert gemini.provider_name == "gemini"

    openai = get_ai_provider("openai", api_key="test_openai_key")
    assert isinstance(openai, OpenAIProvider)
    assert openai.provider_name == "openai"

    anthropic = get_ai_provider("anthropic", api_key="test_anthropic_key")
    assert isinstance(anthropic, AnthropicProvider)
    assert anthropic.provider_name == "anthropic"

    groq = get_ai_provider("groq", api_key="test_groq_key")
    assert isinstance(groq, GroqProvider)
    assert groq.provider_name == "groq"

    ollama = get_ai_provider("ollama")
    assert isinstance(ollama, OllamaProvider)
    assert ollama.provider_name == "ollama"

    mock = get_ai_provider("mock")
    assert isinstance(mock, MockAIProvider)
    assert mock.provider_name == "mock"


def test_factory_unsupported_provider():
    """Verify unsupported provider name raises informative exception."""
    with pytest.raises(RevoraException) as exc:
        get_ai_provider("unknown_ai_xyz")
    assert "Unsupported AI provider" in str(exc.value)


@pytest.mark.asyncio
async def test_anthropic_provider_complete():
    """Verify Anthropic Claude completion format and parsing."""
    provider = AnthropicProvider(model_name="claude-3-5-sonnet-20241022", api_key="test_key")

    mock_resp_json = {
        "content": [{"type": "text", "text": json.dumps({"findings": []})}]
    }

    mock_response = httpx.Response(
        status_code=200,
        json=mock_resp_json,
        request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_response):
        res = await provider.complete("Analyze diff", system_prompt="Be concise", json_mode=True)
        assert json.loads(res) == {"findings": []}


@pytest.mark.asyncio
async def test_groq_provider_complete():
    """Verify Groq LPU completion format and parsing."""
    provider = GroqProvider(model_name="llama-3.3-70b-versatile", api_key="test_key")

    mock_resp_json = {
        "choices": [{"message": {"content": json.dumps({"findings": []})}}]
    }

    mock_response = httpx.Response(
        status_code=200,
        json=mock_resp_json,
        request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_response):
        res = await provider.complete("Analyze diff", json_mode=True)
        assert json.loads(res) == {"findings": []}


@pytest.mark.asyncio
async def test_provider_health_checks():
    """Verify health checks return false when unconfigured and true on valid completion."""
    prov_no_key = AnthropicProvider(api_key=None)
    assert await prov_no_key.check_health() is False

    mock_prov = MockAIProvider()
    assert await mock_prov.check_health() is True
