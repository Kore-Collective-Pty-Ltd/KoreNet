"""Event publishing: structured stdout always, Azure Service Bus when wired.

Every event is written to stdout as one JSON line. When
SERVICE_BUS_NAMESPACE_FQDN is set the event is also sent to the topic; a send
failure raises PublishError so the cycle fails visibly instead of silently.
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

_SDK_AVAILABLE = True
try:  # pragma: no cover - import guard
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage
except Exception:  # pragma: no cover - import guard
    _SDK_AVAILABLE = False

SOURCE = "supernode-autoops"
TOPIC_AUDIT = "korenet-audit-events"
TOPIC_ALERTS = "korenet-teams-events"
TOPIC_ERRORS = "korenet-infrastructure-errors"


class PublishError(RuntimeError):
    """The event could not be placed on the bus."""


def build_event(
    event_type: str,
    *,
    correlation_id: str,
    payload: Optional[Dict[str, Any]] = None,
    severity: str = "INFO",
    causation_id: Optional[str] = None,
) -> Dict[str, Any]:
    if not correlation_id:
        raise ValueError("correlationId is required")
    return {
        "eventId": str(uuid.uuid4()),
        "eventType": event_type,
        "schemaVersion": "1.0",
        "producer": SOURCE,
        "reportsTo": "benjii-prime",
        "correlationId": correlation_id,
        "causationId": causation_id,
        "severity": severity,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload or {},
    }


class EventPublisher:
    def __init__(self, namespace_fqdn: str = "", *, stream: Any = None) -> None:
        self._namespace = (namespace_fqdn or "").strip()
        self._stream = stream or sys.stdout
        self._client: Optional[Any] = None

    def enabled(self) -> bool:
        return bool(self._namespace) and _SDK_AVAILABLE

    def posture(self) -> str:
        if not self._namespace:
            return "NOT_CONFIGURED"
        return "CONFIGURED" if _SDK_AVAILABLE else "SDK_MISSING"

    def publish(self, topic: str, event: Dict[str, Any]) -> bool:
        self._stream.write(
            json.dumps({"topic": topic, "korenet_event": event}, default=str) + "\n"
        )
        self._stream.flush()
        if not self.enabled():
            return False
        try:  # pragma: no cover - requires live Azure
            if self._client is None:
                self._client = ServiceBusClient(
                    self._namespace, DefaultAzureCredential()
                )
            with self._client.get_topic_sender(topic) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(event, default=str),
                        content_type="application/json",
                        subject=event["eventType"],
                        message_id=event["eventId"],
                        correlation_id=event["correlationId"],
                        application_properties={
                            "eventType": event["eventType"],
                            "producer": SOURCE,
                        },
                    )
                )
            return True
        except Exception as exc:  # pragma: no cover - requires live Azure
            raise PublishError(f"{topic}: {type(exc).__name__}: {exc}") from exc
