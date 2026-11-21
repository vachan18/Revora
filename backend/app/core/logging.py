"""Structured Application Logging with JSON, Sensitive Data Scrubbing, and Human-Readable formatters."""

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings

# Sensitive credential and secret patterns to redact from logs
SENSITIVE_PATTERNS = [
    (re.compile(r"Bearer\s+[A-Za-z0-9\-_\.=]+", re.IGNORECASE), "Bearer [REDACTED]"),
    (
        re.compile(
            r"(?i)(password|secret|token|ticket|stream[_-]?ticket|api[_-]?key|access[_-]?token|refresh[_-]?token|private[_-]?key|encryption[_-]?key)\s*[:=]\s*['\"]?([^\s,'\"&}]+)",
            re.IGNORECASE,
        ),
        r"\1=[REDACTED]",
    ),
    (
        re.compile(r"([?&](?:token|ticket|stream_ticket|access_token)=)[^&\s]+", re.IGNORECASE),
        r"\1[REDACTED]",
    ),
    (re.compile(r"AIza[0-9A-Za-z\-_]{35}"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"sk-ant-[a-zA-Z0-9_\-]{20,}"), "[REDACTED_ANTHROPIC_KEY]"),
    (re.compile(r"sk-[a-zA-Z0-9_\-]{20,}"), "[REDACTED_OPENAI_KEY]"),
    (re.compile(r"gsk_[a-zA-Z0-9]{20,}"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"gh[pousr]_[a-zA-Z0-9]{36}"), "[REDACTED_GITHUB_TOKEN]"),
    (
        re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----[\s\S]+?-----END [A-Z ]+ PRIVATE KEY-----"),
        "[REDACTED_PRIVATE_KEY]",
    ),
]


def scrub_sensitive_data(text: str) -> str:
    """Scrub passwords, tokens, API keys, and private keys from string."""
    if not isinstance(text, str):
        text = str(text)
    for pattern, replacement in SENSITIVE_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


class SensitiveDataFilter(logging.Filter):
    """Logging filter that ensures credentials and tokens never appear in log output."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = scrub_sensitive_data(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: scrub_sensitive_data(v) if isinstance(v, str) else v for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(scrub_sensitive_data(a) if isinstance(a, str) else a for a in record.args)
        return True


class JsonLogFormatter(logging.Formatter):
    """Format log records as single-line structured JSON objects for UAT / container ingestion."""

    def format(self, record: logging.LogRecord) -> str:
        msg = scrub_sensitive_data(record.getMessage())
        log_obj: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": msg,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "environment": settings.ENVIRONMENT,
        }
        if record.exc_info:
            log_obj["exception"] = scrub_sensitive_data(self.formatException(record.exc_info))
        return json.dumps(log_obj)


def setup_logging() -> logging.Logger:
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(SensitiveDataFilter())

    if settings.LOG_FORMAT.lower() == "json" or settings.ENVIRONMENT == "uat":
        handler.setFormatter(JsonLogFormatter())
    else:
        text_format = "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s"
        handler.setFormatter(logging.Formatter(text_format))

    logging.basicConfig(
        level=level,
        handlers=[handler],
        force=True,
    )
    # Silence verbose 3rd party logs
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("aiosqlite").setLevel(logging.WARNING)

    logger = logging.getLogger("revora")
    logger.setLevel(level)
    logger.addFilter(SensitiveDataFilter())
    return logger


logger = setup_logging()
