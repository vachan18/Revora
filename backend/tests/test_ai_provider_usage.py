"""Provider usage capture and provider error redaction (#117)."""

import json
import logging
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.core.exceptions import RevoraException
from app.core.logging import scrub_sensitive_data
from app.review_engine.failover import FailoverProviderRouter
from app.review_engine.providers.anthropic_provider import AnthropicProvider
from app.review_engine.providers.base import BaseAIProvider, ProviderCompletion, coerce_token_count
from app.review_engine.providers.gemini_provider import GeminiProvider, gemini_model_url
from app.review_engine.providers.groq_provider import GroqProvider
from app.review_engine.providers.mock_provider import MockAIProvider
from app.review_engine.providers.ollama_provider import OllamaProvider
from app.review_engine.providers.openai_provider import OpenAIProvider
from app.review_engine.validator import FindingValidator

FAKE_ANTHROPIC_KEY = "sk-ant-api03-" + "A" * 40
FAKE_GROQ_KEY = "gsk_" + "B" * 40
FAKE_GEMINI_KEY = "AIza" + "C" * 35
FAKE_GITHUB_TOKEN = "ghp_" + "D" * 36
FINDINGS_JSON = json.dumps({"findings": []})


def _response(url: str, payload: dict, status_code: int = 200) -> httpx.Response:
    return httpx.Response(status_code=status_code, json=payload, request=httpx.Request("POST", url))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider", "payload", "expected"),
    [
        (
            AnthropicProvider(model_name="claude-x", api_key="k"),
            {
                "content": [{"type": "text", "text": FINDINGS_JSON}],
                "usage": {"input_tokens": 120, "output_tokens": 30},
                "stop_reason": "end_turn",
            },
            (120, 30, "end_turn"),
        ),
        (
            OpenAIProvider(model_name="gpt-x", api_key="k"),
            {
                "choices": [{"message": {"content": FINDINGS_JSON}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 200, "completion_tokens": 40, "total_tokens": 240},
            },
            (200, 40, "stop"),
        ),
        (
            GroqProvider(model_name="llama-x", api_key="k"),
            {
                "choices": [{"message": {"content": FINDINGS_JSON}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7},
            },
            (11, 7, "stop"),
        ),
        (
            GeminiProvider(model_name="gemini-x", api_key="k"),
            {
                "candidates": [{"content": {"parts": [{"text": FINDINGS_JSON}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 15, "totalTokenCount": 105},
            },
            (90, 15, "STOP"),
        ),
        (
            OllamaProvider(model_name="llama3", base_url="http://ollama.local"),
            {"message": {"content": FINDINGS_JSON}, "prompt_eval_count": 50, "eval_count": 9, "done_reason": "stop"},
            (50, 9, "stop"),
        ),
    ],
)
async def test_generate_parses_provider_usage(provider, payload, expected):
    resp = _response("https://provider.test", payload)
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=resp):
        completion = await provider.generate("Analyze diff", system_prompt="Be concise")

    assert isinstance(completion, ProviderCompletion)
    assert json.loads(completion.text) == {"findings": []}
    assert (completion.input_tokens, completion.output_tokens, completion.finish_reason) == expected


@pytest.mark.asyncio
async def test_missing_usage_is_unknown_not_zero():
    provider = OpenAIProvider(model_name="gpt-x", api_key="k")
    resp = _response("https://provider.test", {"choices": [{"message": {"content": "ok"}}]})
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=resp):
        completion = await provider.generate("hi", json_mode=False)

    assert completion.text == "ok"
    assert completion.input_tokens is None
    assert completion.output_tokens is None


@pytest.mark.asyncio
async def test_complete_still_returns_plain_text():
    provider = GroqProvider(model_name="llama-x", api_key="k")
    resp = _response(
        "https://provider.test",
        {"choices": [{"message": {"content": FINDINGS_JSON}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}},
    )
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=resp):
        assert await provider.complete("Analyze diff") == FINDINGS_JSON


@pytest.mark.parametrize("value", [None, -1, "12", 3.5, True])
def test_coerce_token_count_rejects_invalid_values(value):
    assert coerce_token_count(value) is None


@pytest.mark.asyncio
async def test_default_generate_wraps_complete_for_legacy_providers():
    class LegacyProvider(BaseAIProvider):
        @property
        def provider_name(self) -> str:
            return "legacy"

        async def complete(self, prompt, system_prompt="", json_mode=True, temperature=0.2):
            return "legacy-text"

        async def check_health(self) -> bool:
            return True

    completion = await LegacyProvider(model_name="legacy-1").generate("p")
    assert completion == ProviderCompletion(text="legacy-text")


@pytest.mark.asyncio
async def test_mock_generate_reports_deterministic_usage_and_honours_complete_override():
    class Overridden(MockAIProvider):
        async def complete(self, *args, **kwargs):
            return "x" * 40

    completion = await Overridden().generate("p" * 400, system_prompt="s" * 40)
    assert completion.text == "x" * 40
    assert completion.input_tokens == 110
    assert completion.output_tokens == 10


@pytest.mark.parametrize("model", ["gemini-2.5-pro", "gemini-1.5-flash-002", "gemini_exp.1"])
def test_gemini_model_url_accepts_real_model_ids(model):
    assert gemini_model_url(model) == f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def test_gemini_model_url_rejects_empty_model():
    with pytest.raises(RevoraException):
        gemini_model_url("")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model",
    ["../../v1/files", "gemini/../x", "x?alt=sse", "x#frag", "x%2F..", "gemini pro", "x:streamGenerateContent/y",
     ".hidden", "a" * 101, "gemini\nevil"],
)  # fmt: skip
async def test_gemini_rejects_model_names_that_could_change_the_request_path(model):
    """CodeQL py/partial-ssrf: the model id is a URL path segment and must not alter the endpoint."""
    provider = GeminiProvider(model_name=model, api_key="k")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as post:
        with pytest.raises(RevoraException) as exc:
            await provider.generate("hi", json_mode=False)
    assert exc.value.status_code == 400
    post.assert_not_called()


@pytest.mark.asyncio
async def test_gemini_key_is_sent_in_header_not_url():
    provider = GeminiProvider(model_name="gemini-x", api_key=FAKE_GEMINI_KEY)
    resp = _response("https://provider.test", {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=resp) as post:
        await provider.generate("hi", json_mode=False)

    url = post.call_args.args[0]
    assert FAKE_GEMINI_KEY not in url
    assert "key=" not in url
    assert post.call_args.kwargs["headers"]["x-goog-api-key"] == FAKE_GEMINI_KEY


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider",
    [
        AnthropicProvider(model_name="claude-x", api_key="k"),
        OpenAIProvider(model_name="gpt-x", api_key="k"),
        GroqProvider(model_name="llama-x", api_key="k"),
        GeminiProvider(model_name="gemini-x", api_key="k"),
        OllamaProvider(model_name="llama3", base_url="http://ollama.local"),
    ],
)
async def test_provider_error_body_never_reaches_exception_and_is_scrubbed_in_logs(provider, caplog):
    body = {"error": f"bad request; echo: SECRET_PROMPT_TEXT key={FAKE_ANTHROPIC_KEY} {FAKE_GITHUB_TOKEN}"}
    resp = _response("https://provider.test", body, status_code=429)

    with (
        caplog.at_level(logging.ERROR, logger="revora"),
        patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=resp),
        pytest.raises(RevoraException) as exc,
    ):
        await provider.generate("hi")

    assert exc.value.status_code == 429
    assert "API error (429)" in caplog.text
    assert "SECRET_PROMPT_TEXT" not in str(exc.value)
    assert FAKE_ANTHROPIC_KEY not in str(exc.value)
    assert FAKE_ANTHROPIC_KEY not in caplog.text
    assert FAKE_GITHUB_TOKEN not in caplog.text


