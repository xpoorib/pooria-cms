"""Structured logging configuration.

Provides a single configured logger factory. In production, JSON-style records
are emitted; in development, a readable console format is used.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

_CONFIGURED = False


def configure_logging(level: str = "INFO", json_output: bool = False) -> None:
    """Configure root logging once for the process."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    root = logging.getLogger()
    if root.handlers:
        # Don't clobber pre-existing handlers (e.g. uvicorn's).
        pass

    handler = logging.StreamHandler(sys.stdout)
    if json_output:
        formatter = _JsonFormatter()
    else:
        fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
        formatter = logging.Formatter(fmt, datefmt="%Y-%m-%d %H:%M:%S")
    handler.setFormatter(formatter)

    root.setLevel(level)
    root.addHandler(handler)
    # Quiet noisy libraries.
    logging.getLogger("sqlalchemy.engine").setLevel("WARNING")
    _CONFIGURED = True


class _JsonFormatter(logging.Formatter):
    """Minimal JSON log formatter (no external dependency)."""

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        import json

        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str) -> logging.Logger:
    """Return a child logger; ensures logging is configured."""
    if not _CONFIGURED:
        configure_logging()
    return logging.getLogger(name)
