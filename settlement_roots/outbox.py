"""Azure Service Bus error outbox + Teams error-channel routing.

spec.eventBus: publish every error to the category topic; retry only
retryable failures; dead-letter unresolved failures; silent failure is never
allowed.

spec.teamsRouting: route every error to the category's Teams channel through
an injected Graph sender; message policy forbids account numbers, identity
documents and vault secrets.

The durable outbox record is local (pluggable); the transport is injected.
Without a transport the outbox still records the event — it is queued, not
dropped (publishEveryError is the spec).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Protocol

from .errors import ErrorEvent, scrub_detail
from .spec import HandoffSpec


class ServiceBusTransport(Protocol):
    def send(self, topic: str, message: Dict[str, Any]) -> str:
        """Send to a Service Bus topic; returns a broker message id.
        Raises on transport failure — the outbox then retries/dead-letters."""
        ...


class TeamsSender(Protocol):
    def post(self, channel: str, message: Dict[str, Any]) -> None: ...


@dataclass
class OutboxRecord:
    topic: str
    payload: Dict[str, Any]
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: str = "PENDING"          # PENDING | SENT | DEAD_LETTER
    attempts: int = 0
    last_error: str = ""
    broker_message_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ServiceBusOutbox:
    """Store-and-forward error publisher with retry + dead-letter."""

    def __init__(self, spec: HandoffSpec,
                 transport: Optional[ServiceBusTransport] = None,
                 max_attempts: int = 5):
        self.spec = spec
        self.transport = transport
        self.max_attempts = max_attempts
        self.records: List[OutboxRecord] = []

    def topic_for(self, category: str) -> str:
        return self.spec.event_topics.get(
            category, self.spec.event_topics.get("INFRASTRUCTURE",
                                                 "korenet-infrastructure-errors"))

    def publish(self, event: ErrorEvent) -> OutboxRecord:
        rec = OutboxRecord(topic=self.topic_for(event.category),
                           payload=event.to_dict())
        self.records.append(rec)
        self._try_send(rec)
        return rec

    def _try_send(self, rec: OutboxRecord) -> None:
        if self.transport is None:
            return  # queued, not dropped — flush() will send when a transport arrives
        rec.attempts += 1
        try:
            rec.broker_message_id = self.transport.send(rec.topic, rec.payload)
            rec.status = "SENT"
        except Exception as exc:  # noqa: BLE001 — transport errors must surface
            rec.last_error = str(exc)
            if rec.attempts >= self.max_attempts or not rec.payload.get("retryable"):
                rec.status = "DEAD_LETTER"

    def flush(self) -> None:
        """Retry pending records (retryable only, per spec errorPolicy)."""
        for rec in self.records:
            if rec.status != "PENDING":
                continue
            if self.transport is None:
                break
            rec.attempts += 1
            try:
                rec.broker_message_id = self.transport.send(rec.topic, rec.payload)
                rec.status = "SENT"
            except Exception as exc:  # noqa: BLE001
                rec.last_error = str(exc)
                if (rec.attempts >= self.max_attempts
                        or not rec.payload.get("retryable")):
                    rec.status = "DEAD_LETTER"

    def dead_letters(self) -> List[OutboxRecord]:
        return [r for r in self.records if r.status == "DEAD_LETTER"]

    def pending(self) -> List[OutboxRecord]:
        return [r for r in self.records if r.status == "PENDING"]


class TeamsErrorRouter:
    """Routes error events to the spec's Teams channels via Graph.

    Message policy enforced: includes correlation/payment/root/error/case
    link; NEVER includes account numbers, identity docs or vault secrets.
    """

    def __init__(self, spec: HandoffSpec, sender: Optional[TeamsSender] = None):
        self.spec = spec
        self.sender = sender
        self.posted: List[Dict[str, Any]] = []
        self.failures: List[str] = []

    def route(self, event: ErrorEvent) -> Optional[Dict[str, Any]]:
        channel = self.spec.teams_channels.get(event.category)
        if not channel:
            return None
        policy = self.spec.teams_message_policy
        msg: Dict[str, Any] = {"channel": channel}
        if policy.get("includeCorrelationId", True):
            msg["correlationId"] = event.correlation_id
        if policy.get("includePaymentId", True):
            msg["paymentId"] = event.payment_id
        if policy.get("includeSettlementRootId", True):
            msg["settlementRootId"] = event.settlement_root_id
        if policy.get("includeErrorCode", True):
            msg["errorCode"] = event.error_code
        if policy.get("includeSecureCaseLink", True):
            msg["secureCaseReference"] = event.secure_case_reference
        msg["category"] = event.category
        msg["severity"] = event.severity
        msg["message"] = event.message
        # Prohibited fields are simply never populated — the policy keys are
        # hard-false in the spec and no code path reads them otherwise.
        self.posted.append(msg)
        if self.sender is not None:
            try:
                self.sender.post(channel, msg)
            except Exception as exc:  # noqa: BLE001
                self.failures.append(str(exc))
        return msg


class ErrorDispatcher:
    """Fan-out: every SettlementBlocked -> outbox topic + Teams channel.
    Dispatch is mandatory per spec; emit failures are recorded, not hidden."""

    def __init__(self, outbox: ServiceBusOutbox, teams: TeamsErrorRouter):
        self.outbox = outbox
        self.teams = teams
        self.emitted: List[ErrorEvent] = []

    def emit(self, exc) -> ErrorEvent:
        from .errors import event_from
        event = event_from(exc)
        self.emitted.append(event)
        self.outbox.publish(event)
        self.teams.route(event)
        return event
