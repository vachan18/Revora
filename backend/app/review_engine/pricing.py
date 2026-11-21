"""AI model pricing used to estimate the cost of each provider call (Issue #117).

Costs are estimates from public list prices, not invoices. Prices are matched by
provider and the longest model-name prefix, so dated snapshots such as
``claude-sonnet-4-5-20250929`` resolve to their family entry.

A model with no price is reported as ``unpriced`` (cost ``None``), never as $0,
so dashboards and budgets cannot silently under-count spend. Operators can add
or correct prices without a deploy through ``AI_MODEL_PRICING_JSON``.

List prices verified 2026-11-21 against:
- Anthropic: Claude API model table (first-party API rates).
- OpenAI: developers.openai.com/api/docs/pricing (via published rate trackers).
- Google: Gemini/Vertex AI pricing pages; base tier (prompts up to 200K tokens).
- Groq: groq.com on-demand pricing.
Tiered prices (long-prompt tiers, batch, cache reads) are not modelled; the base
tier is used, so long-context Gemini calls are under-estimated.
Retired or unverified models (e.g. claude-3-5-sonnet, gemini-1.5-pro) are left
unpriced on purpose rather than guessed.
"""

from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Dict, Optional, Tuple

from app.core.ai_pricing import ModelPrice, PricingConfigError, parse_pricing_overrides
from app.core.config import settings
from app.core.logging import logger

__all__ = ["ModelPrice", "PricingConfigError", "estimate_cost", "lookup_price", "parse_pricing_overrides"]

PRICING_VERSION = "2026-11-21"

PRICING_STATUS_PRICED = "priced"
PRICING_STATUS_FREE = "free"
PRICING_STATUS_UNPRICED = "unpriced"
PRICING_STATUS_NO_USAGE = "no_usage"

# Providers that never bill per token (self-hosted or offline).
FREE_PROVIDERS = frozenset({"ollama", "mock"})

_MILLION = Decimal(1_000_000)
_COST_QUANTUM = Decimal("0.000001")


def _p(input_usd: str, output_usd: str) -> ModelPrice:
    return ModelPrice(Decimal(input_usd), Decimal(output_usd))


# USD per million tokens, keyed by provider then model-name prefix.
DEFAULT_PRICES: Dict[str, Dict[str, ModelPrice]] = {
    "anthropic": {
        "claude-fable-5-2": _p("8", "40"),
        "claude-fable-5-1": _p("10", "50"),
        "claude-fable-5": _p("10", "50"),
        "claude-opus-5-5": _p("4", "20"),
        "claude-opus-5": _p("5", "25"),
        "claude-opus-4-8": _p("5", "25"),
        "claude-opus-4-7": _p("5", "25"),
        "claude-opus-4-6": _p("5", "25"),
        "claude-sonnet-5-5": _p("2", "10"),
        "claude-sonnet-5": _p("2", "10"),
        "claude-sonnet-4-6": _p("3", "15"),
        "claude-sonnet-4-5": _p("3", "15"),
        "claude-haiku-5-5": _p("0.10", "0.50"),
        "claude-haiku-4-5": _p("1", "5"),
    },
    "openai": {
        "gpt-4o-mini": _p("0.15", "0.60"),
        "gpt-4o": _p("2.50", "10"),
    },
    "gemini": {
        "gemini-2.5-pro": _p("1.25", "10"),
        "gemini-2.5-flash": _p("0.30", "2.50"),
    },
    "groq": {
        "llama-3.3-70b-versatile": _p("0.59", "0.79"),
    },
}


@lru_cache(maxsize=1)
def _price_table() -> Dict[str, Dict[str, ModelPrice]]:
    table = {provider: dict(models) for provider, models in DEFAULT_PRICES.items()}
    try:
        overrides = parse_pricing_overrides(settings.AI_MODEL_PRICING_JSON)
    except PricingConfigError as exc:
        # Settings validation rejects bad JSON at startup; this is a last line of defence.
        logger.error(f"Ignoring AI_MODEL_PRICING_JSON: {exc}")
        overrides = {}
    for provider, models in overrides.items():
        table.setdefault(provider, {}).update(models)
    return table


def reset_price_cache() -> None:
    """Drop the cached price table (tests and settings reloads)."""
    _price_table.cache_clear()


def lookup_price(provider: str, model: str) -> Optional[ModelPrice]:
    models = _price_table().get((provider or "").lower(), {})
    model_key = (model or "").lower()
    best: Optional[Tuple[str, ModelPrice]] = None
    for prefix, price in models.items():
        if model_key.startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, price)
    return best[1] if best else None


def estimate_cost(
    provider: str,
    model: str,
    input_tokens: Optional[int],
    output_tokens: Optional[int],
) -> Tuple[Optional[Decimal], str]:
    """Return (cost in USD, pricing status) for one call."""
    if (provider or "").lower() in FREE_PROVIDERS:
        return Decimal(0), PRICING_STATUS_FREE
    if input_tokens is None and output_tokens is None:
        return None, PRICING_STATUS_NO_USAGE
    price = lookup_price(provider, model)
    if price is None:
        return None, PRICING_STATUS_UNPRICED
    cost = (
        Decimal(input_tokens or 0) * price.input_per_mtok + Decimal(output_tokens or 0) * price.output_per_mtok
    ) / _MILLION
    return cost.quantize(_COST_QUANTUM, rounding=ROUND_HALF_UP), PRICING_STATUS_PRICED
