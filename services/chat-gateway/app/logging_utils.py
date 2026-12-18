"""Structured JSON logging + correlation-id propagation for the Chat Gateway.

Every log line is a single JSON object carrying ``correlationId``, ``severity``,
``timestamp``, and ``source`` per KoreNet doctrine. A ``ContextVar`` carries the
current request's correlation id so any log emitted while handling a request is
automatically tagged.
"""
from __future__ import annotations

import json
import logging
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

_correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")

_SEVERITY = {
    logging.DEBUG: "LOW",
    logging.INFO: "LOW",
    logging.WARNING: "MEDIUM",
    logging.ERROR: "HIGH",
    logging.CRITICAL: "CRITICAL",
}


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def set_correlation_id(cid: str | None) -> str:
    cid = cid or new_correlation_id()
    _correlation_id.set(cid)
    return cid


def get_correlation_id() -> str:
    cid = _correlation_id.get()
    if not cid:
        cid = new_correlation_id()
        _correlation_id.set(cid)
    return cid


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": _SEVERITY.get(record.levelno, "LOW"),
            "level": record.levelname,
            "source": f"chat-gateway.{record.name}",
            "correlationId": get_correlation_id(),
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra_fields", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    # Quiet noisy third-party loggers to WARNING.
    for noisy in ("azure", "uvicorn.access", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def log(logger: logging.Logger, level: int, message: str, **fields: Any) -> None:
    """Emit a structured log line with arbitrary extra fields."""
    logger.log(level, message, extra={"extra_fields": fields})
