"""Enhancement #38 — Deterministic event-sourcing backbone.

Every critical operation is captured as an append-only, hash-chained
``DomainEvent`` so state can be replayed deterministically and any divergence
between the replayed state and an independently-recorded checkpoint is detected.

This mirrors the KoreChain GENESIS-07 hash-chaining discipline (each event
commits to the previous event's hash), but scoped to in-service operation
streams that feed the canonical ledger — never a shadow ledger, never a direct
DB write shortcut.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, TypeVar

from korenet_infrastructure.treasury_clearing.errors import UetrFormatError
from korenet_infrastructure.treasury_clearing.uetr import UetrService

from .errors import SovereignCoreError

GENESIS_PREV_HASH = "GENESIS-07"
_uetr = UetrService()

S = TypeVar("S")


class EventSourcingError(SovereignCoreError):
    code = "EVENT_SOURCING_ERROR"
    category = "settlement"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class DomainEvent:
    seq: int
    event_type: str
    uetr: str
    correlation_id: str
    payload: Dict[str, Any]
    recorded_at: str
    prev_hash: str
    event_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "seq": self.seq,
            "eventType": self.event_type,
            "uetr": self.uetr,
            "correlationId": self.correlation_id,
            "payload": self.payload,
            "recordedAt": self.recorded_at,
            "prevHash": self.prev_hash,
            "eventHash": self.event_hash,
        }


def _compute_hash(
    seq: int,
    event_type: str,
    uetr: str,
    correlation_id: str,
    payload: Dict[str, Any],
    recorded_at: str,
    prev_hash: str,
) -> str:
    canonical = json.dumps(
        {
            "seq": seq,
            "eventType": event_type,
            "uetr": uetr,
            "correlationId": correlation_id,
            "payload": payload,
            "recordedAt": recorded_at,
            "prevHash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class EventLog:
    """Append-only, hash-chained, deterministically-replayable event stream."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._events: List[DomainEvent] = []

    def append(
        self,
        event_type: str,
        *,
        uetr: str,
        correlation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        recorded_at: Optional[str] = None,
    ) -> DomainEvent:
        if not event_type:
            raise EventSourcingError("event_type is required")
        if not correlation_id:
            raise EventSourcingError("correlation_id is required (fail-closed)")
        try:
            uetr = _uetr.normalize(uetr)
        except UetrFormatError as exc:
            raise EventSourcingError(str(exc)) from exc
        payload = dict(payload or {})
        recorded_at = recorded_at or _utcnow()
        with self._lock:
            seq = len(self._events)
            prev_hash = (
                self._events[-1].event_hash if self._events else GENESIS_PREV_HASH
            )
            event_hash = _compute_hash(
                seq, event_type, uetr, correlation_id, payload, recorded_at, prev_hash
            )
            event = DomainEvent(
                seq=seq,
                event_type=event_type,
                uetr=uetr,
                correlation_id=correlation_id,
                payload=payload,
                recorded_at=recorded_at,
                prev_hash=prev_hash,
                event_hash=event_hash,
            )
            self._events.append(event)
            return event

    def events(self) -> List[DomainEvent]:
        with self._lock:
            return list(self._events)

    def verify_chain(self) -> bool:
        """Recompute the whole chain; return False on any tamper/break."""
        with self._lock:
            prev = GENESIS_PREV_HASH
            for idx, ev in enumerate(self._events):
                if ev.seq != idx or ev.prev_hash != prev:
                    return False
                expected = _compute_hash(
                    ev.seq,
                    ev.event_type,
                    ev.uetr,
                    ev.correlation_id,
                    ev.payload,
                    ev.recorded_at,
                    ev.prev_hash,
                )
                if expected != ev.event_hash:
                    return False
                prev = ev.event_hash
            return True

    def replay(self, reducer: Callable[[S, DomainEvent], S], initial: S) -> S:
        """Deterministically fold events into a reconstructed state."""
        if not self.verify_chain():
            raise EventSourcingError("chain integrity check failed; refusing replay")
        state = initial
        for ev in self.events():
            state = reducer(state, ev)
        return state

    def divergence(
        self,
        reducer: Callable[[S, DomainEvent], S],
        initial: S,
        expected_state: S,
    ) -> Optional[Dict[str, Any]]:
        """Return None if replayed state matches ``expected_state`` else a diff."""
        replayed = self.replay(reducer, initial)
        if replayed == expected_state:
            return None
        return {"replayed": replayed, "expected": expected_state}
