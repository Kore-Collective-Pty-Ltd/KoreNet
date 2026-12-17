"""Mandatory EventBus and Teams fanout for Tier One decisions and errors."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any

import requests
from azure.identity import DefaultAzureCredential
from azure.servicebus import ServiceBusClient, ServiceBusMessage


class FanoutError(RuntimeError):
    """Raised when mandatory audit or alert delivery fails."""


def validate_fanout_config() -> None:
    missing = [
        name
        for name in ("SERVICE_BUS_NAMESPACE_FQDN", "TEAMS_WEBHOOK_URL")
        if not os.getenv(name, "").strip()
    ]
    if missing:
        raise RuntimeError(
            "[tier-one-trading] Missing mandatory fanout config: " + ", ".join(missing)
        )


def _message_id(correlation_id: str, event_type: str) -> str:
    return hashlib.sha256(f"{correlation_id}:{event_type}".encode()).hexdigest()


def _payload(
    *,
    event_type: str,
    correlation_id: str,
    severity: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    return {
        "eventType": event_type,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "severity": severity,
        "source": "tier-one-trading",
        "context": context,
    }


def _publish(topic: str, payload: dict[str, Any]) -> None:
    credential = DefaultAzureCredential()
    try:
        with ServiceBusClient(
            fully_qualified_namespace=os.environ["SERVICE_BUS_NAMESPACE_FQDN"],
            credential=credential,
            retry_total=3,
            retry_backoff_factor=0.8,
        ) as client:
            with client.get_topic_sender(topic_name=topic) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(payload, separators=(",", ":"), sort_keys=True),
                        message_id=_message_id(
                            payload["correlationId"], payload["eventType"]
                        ),
                        correlation_id=payload["correlationId"],
                        subject=payload["eventType"],
                        content_type="application/json",
                    )
                )
    except Exception as error:
        raise FanoutError(f"EventBus publish failed for {topic}") from error
    finally:
        credential.close()


def publish_decision(
    *, event_type: str, correlation_id: str, context: dict[str, Any]
) -> None:
    validate_fanout_config()
    _publish(
        "quest-decision-log",
        _payload(
            event_type=event_type,
            correlation_id=correlation_id,
            severity="HIGH",
            context=context,
        ),
    )


def route_incident(
    *,
    event_type: str,
    message: str,
    correlation_id: str,
    severity: str,
    category: str,
    context: dict[str, Any] | None = None,
) -> None:
    validate_fanout_config()
    topic = {
        "compliance": "korenet-compliance-errors",
        "settlement": "korenet-settlement-errors",
        "payment": "korenet-payment-errors",
    }.get(category, "korenet-infrastructure-errors")
    payload = _payload(
        event_type=event_type,
        correlation_id=correlation_id,
        severity=severity,
        context={"error": message, **(context or {})},
    )
    _publish(topic, payload)
    card = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.5",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": f"Tier One Trading {severity} alert",
                            "weight": "Bolder",
                            "wrap": True,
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
    except requests.RequestException as error:
        raise FanoutError("Teams alert delivery failed") from error


__all__ = [
    "FanoutError",
    "publish_decision",
    "route_incident",
    "validate_fanout_config",
]
