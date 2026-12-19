<<<<<<< origin/main
"""Structured JSON logging setup for all ESSL services."""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog
from essl_common.config import get_settings


def setup_logging(service_name: str | None = None) -> structlog.BoundLogger:
    settings = get_settings()
    level = getattr(logging, settings.essl_log_level.upper(), logging.INFO)
    svc = service_name or settings.otel_service_name

    if settings.essl_log_format == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    logger: structlog.BoundLogger = structlog.get_logger(service=svc)
    return logger


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    return structlog.get_logger(name=name)
=======
"""Structured JSON logging setup for all ESSL services."""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog
from essl_common.config import get_settings


def setup_logging(service_name: str | None = None) -> structlog.BoundLogger:
    settings = get_settings()
    level = getattr(logging, settings.essl_log_level.upper(), logging.INFO)
    svc = service_name or settings.otel_service_name

    if settings.essl_log_format == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    logger: structlog.BoundLogger = structlog.get_logger(service=svc)
    return logger


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    return structlog.get_logger(name=name)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
