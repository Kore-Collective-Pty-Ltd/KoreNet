"""EventBus emission and error routing for PCR.

Every event is written as a structured JSON log line (always, so nothing is silent)
and best-effort published to Azure Service Bus when SERVICE_BUS_NAMESPACE_FQDN is set,
using Workload Identity (DefaultAzureCredential). Publication failures are logged but
never crash the reconciler — the log line is the durable audit record.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import Settings

logger = logging.getLogger("pcr.events")


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _publish(settings: Settings, topic: str, envelope: Dict[str, Any]) -> None:
    if not settings.service_bus_fqdn:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        credential = DefaultAzureCredential()
        with ServiceBusClient(
            fully_qualified_namespace=settings.service_bus_fqdn, credential=credential
        ) as client:
            with client.get_topic_sender(topic_name=topic) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(envelope, separators=(",", ":"), sort_keys=True),
                        content_type="application/json",
                        correlation_id=envelope.get("correlationId"),
                        subject=envelope.get("eventType"),
                    )
                )
    except Exception as exc:  # pragma: no cover - infra dependent
        logger.warning(
            json.dumps(
                {
                    "severity": "MEDIUM",
                    "source": "pcr.events._publish",
                    "message": f"Service Bus publish to {topic} failed: {exc}",
                    "correlationId": envelope.get("correlationId"),
                }
            )
        )


def emit_event(
    settings: Settings,
    *,
    event_type: str,
    correlation_id: str,
    payload: Dict[str, Any],
    topic: Optional[str] = None,
) -> None:
    """Log + best-effort publish a domain event."""
    envelope = {
        "eventType": event_type,
        "correlationId": correlation_id,
        "timestampUtc": _utcnow(),
        "source": "payment-confirmation-reconciler",
        "payload": payload,
    }
    logger.info(json.dumps(envelope, separators=(",", ":"), sort_keys=True))
    _publish(settings, topic or settings.response_topic, envelope)


def emit_error(
    settings: Settings,
    *,
    code: str,
    message: str,
    correlation_id: str,
    severity: str = "HIGH",
    category: str = "payment",
    topic: Optional[str] = None,
) -> None:
    """Log + route a structured error event to the mapped Service Bus topic."""
    dest = topic or (
        settings.settlement_error_topic
        if category == "settlement"
        else settings.error_topic
    )
    envelope = {
        "eventType": "PCR_ERROR",
        "correlationId": correlation_id,
        "timestampUtc": _utcnow(),
        "severity": severity,
        "source": "payment-confirmation-reconciler",
        "topic": dest,
        "error": {"code": code, "message": message, "category": category},
    }
    logger.error(json.dumps(envelope, separators=(",", ":"), sort_keys=True))
    _publish(settings, dest, envelope)
