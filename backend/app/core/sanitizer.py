"""Notification & Metadata Sanitization Engine (Issue #94).

Protects against stored XSS, prompt injection, control character abuse, and credential leaks
in notification titles, bodies, and metadata originating from pull request titles,
commit messages, diff snippets, and external webhook payloads.
"""

import html
import re
from typing import Optional

# Regex patterns for sensitive credentials & tokens
CREDENTIAL_PATTERNS = [
    (re.compile(r"gh[pousr]_[A-Za-z0-9_]{16,}", re.IGNORECASE), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{20,}", re.IGNORECASE), "[REDACTED_API_KEY]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), "Bearer [REDACTED]"),
    (re.compile(r"AIza[0-9A-Za-z-_]{35}", re.IGNORECASE), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"(?i)(password|secret|api_key|token)\s*[:=]\s*['\"]?[^\s'\"]+", re.IGNORECASE), r"\1=[REDACTED]"),
]

# Adversarial prompt injection tokens and delimiters
PROMPT_INJECTION_PATTERN = re.compile(
    r"(?i)(\[SYSTEM\]|\[INST\]|IGNORE\s+PREVIOUS\s+INSTRUCTIONS|SYSTEM\s*PROMPT|<\|im_start\|>|<\|im_end\|>)",
    re.IGNORECASE,
)


def sanitize_log_value(value: object, max_length: int = 200) -> str:
    """Neutralize an untrusted value before it is written to a log line.

    Strips CR/LF so the value cannot forge additional log entries (CWE-117), and bounds its length.
    """
    text = str(value).replace("\r", "").replace("\n", "")
    return text[:max_length]


def sanitize_notification_text(
    text: Optional[str],
    max_length: int = 255,
    single_line: bool = True,
) -> str:
    """Sanitize notification content preventing stored XSS, credential leakage, and prompt injection.

    Args:
        text: Untrusted raw text from PR titles, commit messages, or error traces.
        max_length: Maximum allowed length after sanitization (default 255).
        single_line: If True, collapse newlines and control characters to a single line.

    Returns:
        Safe, sanitized, HTML-escaped string with redacted credentials.
    """
    if not text:
        return ""

    sanitized = str(text)

    # 1. Redact API keys and credentials
    for pattern, replacement in CREDENTIAL_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)

    # 2. Neutralize prompt injection markers
    sanitized = PROMPT_INJECTION_PATTERN.sub("[FILTERED]", sanitized)

    # 3. Handle single-line normalization
    if single_line:
        sanitized = re.sub(r"[\r\n\t]+", " ", sanitized)
        sanitized = re.sub(r"\s{2,}", " ", sanitized)

    sanitized = sanitized.strip()

    # 4. Truncate safely before escaping to avoid cut-off entities
    if len(sanitized) > max_length:
        sanitized = sanitized[: max_length - 3].rstrip() + "..."

    # 5. Escape HTML entities to prevent stored XSS
    return html.escape(sanitized, quote=True)
