"""KoreUp configuration — environment-driven, fail-closed.

KoreUp is an observability / intent-record surface for the KRPT KOREUP
capability (consumer account and payment lifecycle). It never holds or
moves money; there is nothing secret-bearing here beyond what the platform
injects via ``korenet-secrets`` at deploy time — no inline credentials.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class KoreUpConfig:
    port: int = 8080
    log_level: str = "INFO"
    # Optional Service Bus namespace — when set, emitted KRPT trigger events
    # are annotated with the target namespace so a forwarder can pick them
    # up. This scaffold logs events to stdout only; it never publishes
    # financial instructions.
    servicebus_namespace: str = ""
    servicebus_topic: str = "koreup-events"
    # Optional Redis backing store for intent records; unset = in-memory.
    redis_url: str = ""
    environment: str = "Production"


def load_config() -> KoreUpConfig:
    return KoreUpConfig(
        port=int(os.environ.get("PORT", "8080")),
        log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        servicebus_namespace=os.environ.get(
            "KORENET_SERVICEBUS_NAMESPACE", ""),
        servicebus_topic=os.environ.get("KOREUP_TOPIC", "koreup-events"),
        redis_url=os.environ.get("REDIS_URL", ""),
        environment=os.environ.get("ASPNETCORE_ENVIRONMENT", "Production"),
    )
