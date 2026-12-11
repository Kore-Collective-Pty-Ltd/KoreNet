"""Structured EventBus and Teams error routing for PCR."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from .alerts import send_teams_alert
from .config import Settings

logger = logging.getLogger("pcr.events")


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _audit_delivery_failure(
    envelope: Dict[str, Any], *, error_code: str, message: str
) -> None:
    audit = {
        "eventType": "PCR_ERROR_DELIVERY_FAILED",
        "correlationId": envelope["correlationId"],
        "causationId": envelope["causationId"],
        "severity": "HIGH",
        "timestamp": _utcnow(),
        "component": "payment-confirmation-reconciler",
        "errorCode": error_code,
        "error": {"code": error_code, "message": message},
    }
    logger.error(json.dumps(audit, separators=(",", ":"), sort_keys=True))


def _publish(
    settings: Settings, topic: str, envelope: Dict[str, Any]
) -> Tuple[bool, str]:
    if not settings.service_bus_connection_string and not settings.service_bus_fqdn:
        return False, "Service Bus connection or namespace not configured"
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        if settings.service_bus_connection_string:
            client_context = ServiceBusClient.from_connection_string(
                settings.service_bus_connection_string
            )
        else:
            from azure.identity import DefaultAzureCredential

            client_context = ServiceBusClient(
                fully_qualified_namespace=settings.service_bus_fqdn,
                credential=DefaultAzureCredential(),
            )
        with client_context as client:
            with client.get_topic_sender(topic_name=topic) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(envelope, separators=(",", ":"), sort_keys=True),
                        content_type="application/json",
                        correlation_id=envelope.get("correlationId"),
                        subject=envelope.get("eventType"),
                    )
                )
        return True, ""
    except Exception as exc:  # pragma: no cover - infra dependent
        return False, f"Service Bus publish to {topic} failed: {exc}"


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
    published, reason = _publish(settings, topic or settings.response_topic, envelope)
    if not published:
        _audit_delivery_failure(
            {
                **envelope,
                "causationId": correlation_id,
            },
            error_code="EVENTBUS_EVENT_DELIVERY_FAILED",
            message=reason,
        )


def emit_error(
    settings: Settings,
    *,
    code: str,
    message: str,
    correlation_id: str,
    causation_id: Optional[str] = None,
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
        "causationId": causation_id or correlation_id,
        "timestamp": _utcnow(),
        "severity": severity,
        "component": "payment-confirmation-reconciler",
        "errorCode": code,
        "topic": dest,
        "error": {"code": code, "message": message, "category": category},
    }
    logger.error(json.dumps(envelope, separators=(",", ":"), sort_keys=True))
    published, publish_reason = _publish(settings, dest, envelope)
    if not published:
        _audit_delivery_failure(
            envelope,
            error_code="EVENTBUS_ERROR_DELIVERY_FAILED",
            message=publish_reason,
        )
    alerted, alert_reason = send_teams_alert(settings, envelope)
    if not alerted:
        _audit_delivery_failure(
            envelope,
            error_code="TEAMS_ALERT_DELIVERY_FAILED",
            message=alert_reason,
        )
