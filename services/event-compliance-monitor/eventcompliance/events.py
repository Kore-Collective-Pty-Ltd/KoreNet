"""Compliance event fan-out.

Builds the PASS / control-gap event envelopes and publishes them to the
``korenet-compliance-errors`` Service Bus topic. Publishing is best-effort and
never raises into the reconciliation path; a bus outage degrades to structured
logging (which itself is an auditable record). No secrets are logged.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .models import ControlCheck, Verdict

_LOG = logging.getLogger("eventcompliance.events")

PASS_EVENT = "korenet.compliance.control.pass.v1"
GAP_EVENT = "korenet.compliance.control.gap.v1"


def build_envelope(check: ControlCheck) -> Dict[str, Any]:
    """Deterministic event envelope for a control check."""
    is_pass = check.verdict is Verdict.PASS
    event_type = PASS_EVENT if is_pass else GAP_EVENT
    severity = "INFO" if is_pass else "HIGH"
    return {
        "eventType": event_type,
        "severity": severity,
        "source": "event-compliance-monitor",
        "topic": "korenet-compliance-errors",
        "correlationId": check.correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "control": check.to_dict(),
    }


class ComplianceEventPublisher:
    """Publishes control events to Service Bus (best-effort, fail-open on transport)."""

    def __init__(self, topic: str, service_bus_fqdn: str = ""):
        self._topic = topic
        self._fqdn = service_bus_fqdn
        self._client = None  # lazily created; kept out of the hot path

    def publish(self, check: ControlCheck) -> bool:
        envelope = build_envelope(check)
        return self.publish_envelope(envelope, correlation_id=check.correlation_id)

    def publish_envelope(
        self, envelope: Dict[str, Any], correlation_id: str = ""
    ) -> bool:
        """Publish an arbitrary control envelope (Phase 4 silence/forecast/hold).

        Same best-effort, fail-open contract as :meth:`publish`: a bus outage
        degrades to a structured log (itself an auditable record) and never
        raises into the reconciliation path.
        """
        correlation_id = correlation_id or str(envelope.get("correlationId") or "")
        body = json.dumps(envelope, default=str)
        subject = str(envelope.get("eventType") or "korenet.compliance.event.v1")
        if not self._fqdn:
            # Not wired to a bus (e.g. shadow/dev): the structured log IS the record.
            _LOG.info(body)
            return False
        try:
            self._send(body, subject=subject)
            return True
        except Exception as exc:  # pragma: no cover - transport failure path
            _LOG.error(
                json.dumps(
                    {
                        "source": "event-compliance-monitor",
                        "severity": "HIGH",
                        "topic": "korenet-infrastructure-errors",
                        "correlationId": correlation_id,
                        "error": {
                            "code": "COMPLIANCE_EVENT_PUBLISH_FAILED",
                            "message": str(exc),
                        },
                    },
                    default=str,
                )
            )
            return False

    def _send(self, body: str, subject: str) -> None:  # pragma: no cover - needs Azure
        if self._client is None:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            self._client = ServiceBusClient(self._fqdn, DefaultAzureCredential())
        from azure.servicebus import ServiceBusMessage

        with self._client.get_topic_sender(self._topic) as sender:
            sender.send_messages(ServiceBusMessage(body, subject=subject))
