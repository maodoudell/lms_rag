"""Structured logging configuration shared across all services.

Why this exists:
    Consistent log lines (timestamp, level, logger name, message) make it easy
    to trace a single request through the pipeline (load -> split -> embed ->
    store -> retrieve -> generate). We use the standard-library ``logging``
    module configured once at startup with a single formatter.

We also quiet a few noisy third-party loggers so our own messages stay
readable.
"""

from __future__ import annotations

import logging
import sys

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_CONFIGURED = False


def setup_logging(level: int = logging.INFO) -> None:
    """Configure the root logger exactly once."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    root = logging.getLogger()
    root.handlers.clear()  # avoid duplicate handlers if re-called
    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))
    root.addHandler(handler)
    root.setLevel(level)

    # silence chatty libraries
    for name in ("httpx", "httpcore", "chromadb", "urllib3", "ollama"):
        logging.getLogger(name).setLevel(logging.WARNING)

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a logger with the given name (e.g. ``get_logger(__name__)``)."""
    return logging.getLogger(name)
