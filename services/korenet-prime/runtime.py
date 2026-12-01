"""Shared production requirements and credential-safe failure reporting."""

from __future__ import annotations

import os
import uuid
from typing import Any

from eventfabric import EventPublisher

_publisher = None


def enabled(name: str) -> bool:
    value = os.getenv(name, "").strip().lower()
    if value not in ("", "0", "false", "no", "1", "true", "yes"):
        raise ValueError(f"Invalid boolean configuration for {name}")
    return value in ("1", "true", "yes")


def production_required() -> bool:
    return enabled("KORENET_PRIME_REQUIRE_PRODUCTION_READINESS")


def durable_required() -> bool:
    return production_required() or enabled("KORENET_MEMORY_REQUIRE_DURABLE")


def report_failure(
    event_type: str, error: Exception, topic: str = "korenet-infrastructure-errors"
) -> None:
    global _publisher
    if _publisher is None:
        _publisher = EventPublisher(service="korenet-prime")
    details: dict[str, Any] = {
        "reasonType": type(error).__name__,
        "topic": topic,
    }
    sqlstate = getattr(error, "sqlstate", None)
    if sqlstate:
        details["sqlstate"] = sqlstate
    cid = str(uuid.uuid4())
    _publisher.emit(event_type, cid, details, "HIGH", causation_id=cid)
