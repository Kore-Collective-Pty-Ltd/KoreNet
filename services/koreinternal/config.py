"""KoreInternal configuration — environment-driven, fail-closed.

KoreInternal is the staff/internal twin of the KoreUp surface: the same
KRPT lifecycle triggers under the ``KOREINTERNAL`` capability for ops-side
account and payment intent observability. It never holds or moves money;
no inline credentials — secrets arrive via ``korenet-secrets`` at deploy
time.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class KoreInternalConfig:
    port: int = 8080
    log_level: str = "INFO"
    # Optional Service Bus namespace — when set, emitted KRPT trigger events
    # are annotated with the target namespace so a forwarder can pick them
    # up. This scaffold logs events to stdout only; it never publishes
    # financial instructions.
    servicebus_namespace: str = ""
    servicebus_topic: str = "koreinternal-events"
    # Optional Redis backing store for intent records; unset = in-memory.
    redis_url: str = ""
    environment: str = "Production"


def load_config() -> KoreInternalConfig:
    return KoreInternalConfig(
        port=int(os.environ.get("PORT", "8080")),
        log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        servicebus_namespace=os.environ.get(
            "KORENET_SERVICEBUS_NAMESPACE", ""),
        servicebus_topic=os.environ.get(
            "KOREINTERNAL_TOPIC", "koreinternal-events"),
        redis_url=os.environ.get("REDIS_URL", ""),
        environment=os.environ.get("ASPNETCORE_ENVIRONMENT", "Production"),
    )
