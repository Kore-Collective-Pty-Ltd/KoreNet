"""Service Bus publisher for krpt.payment.* confirmation events.

Deterministic message IDs (sha256 of uetr + dimensioned state) so Service Bus
duplicate detection swallows replays. correlationId = payment UETR,
causationId = previous-state hash. Fail-closed: if no connection string is
configured the publisher is a no-op that logs — it never pretends to emit.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from typing import Optional

logger = logging.getLogger("pcf.events")

_TOPIC = os.environ.get("PCF_CONFIRMATION_TOPIC", "payment.confirmation.events")
_NOSTRO_TOPIC = os.environ.get("PCF_NOSTRO_TOPIC", "nostro.events")


def _msg_id(uetr: str, dim_states: str) -> str:
    return hashlib.sha256(f"{uetr}|{dim_states}".encode()).hexdigest()


class EventPublisher:
    def __init__(self) -> None:
        self._senders = {}
        conn = os.environ.get("SERVICE_BUS_CONNECTION_STRING")
        if not conn:
            logger.warning(
                "SERVICE_BUS_CONNECTION_STRING absent — events disabled (fail-closed)"
            )
            return
        try:
            from azure.servicebus import ServiceBusClient

            self._client = ServiceBusClient.from_connection_string(conn)
            for t in (_TOPIC, _NOSTRO_TOPIC):
                self._senders[t] = self._client.get_topic_sender(t)
        except Exception as exc:  # pragma: no cover
            logger.error("service bus init failed: %s", exc)
            self._senders = {}

    @property
    def _sender(self):
        return self._senders.get(_TOPIC)

    def emit_nostro(self, report, prev_nostro: Optional[str]) -> bool:
        """krpt.nostro.* event on a nostro-dimension transition."""
        sender = self._senders.get(_NOSTRO_TOPIC)
        if not sender:
            return False
        uetr = str(report.uetr or report.payment_id)
        body = {
            "eventType": f"krpt.nostro.{report.nostro_state.lower()}",
            "paymentId": report.payment_id,
            "uetr": report.uetr,
            "nostroState": report.nostro_state,
            "evidenceIds": [
                e for e in report.evidence_ids if "nostro" in e or "statement" in e
            ],
            "exceptions": report.exceptions,
        }
        try:
            from azure.servicebus import ServiceBusMessage

            sender.send_messages(
                ServiceBusMessage(
                    json.dumps(body, default=str),
                    message_id=_msg_id(uetr + ":nostro", report.nostro_state),
                    correlation_id=uetr,
                    subject="krpt.nostro.transition",
                    application_properties={
                        "previousNostroState": prev_nostro or "none"
                    },
                )
            )
            return True
        except Exception as exc:  # pragma: no cover
            logger.error("nostro emit failed for %s: %s", uetr, exc)
            return False

    def emit_transition(self, payment: dict, prev_hash: Optional[str], report) -> bool:
        if not self._sender:
            return False
        dim_states = "|".join(
            getattr(report, f"{n}_state")
            for n in (
                "source",
                "nostro",
                "settlement",
                "destination",
                "beneficiary",
                "reconciliation",
            )
        )
        uetr = str(report.uetr or report.payment_id)
        body = {
            "eventType": f"krpt.payment.{report.overall_state.lower()}",
            "paymentId": report.payment_id,
            "uetr": report.uetr,
            "koreId": report.kore_id,
            "overallState": report.overall_state,
            "dimensions": {
                "source": report.source_state,
                "nostro": report.nostro_state,
                "settlement": report.settlement_state,
                "destination": report.destination_state,
                "beneficiary": report.beneficiary_state,
                "reconciliation": report.reconciliation_state,
            },
            "evidenceIds": report.evidence_ids,
            "exceptions": report.exceptions,
        }
        try:
            from azure.servicebus import ServiceBusMessage

            msg = ServiceBusMessage(
                json.dumps(body, default=str),
                message_id=_msg_id(uetr, dim_states),
                correlation_id=uetr,
                subject="krpt.payment.confirmation",
                application_properties={
                    "previousStateHash": prev_hash or "none",
                    "overallState": report.overall_state,
                },
            )
            self._sender.send_messages(msg)
            return True
        except Exception as exc:  # pragma: no cover
            logger.error("emit failed for %s: %s", uetr, exc)
            return False
