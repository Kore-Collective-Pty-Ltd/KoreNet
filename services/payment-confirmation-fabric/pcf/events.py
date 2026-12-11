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

    def emit_nostro(
        self, report, prev_nostro: Optional[str], account_id: Optional[str] = None
    ) -> bool:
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
        if account_id:
            body["accountId"] = str(account_id)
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

    @staticmethod
    def _beneficiary_account(payment: dict) -> Optional[str]:
        """Beneficiary-side account identity, only when the payment row
        actually carries it — never fabricated.

        ``payee_account`` is the explicit beneficiary account
        (``nostro.destination_expectation``). ``receiving_account`` is the
        nostro/receiving account on OUR side for outbound payments, so it is
        only treated as the beneficiary account for inbound (CREDIT)
        payments, where it is the account being credited."""
        p = payment or {}
        acct = p.get("payee_account") or p.get("beneficiary_account")
        if acct:
            return str(acct)
        if str(p.get("direction") or "").upper() in ("IN", "INBOUND", "CREDIT"):
            return str(p["receiving_account"]) if p.get("receiving_account") else None
        return None

    def emit_transition(
        self,
        payment: dict,
        prev_hash: Optional[str],
        report,
        finality_vector=None,
    ) -> bool:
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
        acct = self._beneficiary_account(payment)
        if acct:
            body["accountId"] = acct
        payee_id = (payment or {}).get("payee_identifier")
        if payee_id:
            body["beneficiaryId"] = str(payee_id)
        if finality_vector is not None:
            # PaymentFinalityVector (object or as_dict()) — id + state only
            # when a vector was actually evaluated; never synthesised.
            if isinstance(finality_vector, dict):
                vid = finality_vector.get("vectorId")
                fstate = finality_vector.get("finalityState")
            else:
                vid = getattr(finality_vector, "vector_id", None)
                fs = getattr(finality_vector, "finality_state", None)
                fstate = getattr(fs, "value", fs)
            if vid:
                body["finalityVectorId"] = str(vid)
            if fstate:
                body["finalityState"] = str(fstate)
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


# ---------------------------------------------------------------------------
# Ledger Live Bridge §13 event catalog + idempotent outbox publisher
# ---------------------------------------------------------------------------

LEDGER_LIVE_EVENTS = (
    "ledger.entry.detected",
    "ledger.balance.changed",
    "ledger.transaction.posted",
    "ledger.payment.matched",
    "ledger.payment.unmatched",
    "ledger.source.conflict",
    "ledger.discrepancy.raised",
    "ledger.authority.changed",
    "ledger.finality.changed",
    "ledger.reconciliation.completed",
    "ledger.reconciliation.failed",
    "ledger.nostro.break",
    "payment.submitted",
    "payment.accepted",
    "payment.posted",
    "payment.settled",
    "payment.credited",
    "payment.available",
    "payment.final",
    "payment.failed",
    "payment.returned",
    "settlement.completed",
    "settlement.failed",
)

#: topic per event-name prefix; overridable per environment.
LEDGER_TOPICS = {
    "ledger": os.environ.get("PCF_LEDGER_TOPIC", "ledger.events"),
    "payment": os.environ.get(
        "PCF_PAYMENT_LIFECYCLE_TOPIC", "payment.lifecycle.events"
    ),
    "settlement": os.environ.get("PCF_SETTLEMENT_TOPIC", "settlement-events"),
}

#: lifecycle state → payment.* event (only emitted for AUTHORITATIVE states).
LIFECYCLE_EVENT = {
    "SUBMITTED": "payment.submitted",
    "ACCEPTED": "payment.accepted",
    "POSTED": "payment.posted",
    "SETTLED": "payment.settled",
    "CREDITED": "payment.credited",
    "AVAILABLE": "payment.available",
    "FINAL": "payment.final",
    "FAILED": "payment.failed",
    "REJECTED": "payment.failed",
    "RETURNED": "payment.returned",
    "REVERSED": "payment.returned",
}


def ledger_message_id(event_name: str, idempotency_key: str) -> str:
    return hashlib.sha256(f"{event_name}|{idempotency_key}".encode()).hexdigest()


