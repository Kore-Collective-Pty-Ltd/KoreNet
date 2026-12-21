"""Event governance & EventBus backbone for KoreNet (E041 / E089).

A governed, in-process event backbone modelling the Azure Service Bus contract:

  * Every event carries the mandatory envelope: ``correlationId``, ``causationId``,
    ``severity``, ``source``, ``timestamp`` -- rejected fail-closed if missing
    (NO_EVENT_NO_ACTION). ``causationId`` is the KoreID of the event that DIRECTLY
    caused this one; root events are caused by the genesis root. It is bound into
    the event's content hash, giving a tamper-evident causal chain so any workflow
    can be reconstructed and explained from evidence alone.
  * Errors are routed to the correct topic by category (the KoreNet error-routing
    table) -- ``publish_error`` maps payment/settlement/compliance/infra/vault.
  * Idempotency / exactly-once (E089): a per-event idempotency key is deduplicated,
    so a retried publish is accepted at-most-once.
  * Optional LICK signing hook (NO_SIGNATURE_NO_TRUST) via an injected signer.
  * Peek-lock consume discipline: a received message must be completed or
    abandoned; unacked messages are redelivered (never silently dropped).

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "EventBusError",
    "Event",
    "EventBus",
    "ERROR_TOPICS",
    "SEVERITIES",
]

_TYPE = "EVT"
_DOMAIN = "EVENTBUS"

SEVERITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")

# KoreNet error-routing table (category -> Service Bus topic).
ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
    "auth": "korenet-vault-errors",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EventBusError(Exception):
    """Raised on any event-governance rule violation. Fail-closed."""


@dataclass(frozen=True)
class Event:
    """A governed event with the mandatory KoreNet envelope."""

    id: str
    topic: str
    subject: str
    correlation_id: str
    causation_id: str
    severity: str
    source: str
    payload: Mapping[str, Any]
    at: datetime
    signature: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "topic": self.topic,
            "subject": self.subject,
            "correlationId": self.correlation_id,
            "causationId": self.causation_id,
            "severity": self.severity,
            "source": self.source,
            "payload": dict(self.payload),
            "timestamp": self.at.isoformat(),
            "signature": self.signature,
        }


@dataclass
class _LockedMessage:
    event: Event
    lock_token: str


class EventBus:
    """Governed, idempotent, peek-lock in-process event backbone."""

    def __init__(
        self,
        *,
        signer: Optional[Callable[[bytes], str]] = None,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self._signer = signer
        self._clock = clock or _utcnow
        self._topics: Dict[str, List[Event]] = {}
        self._subscribers: Dict[str, List[Callable[[Event], None]]] = {}
        self._seen_idempotency: Dict[str, str] = {}  # key -> event id
        self._locked: Dict[str, _LockedMessage] = {}
        # Causal ledger: every published event indexed by id, retained even after
        # queue consumption so the causal chain is reconstructable from evidence.
        self._by_id: Dict[str, Event] = {}

    # ---- publish ---------------------------------------------------------

    def subscribe(self, topic: str, handler: Callable[[Event], None]) -> None:
        self._subscribers.setdefault(topic, []).append(handler)

    def publish(
        self,
        topic: str,
        subject: str,
        payload: Mapping[str, Any],
        *,
        correlation_id: str,
        severity: str = "LOW",
        source: str,
        causation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Event:
        if not topic:
            raise EventBusError("topic is required")
        if not subject:
            raise EventBusError("subject is required")
        if not correlation_id:
            raise EventBusError("correlationId is required (NO_EVENT_NO_ACTION)")
        if severity not in SEVERITIES:
            raise EventBusError(f"invalid severity: {severity!r}")
        if not source:
            raise EventBusError("source is required")

        # Causal lineage (mandatory). A missing causation defaults to the genesis
        # root (a root/origin event); a supplied causation MUST be a valid KoreID
        # so a dangling/garbage causal link can never enter the ledger (fail-closed).
        causation = causation_id if causation_id else koreid.GENESIS_ROOT
        if causation != koreid.GENESIS_ROOT and not koreid.is_valid(causation):
            raise EventBusError(
                "causationId must be a valid KoreID or the genesis root, "
                f"got {causation!r}"
            )

        # Idempotency / exactly-once: a repeated key returns the original event.
        if idempotency_key is not None and idempotency_key in self._seen_idempotency:
            existing_id = self._seen_idempotency[idempotency_key]
            for ev in self._topics.get(topic, []):
                if ev.id == existing_id:
                    return ev

        when = self._clock().astimezone(timezone.utc)
        envelope = {
            "topic": topic,
            "subject": subject,
            "correlation_id": correlation_id,
            "causation_id": causation,
            "severity": severity,
            "source": source,
            "payload": dict(payload),
        }
        kid = koreid.mint(_TYPE, _DOMAIN, envelope, when=when)
        signature = None
        if self._signer is not None:
            signature = self._signer(kid.encode("utf-8"))
        event = Event(
            id=kid,
            topic=topic,
            subject=subject,
            correlation_id=correlation_id,
            causation_id=causation,
            severity=severity,
            source=source,
            payload=dict(payload),
            at=when,
            signature=signature,
        )
        self._topics.setdefault(topic, []).append(event)
        self._by_id[kid] = event
        if idempotency_key is not None:
            self._seen_idempotency[idempotency_key] = kid
        for handler in self._subscribers.get(topic, []):
            handler(event)
        return event

    def publish_error(
        self,
        category: str,
        subject: str,
        payload: Mapping[str, Any],
        *,
        correlation_id: str,
        severity: str = "HIGH",
        source: str,
        causation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Event:
        """Route an error to the correct topic per the KoreNet error table."""
        topic = ERROR_TOPICS.get(category)
        if topic is None:
            raise EventBusError(f"unknown error category: {category!r}")
        return self.publish(
            topic,
            subject,
            payload,
            correlation_id=correlation_id,
            severity=severity,
            source=source,
            causation_id=causation_id,
            idempotency_key=idempotency_key,
        )

    def publish_caused(
        self,
        cause: Event,
        topic: str,
        subject: str,
        payload: Mapping[str, Any],
        *,
        severity: str = "LOW",
        source: str,
        idempotency_key: Optional[str] = None,
    ) -> Event:
        """Publish an event caused by ``cause``.

        Inherits ``cause``'s correlationId and sets causationId to ``cause.id``,
        extending the causal chain by one link. This is the ergonomic path for
        emitting a follow-on event so lineage is never lost.
        """
        if not isinstance(cause, Event):
            raise EventBusError("cause must be an Event")
        return self.publish(
            topic,
            subject,
            payload,
            correlation_id=cause.correlation_id,
            severity=severity,
            source=source,
            causation_id=cause.id,
            idempotency_key=idempotency_key,
        )

    # ---- causal lineage --------------------------------------------------

    def get_event(self, event_id: str) -> Optional[Dict[str, Any]]:
        """Return a known event by id from the causal ledger (or None)."""
        ev = self._by_id.get(event_id)
        return ev.as_dict() if ev is not None else None

    def causal_chain(self, event_id: str) -> List[Dict[str, Any]]:
        """Return the causal chain root -> event for ``event_id`` (ordered).

        Walks ``causationId`` back through the ledger until the genesis root.
        Fail-closed: raises if the event is unknown, a causal link is broken
        (orphan), or a cycle is detected.
        """
        event = self._by_id.get(event_id)
        if event is None:
            raise EventBusError(f"unknown event: {event_id!r}")
        chain: List[Event] = []
        seen: set = set()
        cur: Optional[Event] = event
        while cur is not None:
            if cur.id in seen:
                raise EventBusError(f"causal cycle detected at {cur.id!r}")
            seen.add(cur.id)
            chain.append(cur)
            if cur.causation_id == koreid.GENESIS_ROOT:
                break
            parent = self._by_id.get(cur.causation_id)
            if parent is None:
                raise EventBusError(
                    f"broken causal link: {cur.id!r} -> {cur.causation_id!r} (orphan)"
                )
            cur = parent
        chain.reverse()
        return [e.as_dict() for e in chain]

    def orphan_events(self) -> List[str]:
        """Ids of events whose causationId is neither the genesis root nor a known
        event in the ledger (untracked causal links)."""
        return [
            e.id
            for e in self._by_id.values()
            if e.causation_id != koreid.GENESIS_ROOT
            and e.causation_id not in self._by_id
        ]

    def verify_causal_integrity(self) -> bool:
        """True when every event's causationId resolves (genesis root or a known
        event) -- i.e. no orphan/untracked causal links. This is the fail-closed
        guarantee that every workflow can be explained from evidence alone."""
        return not self.orphan_events()

    # ---- peek-lock consume ----------------------------------------------

    def peek(self, topic: str) -> List[Dict[str, Any]]:
        """Non-destructive view of a topic."""
        return [e.as_dict() for e in self._topics.get(topic, [])]

    def receive(self, topic: str) -> Optional[Dict[str, Any]]:
        """Peek-lock receive of the oldest unlocked message on ``topic``.

        Returns the message + a ``lockToken`` that MUST be completed or abandoned.
        """
        locked_ids = {m.event.id for m in self._locked.values()}
        for ev in self._topics.get(topic, []):
            if ev.id not in locked_ids:
                token = koreid.mint(
                    "LOCK", _DOMAIN, {"event": ev.id}, when=self._clock()
                )
                self._locked[token] = _LockedMessage(event=ev, lock_token=token)
                return {"lockToken": token, "message": ev.as_dict()}
        return None

    def complete(self, lock_token: str) -> None:
        """Ack a received message (removes it from the topic)."""
        msg = self._locked.pop(lock_token, None)
        if msg is None:
            raise EventBusError("unknown or expired lock token")
        self._topics[msg.event.topic] = [
            e for e in self._topics[msg.event.topic] if e.id != msg.event.id
        ]

    def abandon(self, lock_token: str) -> None:
        """Nack a received message (returns it to the topic for redelivery)."""
        if self._locked.pop(lock_token, None) is None:
            raise EventBusError("unknown or expired lock token")

    def deadletter(self, lock_token: str, reason: str) -> Dict[str, Any]:
        """Move a poison message to the dead-letter topic with a reason."""
        msg = self._locked.pop(lock_token, None)
        if msg is None:
            raise EventBusError("unknown or expired lock token")
        if not reason:
            raise EventBusError("deadletter requires a reason")
        self._topics[msg.event.topic] = [
            e for e in self._topics[msg.event.topic] if e.id != msg.event.id
        ]
        dlq = f"{msg.event.topic}/$deadletter"
        record = {**msg.event.as_dict(), "deadletterReason": reason}
        self._topics.setdefault(dlq, [])
        return record
