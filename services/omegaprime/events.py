"""OmegaPrime event emitter — canonical KoreNet envelope.

Every authoritative action emits a structured event (NO_EVENT_NO_ACTION).
stdout is a local log sink, not proof of durable delivery. Service Bus activates
from env (SERVICE_BUS_NAMESPACE_FQDN + OMEGAPRIME_EVENT_TOPIC, Workload Identity).
Send failures are surfaced in logs; production readiness additionally requires
a recent broker send acknowledgement, not merely configured credentials.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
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
        self._last_confirmed = 0.0
        self._last_failed = 0.0
        self._lock = threading.RLock()
        fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        topic = os.getenv("OMEGAPRIME_EVENT_TOPIC", "omegaprime-events").strip()
        self._topic = topic
        if fqdn:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.servicebus import ServiceBusClient, TransportType

                self._sb_client = ServiceBusClient(
                    fully_qualified_namespace=fqdn,
                    credential=DefaultAzureCredential(),
                    transport_type=TransportType.AmqpOverWebsocket,
                )
                self._sb_sender = self._sb_client.get_topic_sender(topic)
            except Exception as exc:  # fail open to stdout-only, but say so
                self._log.error(
                    json.dumps(
                        {
                            "korenet_event": {
                                "eventType": "omegaprime.eventbus.unavailable",
                                "reasonType": type(exc).__name__,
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

                target = (payload or {}).get("topic", self._topic)
                if target not in (self._topic, "korenet-infrastructure-errors"):
                    raise EventValidationError("Unapproved OmegaPrime error topic")
                sender = (
                    self._sb_sender
                    if target == self._topic
                    else self._sb_client.get_topic_sender(target)
                )
                try:
                    with self._lock:
                        sender.send_messages(
                            ServiceBusMessage(
                                json.dumps(envelope),
                                message_id=envelope["correlationId"],
                                correlation_id=envelope["correlationId"],
                                subject=envelope["eventType"],
                            )
                        )
                        if target == self._topic:
                            self._last_confirmed = time.monotonic()
                finally:
                    if sender is not self._sb_sender:
                        sender.close()
            except Exception as exc:
                self._last_failed = time.monotonic()
                self._log.error(
                    json.dumps(
                        {
                            "korenet_event": {
                                "eventType": "omegaprime.eventbus.send_failed",
                                "correlationId": correlation_id,
                                "reasonType": type(exc).__name__,
                            },
                            "service": self._service,
                        }
                    )
                )
        return envelope

    def confirm_transport(self, correlation_id: str) -> bool:
        with self._lock:
            if self._sb_sender is None:
                return False
            if (
                self._last_confirmed
                and time.monotonic() - self._last_confirmed < 60
                and self._last_failed <= self._last_confirmed
            ):
                return True
            self.emit(
                "omegaprime.readiness.probe",
                correlation_id,
                {"purpose": "audit-transport-readiness"},
                causation_id=correlation_id,
            )
            return (
                self._last_confirmed > self._last_failed
                and time.monotonic() - self._last_confirmed < 60
            )

    def close(self) -> None:
        if self._sb_client is not None:
            try:
                self._sb_client.close()
            except Exception as error:
                self._log.error(
                    json.dumps(
                        {
                            "eventType": "omegaprime.eventbus.close_failed",
                            "reasonType": type(error).__name__,
                            "source": self._service,
                        }
                    )
                )
