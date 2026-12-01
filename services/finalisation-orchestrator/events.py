"""Service Bus event publication — same posture as the estate's other
emitters: managed identity, FQDN, korenet-infrastructure-events topic.
Publishing is best-effort; a bus outage must not crash a verification cycle."""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

log = logging.getLogger("finalisation-orchestrator.events")

EVENT_SOURCE = "finalisation-orchestrator"


class EventPublisher:
    def __init__(self, namespace_fqdn: str, topic: str, enabled: bool = True):
        self._namespace = namespace_fqdn
        self._topic = topic
        self._enabled = enabled
        self._client = None
        self._sender = None

    def _ensure(self) -> None:
        if self._sender is not None or not self._enabled:
            return
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        self._client = ServiceBusClient(self._namespace, DefaultAzureCredential())
        self._sender = self._client.get_topic_sender(self._topic)

    def publish(
        self,
        event_type: str,
        *,
        correlation_id: str,
        severity: str,
        payload: dict[str, Any],
    ) -> str:
        event_id = str(uuid.uuid4())
        body = {
            "eventId": event_id,
            "eventType": event_type,
            "source": EVENT_SOURCE,
            "correlationId": correlation_id,
            "severity": severity,
            "occurredAt": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        if not self._enabled:
            log.info("event(dry) %s %s", event_type, body.get("payload", {}))
            return event_id
        try:
            self._ensure()
            from azure.servicebus import ServiceBusMessage
            import json

            self._sender.send_messages(
                ServiceBusMessage(json.dumps(body), subject=event_type)
            )
        except Exception:
            log.exception("failed to publish %s to %s", event_type, self._topic)
        return event_id

    def close(self) -> None:
        try:
            if self._sender is not None:
                self._sender.close()
            if self._client is not None:
                self._client.close()
        except Exception:
            log.exception("event publisher close failed")