def test_scrubber_covers_anthropic_and_groq_keys():
    scrubbed = scrub_sensitive_data(f"a {FAKE_ANTHROPIC_KEY} b {FAKE_GROQ_KEY}")
    assert FAKE_ANTHROPIC_KEY not in scrubbed
    assert FAKE_GROQ_KEY not in scrubbed
    assert "[REDACTED_ANTHROPIC_KEY]" in scrubbed
    assert "[REDACTED_GROQ_KEY]" in scrubbed


@pytest.mark.asyncio
async def test_failover_error_trail_and_503_message_are_scrubbed(caplog):
    class LeakyProvider(MockAIProvider):
        @property
        def provider_name(self) -> str:
            return "leaky"

        async def complete(self, *args, **kwargs):
            raise RuntimeError(f"upstream said {FAKE_GROQ_KEY} " + "z" * 500)

    router = FailoverProviderRouter(
        providers=[LeakyProvider()], priority_order=["leaky"], allow_mock_fallback=False
    )

    with caplog.at_level(logging.WARNING, logger="revora"), pytest.raises(RevoraException) as exc:
        await router.execute_with_failover(lambda p: p.complete("prompt"))

    assert exc.value.status_code == 503
    assert "Provider 'leaky' call failed" in caplog.text
    assert FAKE_GROQ_KEY not in str(exc.value)
    assert FAKE_GROQ_KEY not in caplog.text
    assert "z" * 300 not in str(exc.value)


def test_validator_does_not_log_raw_model_output(caplog):
    raw = f"not json at all {FAKE_GITHUB_TOKEN} SOURCE_CODE_SNIPPET"
    with caplog.at_level(logging.WARNING, logger="revora"):
        assert FindingValidator.parse_raw_llm_output(raw) == []
    assert "Failed to decode LLM response" in caplog.text
    assert "SOURCE_CODE_SNIPPET" not in caplog.text

    malformed = json.dumps({"findings": [{"category": "bug", "title": "t", "line_start": "SECRET_LINE"}]})
    with caplog.at_level(logging.WARNING, logger="revora"):
        FindingValidator.parse_raw_llm_output(malformed)
    assert "Skipping malformed finding item" in caplog.text
    assert "SECRET_LINE" not in caplog.text