class LedgerOutbox:
    """Outbox for §13 events. Records are deduplicated by deterministic
    message id; ``flush`` delivers via Service Bus when configured. Nothing is
    reported as delivered until the broker accepted it (fail-closed)."""

    def __init__(self, max_records: int = 50_000) -> None:
        import threading

        self._lock = threading.Lock()
        self._records: dict = {}
        self._order: list = []
        self._max = max_records
        self._client = None
        conn = os.environ.get("SERVICE_BUS_CONNECTION_STRING")
        fqdn = os.environ.get("SERVICE_BUS_FQDN")
        try:
            if fqdn:
                from azure.identity import DefaultAzureCredential
                from azure.servicebus import ServiceBusClient

                self._client = ServiceBusClient(
                    fqdn, credential=DefaultAzureCredential()
                )
            elif conn:
                from azure.servicebus import ServiceBusClient

                self._client = ServiceBusClient.from_connection_string(conn)
        except Exception as exc:  # pragma: no cover
            logger.error("ledger outbox service bus init failed: %s", exc)
            self._client = None

    @property
    def transport(self) -> str:
        return "SERVICE_BUS" if self._client else "DISABLED_FAIL_CLOSED"

    def report_infrastructure_error(self, code: str, correlation_id: str) -> bool:
        from datetime import datetime, timezone

        event = {
            "eventType": "pcf.infrastructure.error",
            "correlationId": correlation_id,
            "causationId": correlation_id,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "severity": "HIGH",
            "source": "payment-confirmation-fabric",
            "error": {"code": code},
        }
        logger.error(json.dumps(event))
        if self._client is None:
            logger.error(
                json.dumps(
                    dict(
                        event,
                        eventType="pcf.error.delivery.failed",
                        delivery="TRANSPORT_UNAVAILABLE",
                    )
                )
            )
            return False
        try:
            from azure.servicebus import ServiceBusMessage

            with self._client.get_topic_sender(
                "korenet-infrastructure-errors", socket_timeout=1
            ) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(event),
                        message_id=ledger_message_id(code, correlation_id),
                        correlation_id=correlation_id,
                        subject=event["eventType"],
                    ),
                    timeout=1,
                )
            return True
        except Exception:
            logger.error(
                json.dumps(
                    dict(
                        event,
                        eventType="pcf.error.delivery.failed",
                        delivery="BROKER_REJECTED",
                    )
                )
            )
            return False

    def enqueue(
        self,
        event_name: str,
        body: dict,
        *,
        idempotency_key: str,
        correlation_id: Optional[str],
    ) -> Optional[str]:
        if event_name not in LEDGER_LIVE_EVENTS:
            raise ValueError(f"{event_name} is not a catalogued ledger-live event")
        mid = ledger_message_id(event_name, idempotency_key)
        with self._lock:
            if mid in self._records:
                return None  # idempotent — already enqueued
            if len(self._records) >= self._max:
                raise RuntimeError("ledger outbox full — fail closed")
            self._records[mid] = {
                "messageId": mid,
                "eventName": event_name,
                "topic": LEDGER_TOPICS[event_name.split(".", 1)[0]],
                "correlationId": correlation_id,
                "body": {"eventType": event_name, **body},
                "status": "PENDING",
                "attempts": 0,
            }
            self._order.append(mid)
        return mid

    def pending(self) -> list:
        return [
            self._records[m]
            for m in self._order
            if self._records[m]["status"] == "PENDING"
        ]

    def flush(self, limit: int = 500) -> dict:
        if not self._client:
            return {
                "delivered": 0,
                "pending": len(self.pending()),
                "transport": self.transport,
            }
        from azure.servicebus import ServiceBusMessage

        delivered = failed = 0
        for rec in self.pending()[:limit]:
            rec["attempts"] += 1
            try:
                with self._client.get_topic_sender(rec["topic"]) as sender:
                    sender.send_messages(
                        ServiceBusMessage(
                            json.dumps(rec["body"], default=str),
                            message_id=rec["messageId"],
                            correlation_id=rec["correlationId"],
                            subject=rec["eventName"],
                        )
                    )
                rec["status"] = "DELIVERED"
                delivered += 1
            except Exception as exc:  # pragma: no cover
                failed += 1
                rec["lastError"] = str(exc)[:300]
                if rec["attempts"] >= 10:
                    rec["status"] = "DEAD_LETTERED"
        return {
            "delivered": delivered,
            "failed": failed,
            "pending": len(self.pending()),
            "transport": self.transport,
        }

    def stats(self) -> dict:
        counts: dict = {}
        for r in self._records.values():
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        return {
            "transport": self.transport,
            "records": len(self._records),
            "byStatus": counts,
        }
