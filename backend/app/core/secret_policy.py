"""Strength rules for secrets and credential-bearing URLs (Issue #224).

Pure functions with no application imports, so ``app.core.config`` can use them while building
settings. Every function returns a human-readable *reason* (or ``None`` when acceptable) and never
includes the secret itself, so reasons are safe to put in startup errors and logs.
"""

import math
from collections import Counter
from typing import Iterable, Optional
from urllib.parse import unquote, urlsplit

MIN_SECRET_LENGTH = 32
# Floor on the Shannon-entropy estimate of the whole value. A random 32-char hex key estimates at
# >=92 bits (200k-sample minimum) and ``secrets.token_urlsafe(32)`` at ~220; repeated or
# low-variety strings land far below.
MIN_SECRET_ENTROPY_BITS = 85
MIN_DISTINCT_CHARS = 8

# Template wording copied from examples (compared after upper-casing and mapping '-' to '_'), e.g.
# the old .env.example value "change-this-in-uat-to-a-very-secure-random-32-char-string-min32".
PLACEHOLDER_MARKERS = ("REPLACE_WITH", "CHANGE_ME", "CHANGEME", "CHANGE_THIS", "YOUR_SECRET", "EXAMPLE_SECRET")

# Passwords seen in defaults, docs and tutorials: never acceptable for a hosted database or Redis.
WEAK_URL_PASSWORDS = {
    "",
    "postgres",
    "password",
    "changeme",
    "change-me",
    "revora",
    "root",
    "admin",
    "secret",
    "redis",
    "123456",
    "12345678",
    "test",
}


def _entropy_bits(value: str) -> float:
    counts = Counter(value)
    total = len(value)
    per_char = -sum((n / total) * math.log2(n / total) for n in counts.values())
    return per_char * total


def _is_periodic(value: str) -> bool:
    """True when the value is a shorter unit repeated, e.g. ``"abc123" * 6``."""
    length = len(value)
    return any(
        value[:period] * (length // period) + value[: length % period] == value
        for period in range(1, length // 2 + 1)
    )


def _is_sequential(value: str) -> bool:
    """True when most adjacent characters step by +1/-1 (``abcdef...``, ``0123456789...``)."""
    steps = [ord(b) - ord(a) for a, b in zip(value, value[1:], strict=False)]
    if not steps:
        return False
    monotone = sum(1 for s in steps if s in (1, -1))
    return monotone / len(steps) >= 0.75


def secret_weakness(value: Optional[str], denylist: Iterable[str] = ()) -> Optional[str]:
    """Return why ``value`` is not an acceptable high-entropy secret, or ``None`` if it is."""
    if not value:
        return "is not set"
    if value in set(denylist) or value.lower() in {d.lower() for d in denylist}:
        return "is a known default or published example value"
    normalized = value.upper().replace("-", "_")
    if any(marker in normalized for marker in PLACEHOLDER_MARKERS) or "${" in value:
        return "is a placeholder, not a real secret"
    if len(value) < MIN_SECRET_LENGTH:
        return f"must be at least {MIN_SECRET_LENGTH} characters"
    if _is_periodic(value):
        return "is a repeated pattern"
    if _is_sequential(value):
        return "is a sequential pattern"
    if len(set(value)) < MIN_DISTINCT_CHARS:
        return f"has fewer than {MIN_DISTINCT_CHARS} distinct characters"
    if _entropy_bits(value) < MIN_SECRET_ENTROPY_BITS:
        return "has too little entropy (generate one with `python -c \"import secrets; print(secrets.token_urlsafe(48))\"`)"
    return None


def url_password_weakness(url: Optional[str]) -> Optional[str]:
    """Return why the password embedded in a connection URL is unacceptable, or ``None``.

    URLs without credentials are accepted (managed services may authenticate another way); only a
    password that is present and well-known or a placeholder is rejected.
    """
    if not url:
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return "is not a valid URL"
    if parts.password is None:
        return None
    password = unquote(parts.password)
    if password.lower() in WEAK_URL_PASSWORDS:
        return "contains a default or well-known password"
    if "REPLACE_WITH" in password.upper() or "${" in password:
        return "contains a placeholder password"
    return None
