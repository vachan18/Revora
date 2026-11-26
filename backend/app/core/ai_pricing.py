"""Validation of AI model price overrides (Issue #117).

Dependency-free so Settings can validate AI_MODEL_PRICING_JSON at startup
without importing the review engine.
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Optional

# Guard against a mistyped override (e.g. dollars per token instead of per million).
MAX_PRICE_PER_MTOK = Decimal(10_000)


@dataclass(frozen=True)
class ModelPrice:
    input_per_mtok: Decimal
    output_per_mtok: Decimal


class PricingConfigError(ValueError):
    """Raised when AI_MODEL_PRICING_JSON is malformed."""


def parse_pricing_overrides(raw: Optional[str]) -> Dict[str, Dict[str, ModelPrice]]:
    """Parse ``{"provider": {"model-prefix": {"input": 1.0, "output": 2.0}}}``.

    Raises PricingConfigError on any invalid shape or value; nothing is partially applied.
    """
    if not raw or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PricingConfigError(f"AI_MODEL_PRICING_JSON is not valid JSON (position {exc.pos})") from exc
    if not isinstance(data, dict):
        raise PricingConfigError("AI_MODEL_PRICING_JSON must be an object keyed by provider")

    parsed: Dict[str, Dict[str, ModelPrice]] = {}
    for provider, models in data.items():
        if not isinstance(provider, str) or not provider.strip() or not isinstance(models, dict):
            raise PricingConfigError("Each provider entry must map model prefixes to prices")
        provider_key = provider.strip().lower()
        parsed[provider_key] = {}
        for prefix, price in models.items():
            if not isinstance(prefix, str) or not prefix.strip() or not isinstance(price, dict):
                raise PricingConfigError(f"Invalid price entry for provider '{provider_key}'")
            values = []
            for field in ("input", "output"):
                value = price.get(field)
                if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                    raise PricingConfigError(f"'{field}' price for '{provider_key}/{prefix}' must be a number")
                try:
                    dec = Decimal(str(value))
                except ArithmeticError as exc:
                    raise PricingConfigError(f"'{field}' price for '{provider_key}/{prefix}' is not a number") from exc
                if not dec.is_finite() or dec < 0 or dec > MAX_PRICE_PER_MTOK:
                    raise PricingConfigError(
                        f"'{field}' price for '{provider_key}/{prefix}' must be between 0 and {MAX_PRICE_PER_MTOK}"
                    )
                values.append(dec)
            parsed[provider_key][prefix.strip().lower()] = ModelPrice(values[0], values[1])
    return parsed
