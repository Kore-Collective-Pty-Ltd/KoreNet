"""Fail-closed operational error routing for KoreBank."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

import requests
from azure.servicebus import ServiceBusClient, ServiceBusMessage

logger = logging.getLogger(__name__)


class IncidentRoutingError(RuntimeError):
    """Raised when an incident cannot reach every mandatory destination."""


def validate_fanout_config() -> None:
    missing = [
        name
        for name in ("SERVICE_BUS_CONNECTION_STRING", "TEAMS_WEBHOOK_URL")
        if not os.getenv(name)
    ]
    if missing:
        raise RuntimeError(
            "[banking-portal] Refusing to start. Missing incident fan-out config: "
            + ", ".join(missing)
        )


def _message_id(correlation_id: str, event_type: str, causation_id: str) -> str:
    material = f"{correlation_id}:{event_type}:{causation_id}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def _event_topic(category: str) -> str:
    return {
        "payment": "korenet-payment-errors",
        "settlement": "korenet-settlement-errors",
        "compliance": "korenet-compliance-errors",
        "vault": "korenet-vault-errors",
        "auth": "korenet-vault-errors",
    }.get(category, "korenet-infrastructure-errors")


def route_incident(
    *,
    event_type: str,
    message: str,
    correlation_id: str,
    causation_id: str,
    severity: str,
    category: str,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish one deterministic incident to Service Bus and Teams."""
    validate_fanout_config()
    timestamp = datetime.now(timezone.utc).isoformat()
    message_id = _message_id(correlation_id, event_type, causation_id)
    payload = {
        "correlationId": correlation_id,
        "causationId": causation_id,
        "timestampUtc": timestamp,
        "eventType": event_type,
        "severity": severity,
        "category": category,
        "source": "banking-portal",
        "error": {"message": message},
        "context": context or {},
    }
    topic = _event_topic(category)
    failures = []
    try:
        with ServiceBusClient.from_connection_string(
            os.environ["SERVICE_BUS_CONNECTION_STRING"]
        ) as client:
            with client.get_topic_sender(topic_name=topic) as sender:
                event = ServiceBusMessage(
                    json.dumps(payload, separators=(",", ":"), sort_keys=True),
                    message_id=message_id,
                    correlation_id=correlation_id,
                    subject=event_type,
                    content_type="application/json",
                )
                sender.send_messages(event)
    except Exception as exc:  # noqa: BLE001
        failures.append(f"EventBus publish failed for {topic}")
        logger.error(
            json.dumps(
                {
                    "source": "banking-portal",
                    "eventType": "incident.delivery.failed",
                    "correlationId": correlation_id,
                    "causationId": causation_id,
                    "timestampUtc": timestamp,
                    "severity": "HIGH",
                    "topic": topic,
                    "destination": "EventBus",
                    "errorType": type(exc).__name__,
                }
            )
        )

    card = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": f"KoreBank {severity} alert",
                            "weight": "Bolder",
                        },
                        {"type": "TextBlock", "text": message, "wrap": True},
                        {
                            "type": "FactSet",
                            "facts": [
                                {"title": "Event", "value": event_type},
                                {"title": "Correlation", "value": correlation_id},
                                {"title": "Category", "value": category},
                            ],
                        },
                    ],
                },
            }
        ],
    }
    try:
        response = requests.post(os.environ["TEAMS_WEBHOOK_URL"], json=card, timeout=10)
        response.raise_for_status()
    except requests.RequestException as exc:
        failures.append("Teams alert delivery failed")
        logger.error(
            json.dumps(
                {
                    "source": "banking-portal",
                    "eventType": "incident.delivery.failed",
                    "correlationId": correlation_id,
                    "causationId": causation_id,
                    "timestampUtc": timestamp,
                    "severity": "HIGH",
                    "topic": topic,
                    "destination": "Teams",
                    "errorType": type(exc).__name__,
                }
            )
        )

    if failures:
        raise IncidentRoutingError("; ".join(failures))

    return {"eventBusTopic": topic, "teamsStatus": response.status_code}


__all__ = ["IncidentRoutingError", "route_incident", "validate_fanout_config"]
