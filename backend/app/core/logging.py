"""Structured Application Logging with JSON and Human-Readable formatters."""

import json
import logging
import sys
from datetime import datetime, timezone

from app.core.config import settings


class JsonLogFormatter(logging.Formatter):
    """Format log records as single-line structured JSON objects for UAT / container ingestion."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "environment": settings.ENVIRONMENT,
        }
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj)


def setup_logging() -> logging.Logger:
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)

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
    return logger


logger = setup_logging()
