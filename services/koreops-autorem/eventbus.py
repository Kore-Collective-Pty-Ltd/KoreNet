"""Azure Service Bus publisher for KoreOps auto-remediation audit traffic.

Every decision the worker takes — executed, skipped, denied, proposed,
escalated — is published to `korenet-audit-events`. Alerts humans must see
go to `korenet-teams-events`. Worker-internal errors go to
`korenet-infrastructure-errors`. A decision that cannot be audited is a
decision that must not be taken silently: publish failures are raised to
the caller except on the error-reporting path itself.
"""

from __future__ import annotations

import json
import os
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

SOURCE = "koreops-autorem"


class PublishError(RuntimeError):
    """The event could not be placed on the bus. Surfaced, never swallowed."""


def _log(record: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(record, default=str) + "\n")
    sys.stdout.flush()


class EventPublisher:
    def __init__(self, namespace_fqdn: str = "", *, source: str = SOURCE) -> None:
        self._namespace = (
            namespace_fqdn or os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "")
        ).strip()
        self._source = source
        self._client: Optional[Any] = None

    @staticmethod
    def sdk_available() -> bool:
        return _SDK_AVAILABLE

    def enabled(self) -> bool:
        return bool(self._namespace) and _SDK_AVAILABLE

    def verify(self) -> "tuple[bool, str]":
        """Open an AMQP link so credential/RBAC problems surface at the gate."""
        if not self.enabled():
            return False, "Service Bus not configured"
        try:
            client = self._get_client()
            with client.get_topic_sender("korenet-audit-events"):
                pass
            return True, f"AMQP link established to {self._namespace}"
        except Exception as exc:  # noqa: BLE001
            return False, f"Service Bus unreachable: {type(exc).__name__}: {exc}"

    def _get_client(self) -> Any:
        if self._client is None:  # pragma: no cover - requires live Azure
            self._client = ServiceBusClient(
                self._namespace, DefaultAzureCredential()
            )
        return self._client

    def publish(
        self,
        topic: str,
        event_type: str,
        *,
        correlation_id: str,
        causation_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        severity: str = "INFO",
    ) -> Dict[str, Any]:
        body = {
            "eventId": str(uuid.uuid4()),
            "eventType": event_type,
            "schemaVersion": "1.0",
            "producer": self._source,
            "reportsTo": "benjii-prime",
            "correlationId": correlation_id,
            "causationId": causation_id,
            "severity": severity,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload or {},
        }
        if not self.enabled():
            _log(
                {
                    "timestamp": body["timestamp"],
                    "source": self._source,
                    "severity": "MEDIUM",
                    "message": "Service Bus unavailable; event not published",
                    "correlationId": correlation_id,
                    "data": {"topic": topic, "eventType": event_type},
                }
            )
            raise PublishError(
                f"Service Bus not configured; {event_type} could not be published"
            )
        try:
            client = self._get_client()
            with client.get_topic_sender(topic) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(body, default=str),
                        content_type="application/json",
                        subject=event_type,
                        message_id=body["eventId"],
                        correlation_id=correlation_id,
                        application_properties={
                            "eventType": event_type,
                            "producer": self._source,
                            "causationId": causation_id or "",
                        },
                    )
                )
        except Exception as exc:  # noqa: BLE001
            _log(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "source": self._source,
                    "severity": "HIGH",
                    "message": "Service Bus publish failed",
                    "correlationId": correlation_id,
                    "data": {
                        "topic": topic,
                        "eventType": event_type,
                        "error": f"{type(exc).__name__}: {exc}",
                    },
                }
            )
            raise PublishError(
                f"publish to {topic} failed: {type(exc).__name__}: {exc}"
            ) from exc
        return {"topic": topic, "eventId": body["eventId"]}

    def publish_error(
        self,
        *,
        correlation_id: str,
        error_code: str,
        message: str,
        severity: str = "HIGH",
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Route an error to korenet-infrastructure-errors. Must not raise —
        it is called from exception handlers.
        """
        body = {
            "correlationId": correlation_id,
            "severity": severity,
            "topic": "korenet-infrastructure-errors",
            "source": self._source,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": {"code": error_code, "message": message, "category": "infra"},
            "context": context or {},
        }
        _log({**body, "message": message})
        if not self.enabled():
            return False
        try:  # pragma: no cover - live Azure
            client = self._get_client()
            with client.get_topic_sender("korenet-infrastructure-errors") as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(body, default=str),
                        content_type="application/json",
                        subject=error_code,
                        correlation_id=correlation_id,
                    )
                )
            return True
        except Exception:  # noqa: BLE001 - never raise from the error path
            return False

    def close(self) -> None:  # pragma: no cover - lifecycle
        if self._client is not None:
            try:
                self._client.close()
            finally:
                self._client = None
