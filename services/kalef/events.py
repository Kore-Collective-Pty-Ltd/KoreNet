"""K-ALEF event emitter — canonical KoreNet envelope.

Every authoritative action emits a structured event (NO_EVENT_NO_ACTION).
stdout is the always-available durable sink; Service Bus activates from env
(SERVICE_BUS_NAMESPACE_FQDN + KALEF_EVENT_TOPIC, Workload Identity) and is
best-effort — a sink failure is logged, never raised. Same envelope contract
as omegaprime/events.py so downstream consumers see one schema.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

VALID_SEVERITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")


def new_correlation_id() -> str:
    return str(uuid.uuid4())


class EventValidationError(ValueError):
    pass


def build_envelope(
    event_type: str,
    correlation_id: str,
    source: str,
    payload: Optional[Dict[str, Any]] = None,
    severity: str = "LOW",
    causation_id: Optional[str] = None,
) -> Dict[str, Any]:
    if not event_type or not isinstance(event_type, str):
        raise EventValidationError("eventType is required")
    if not correlation_id:
        raise EventValidationError("correlationId is required")
    if not source:
        raise EventValidationError("source is required")
    sev = severity.upper()
    if sev not in VALID_SEVERITIES:
        raise EventValidationError(f"severity must be one of {VALID_SEVERITIES}")
    return {
        "eventType": event_type,
        "correlationId": correlation_id,
        "causationId": causation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "severity": sev,
        "payload": payload or {},
    }


class EventPublisher:
    """Multi-sink publisher: stdout always; Service Bus when configured."""

    def __init__(
        self, service: str, version: str, logger: Optional[logging.Logger] = None
    ) -> None:
        self._service = service
        self._version = version
        self._log = logger or logging.getLogger(service)
        self._sb_sender = None
        self._sb_client = None
        fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        topic = os.getenv("KALEF_EVENT_TOPIC", "kalef-events").strip()
        if fqdn:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.servicebus import ServiceBusClient

                self._sb_client = ServiceBusClient(
                    fully_qualified_namespace=fqdn,
                    credential=DefaultAzureCredential(),
                )
                self._sb_sender = self._sb_client.get_topic_sender(topic)
            except Exception as exc:  # fail open to stdout-only, but say so
                self._log.error(
                    json.dumps(
                        {
                            "korenet_event": {
                                "eventType": "kalef.eventbus.unavailable",
                                "reason": str(exc),
                            },
                            "service": service,
                        }
                    )
                )

    def emit(
        self,
        event_type: str,
        correlation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        severity: str = "LOW",
        causation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        envelope = build_envelope(
            event_type,
            correlation_id,
            f"{self._service}:{self._version}",
            payload,
            severity,
            causation_id,
        )
        line = json.dumps({"korenet_event": envelope, "service": self._service})
        print(line, file=sys.stdout, flush=True)
        if self._sb_sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                self._sb_sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(envelope),
                        message_id=envelope["correlationId"],
                    )
                )
            except Exception as exc:  # surface, never crash the caller
                self._log.error(
                    json.dumps(
                        {
                            "korenet_event": {
                                "eventType": "kalef.eventbus.send_failed",
                                "reason": str(exc),
                                "originalEventType": event_type,
                            },
                            "service": self._service,
                        }
                    )
                )
        return envelope
