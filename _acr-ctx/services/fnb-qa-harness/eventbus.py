"""Service Bus error routing for the FNB QA harness.

Per KoreNet doctrine every caught error is logged as structured JSON AND
published to the mapped Service Bus topic with correlationId + severity.
Publishing is best-effort and fail-safe: it NEVER raises into the request path.
Auth uses Microsoft Entra Workload Identity (``DefaultAzureCredential``); the
namespace comes from ``SERVICE_BUS_NAMESPACE_FQDN``. Without it the service
degrades to log-only -- the structured log line still carries the full error --
so local runs work without Service Bus.

Routing follows the doctrine table: a failed FNB payment call is a payment
error, everything else here is infrastructure.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

SOURCE = "fnb-qa-harness"

INFRASTRUCTURE_TOPIC = "korenet-infrastructure-errors"
PAYMENT_TOPIC = "korenet-payment-errors"

_CATEGORY_TOPIC = {
    "payment": PAYMENT_TOPIC,
    "infrastructure": INFRASTRUCTURE_TOPIC,
}

try:  # pragma: no cover - import guard
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    _SDK_AVAILABLE = True
except Exception:  # pragma: no cover - import guard
    _SDK_AVAILABLE = False

_client: Optional[Any] = None


def _namespace() -> str:
    return os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip()


def enabled() -> bool:
    """True when error events can actually reach Service Bus."""
    return bool(_namespace()) and _SDK_AVAILABLE


def topic_for(category: str) -> str:
    return _CATEGORY_TOPIC.get(category, INFRASTRUCTURE_TOPIC)


def _get_client() -> Optional[Any]:
    global _client
    if not enabled():
        return None
    if _client is None:  # pragma: no cover - requires live Azure
        _client = ServiceBusClient(_namespace(), DefaultAzureCredential())
    return _client


def build_event(
    correlation_id: str,
    error_code: str,
    message: str,
    *,
    severity: str = "HIGH",
    category: str = "infrastructure",
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """The canonical KoreNet error envelope. Carries no secret values."""
    return {
        "correlationId": correlation_id,
        "severity": severity,
        "topic": topic_for(category),
        "source": SOURCE,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "error": {"code": error_code, "message": message, "category": category},
        "context": context or {},
    }


def publish_error(
    correlation_id: str,
    error_code: str,
    message: str,
    *,
    severity: str = "HIGH",
    category: str = "infrastructure",
    context: Optional[Dict[str, Any]] = None,
) -> bool:
    """Publish to the mapped topic. Returns False when degraded to log-only. Never raises."""
    body = build_event(
        correlation_id,
        error_code,
        message,
        severity=severity,
        category=category,
        context=context,
    )
    try:
        client = _get_client()
        if client is None:
            return False
        with client.get_topic_sender(body["topic"]) as sender:  # pragma: no cover
            sender.send_messages(
                ServiceBusMessage(
                    json.dumps(body),
                    content_type="application/json",
                    correlation_id=correlation_id,
                    application_properties={
                        "severity": severity,
                        "source": SOURCE,
                        "errorCode": error_code,
                        "category": category,
                    },
                )
            )
        return True
    except Exception:  # fail-safe: never break the caller
        return False
