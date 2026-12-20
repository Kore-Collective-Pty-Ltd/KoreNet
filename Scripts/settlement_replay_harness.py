#!/usr/bin/env python3
"""
Settlement event replay + idempotency harness  ·  gap G-P1-015.

READ-ONLY / TEST-DOUBLE ONLY. This module NEVER connects to a live Service Bus,
a live database, a cluster, or any payment rail. It has no azure-sdk, requests,
database-driver (pyodbc), or kubectl dependency and MUST NOT acquire one: replaying financial
events against a live broker without an idempotency proof is the exact duplicate
effect this harness exists to disprove. Capture windows are read from disk;
replay runs against in-process doubles.

What it proves
--------------
1. DETERMINISTIC RECOVERY — replaying a captured event window converges to an
   identical terminal state. "Identical" is a SHA-256 fingerprint over the
   canonical projection, not an eyeball comparison.
2. IDEMPOTENCY — duplicate delivery of the same event produces NO second effect.
   The contract is modelled on the genuine idempotency in
   ``KoreNet.API/Services/TreasuryReservationService.cs``: idempotent on
   (IdempotencyKey, RequestHash); a repeat with the SAME hash is suppressed, a
   repeat with a DIFFERENT hash is a fail-closed conflict, never a silent
   overwrite.
3. PEEK-LOCK DISCIPLINE — a consumer that neither completes, abandons nor
   dead-letters a received message is a defect (silent error suppression, per
   AGENTS.md). ``PeekLockBus.leaked_locks()`` detects it; the harness never
   auto-resolves a lease, because auto-completing IS the defect.

Evidence is machine-readable JSON carrying ``correlationId``, following
``docs/runbooks/tools/golive_readiness_check.py``: read-only, fail-closed,
exit 0 (all green) / 2 (any red or any error).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence

GAP_ID = "G-P1-015"
TOOL = "settlement_replay_harness"

# Hard invariant: this module performs no network, database or cluster I/O.
# Enforced by a regression test that greps this module's own source.
MODE = "READ_ONLY"
MUTATES = False
TOUCHES_LIVE_BUS = False

# Canonical settlement event types — mirrors ControlPlaneEventTypes in
# ControlPlaneEvents/Models/ControlPlaneEvent.cs.
EVENT_SETTLEMENT_DISPATCHED = "SETTLEMENT_DISPATCHED"
EVENT_SETTLEMENT_ACKNOWLEDGED = "SETTLEMENT_ACKNOWLEDGED"
EVENT_SETTLEMENT_FINALITY = "SETTLEMENT_FINALITY"

# Monotonic settlement lifecycle. Rank only ever increases (invariant I5 in
# TreasuryReservationService: state transitions are monotonic).
STATUS_RANK: Dict[str, int] = {
    "DISPATCHED": 1,
    "ACKNOWLEDGED": 2,
    "FINALITY": 3,
}

EVENT_TO_STATUS: Dict[str, str] = {
    EVENT_SETTLEMENT_DISPATCHED: "DISPATCHED",
    EVENT_SETTLEMENT_ACKNOWLEDGED: "ACKNOWLEDGED",
    EVENT_SETTLEMENT_FINALITY: "FINALITY",
}

# Envelope fields every KoreNet event must carry (AGENTS.md / EVENT CHANGES).
REQUIRED_ENVELOPE_FIELDS = (
    "eventId",
    "eventType",
    "correlationId",
    "causationId",
    "timestampUtc",
    "idempotencyKey",
)

#: Peek-lock duration modelled on the documented Service Bus default.
DEFAULT_LOCK_DURATION_SECONDS = 30.0


class HarnessError(Exception):
    """Raised on any harness rule violation. Fail-closed — never swallowed."""


# ── canonical hashing ────────────────────────────────────────────────────────


def canonical_json(value: Any) -> str:
    """Deterministic JSON: sorted keys, no insignificant whitespace."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_request_hash(
    settlement_id: str, currency: str, amount: float, idempotency_key: str
) -> str:
    """SHA-256 of the canonical payload string.

    Byte-for-byte the shape used by
    ``TreasuryReservationService.ComputeRequestHash``: pipe-joined,
    currency upper-cased, amount to two decimal places, lower-case hex.
    """
    raw = f"{settlement_id}|{currency.upper()}|{amount:.2f}|{idempotency_key}"
    return sha256_hex(raw)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── captured event window ────────────────────────────────────────────────────


@dataclass(frozen=True)
class CapturedEvent:
    event_id: str
    event_type: str
    correlation_id: str
    causation_id: str
    timestamp_utc: str
    idempotency_key: str
    settlement_id: str
    currency: str
    amount: float
    topic: str

    def request_hash(self) -> str:
        return compute_request_hash(
            self.settlement_id, self.currency, self.amount, self.idempotency_key
        )

    def as_dict(self) -> Dict[str, Any]:
        return {
            "eventId": self.event_id,
            "eventType": self.event_type,
            "correlationId": self.correlation_id,
            "causationId": self.causation_id,
            "timestampUtc": self.timestamp_utc,
            "idempotencyKey": self.idempotency_key,
            "settlementId": self.settlement_id,
            "currency": self.currency,
            "amount": self.amount,
            "topic": self.topic,
        }


@dataclass(frozen=True)
class EventWindow:
    capture_id: str
    correlation_id: str
    captured_at: str
    topic: str
    events: Sequence[CapturedEvent]

    def fingerprint(self) -> str:
        return sha256_hex(canonical_json([e.as_dict() for e in self.events]))


def parse_window(doc: Mapping[str, Any]) -> EventWindow:
    """Parse a captured window. Fail-closed on any missing envelope field."""
    if not isinstance(doc, Mapping):
        raise HarnessError("capture window must be a JSON object")
    for key in ("captureId", "correlationId", "capturedAt", "topic", "events"):
        if not doc.get(key):
            raise HarnessError(f"capture window is missing required field {key!r}")
    raw_events = doc["events"]
    if not isinstance(raw_events, list) or not raw_events:
        raise HarnessError("capture window 'events' must be a non-empty list")

    events: List[CapturedEvent] = []
    for index, raw in enumerate(raw_events):
        if not isinstance(raw, Mapping):
            raise HarnessError(f"event[{index}] must be an object")
        missing = [f for f in REQUIRED_ENVELOPE_FIELDS if not raw.get(f)]
        if missing:
            raise HarnessError(
                f"event[{index}] is missing required envelope field(s): "
                f"{', '.join(missing)} (fail-closed)"
            )
        for field_name in ("settlementId", "currency"):
            if not raw.get(field_name):
                raise HarnessError(f"event[{index}] is missing {field_name!r}")
        if "amount" not in raw:
            raise HarnessError(f"event[{index}] is missing 'amount'")
        try:
            amount = float(raw["amount"])
        except (TypeError, ValueError) as exc:
            raise HarnessError(f"event[{index}] amount is not numeric: {exc}") from exc
        events.append(
            CapturedEvent(
                event_id=str(raw["eventId"]),
                event_type=str(raw["eventType"]),
                correlation_id=str(raw["correlationId"]),
                causation_id=str(raw["causationId"]),
                timestamp_utc=str(raw["timestampUtc"]),
                idempotency_key=str(raw["idempotencyKey"]),
                settlement_id=str(raw["settlementId"]),
                currency=str(raw["currency"]),
                amount=amount,
                topic=str(raw.get("topic") or doc["topic"]),
            )
        )
    return EventWindow(
        capture_id=str(doc["captureId"]),
        correlation_id=str(doc["correlationId"]),
        captured_at=str(doc["capturedAt"]),
        topic=str(doc["topic"]),
        events=tuple(events),
    )


def load_window(path: str) -> EventWindow:
    """Load a captured window from disk. Read-only; never contacts a broker."""
    with open(path, "r", encoding="utf-8") as fh:
        return parse_window(json.load(fh))


def synthetic_window(correlation_id: str = "corr-g-p1-015-synthetic") -> EventWindow:
    """A deterministic, offline window used by --self-test.

    Carries no real settlement identifiers and moves no value. Exercises the
    full lifecycle plus a redelivered duplicate, which is what an at-least-once
    broker actually produces.
    """
    rows: List[Dict[str, Any]] = []
    previous = "GENESIS"
    for index, (settlement, event_type, amount) in enumerate(
        [
            ("SETL-A", EVENT_SETTLEMENT_DISPATCHED, 1500.00),
            ("SETL-B", EVENT_SETTLEMENT_DISPATCHED, 250.25),
            ("SETL-A", EVENT_SETTLEMENT_ACKNOWLEDGED, 1500.00),
            ("SETL-A", EVENT_SETTLEMENT_ACKNOWLEDGED, 1500.00),  # redelivery
            ("SETL-B", EVENT_SETTLEMENT_ACKNOWLEDGED, 250.25),
            ("SETL-A", EVENT_SETTLEMENT_FINALITY, 1500.00),
        ]
    ):
        status = EVENT_TO_STATUS[event_type]
        key = f"idem-{settlement}-{status}"
        # A redelivery repeats the SAME eventId — that is what dedupe keys on.
        event_id = f"evt-{settlement}-{status}"
        rows.append(
            {
                "eventId": event_id,
                "eventType": event_type,
                "correlationId": correlation_id,
                "causationId": previous,
                "timestampUtc": f"2026-01-01T00:00:{index:02d}+00:00",
                "idempotencyKey": key,
                "settlementId": settlement,
                "currency": "ZAR",
                "amount": amount,
                "topic": "korenet-settlement-errors",
            }
        )
        previous = event_id
    return parse_window(
        {
            "captureId": "synthetic-g-p1-015",
            "correlationId": correlation_id,
            "capturedAt": "2026-01-01T00:00:00+00:00",
            "topic": "korenet-settlement-errors",
            "events": rows,
        }
    )


# ── projection under replay (test double) ────────────────────────────────────


class ApplyOutcome(str, Enum):
    APPLIED = "APPLIED"
    IDEMPOTENT_SUPPRESSED = "IDEMPOTENT_SUPPRESSED"
    CONFLICT_HASH_MISMATCH = "CONFLICT_HASH_MISMATCH"
    CONFLICT_ILLEGAL_TRANSITION = "CONFLICT_ILLEGAL_TRANSITION"
    INVALID = "INVALID"


@dataclass(frozen=True)
class ApplyResult:
    outcome: ApplyOutcome
    event_id: str
    correlation_id: str
    reason_code: str = ""
    detail: str = ""

    @property
    def mutated(self) -> bool:
        return self.outcome is ApplyOutcome.APPLIED

    @property
    def dead_letter(self) -> bool:
        """True when the receiver must dead-letter rather than complete.

        Duplicates are a NORMAL completed outcome; only genuinely
        unprocessable messages dead-letter.
        """
        return self.outcome in (
            ApplyOutcome.INVALID,
            ApplyOutcome.CONFLICT_HASH_MISMATCH,
            ApplyOutcome.CONFLICT_ILLEGAL_TRANSITION,
        )


@dataclass
class _SettlementRecord:
    settlement_id: str
    status: str
    currency: str
    amount: float
    last_event_id: str
    correlation_id: str


class SettlementProjection:
    """Deterministic, idempotent fold of settlement events into terminal state.

    Idempotency contract (mirrors TreasuryReservationService):
      * keyed on ``idempotencyKey``;
        * a repeat with the SAME ``requestHash`` and event type is suppressed;
        * a DIFFERENT ``requestHash`` or event type is a fail-closed conflict
        (``IDEMPOTENCY_HASH_MISMATCH``) — never a silent overwrite.

    The event type additionally binds the key to the lifecycle operation.
    The projection moves no value. It is a read-model only.
    """

    def __init__(self) -> None:
        self._records: Dict[str, _SettlementRecord] = {}
        self._by_key: Dict[str, tuple[str, str]] = {}
        self._effects: List[Dict[str, Any]] = []
        self._counts: Dict[str, int] = {o.value: 0 for o in ApplyOutcome}

    # -- read model ----------------------------------------------------------

    @property
    def effects(self) -> List[Dict[str, Any]]:
        """Append-only log of state mutations. Length is the 'effect count'."""
        return [dict(effect) for effect in self._effects]

    @property
    def counts(self) -> Dict[str, int]:
        return dict(self._counts)

    def terminal_state(self) -> Dict[str, Any]:
        return {
            "settlements": {
                sid: {
                    "settlementId": rec.settlement_id,
                    "status": rec.status,
                    "currency": rec.currency,
                    "amount": round(rec.amount, 2),
                    "lastEventId": rec.last_event_id,
                    "correlationId": rec.correlation_id,
                }
                for sid, rec in sorted(self._records.items())
            },
            "effectCount": len(self._effects),
            "effects": self.effects,
        }

    def fingerprint(self) -> str:
        """SHA-256 over the canonical terminal state. Identical == identical."""
        return sha256_hex(canonical_json(self.terminal_state()))

    # -- fold ----------------------------------------------------------------

    def apply(self, event: CapturedEvent) -> ApplyResult:
        result = self._apply_inner(event)
        self._counts[result.outcome.value] += 1
        return result

    def _apply_inner(self, event: CapturedEvent) -> ApplyResult:
        if not event.idempotency_key:
            return ApplyResult(
                ApplyOutcome.INVALID,
                event.event_id,
                event.correlation_id,
                reason_code="MISSING_IDEMPOTENCY_KEY",
                detail="idempotencyKey is required (fail-closed)",
            )
        status = EVENT_TO_STATUS.get(event.event_type)
        if status is None:
            return ApplyResult(
                ApplyOutcome.INVALID,
                event.event_id,
                event.correlation_id,
                reason_code="UNKNOWN_EVENT_TYPE",
                detail=f"{event.event_type!r} is not a settlement lifecycle event",
            )

        incoming_hash = event.request_hash()
        incoming_request = (incoming_hash, event.event_type)
        known_request = self._by_key.get(event.idempotency_key)
        if known_request is not None:
            if known_request != incoming_request:
                # Same key, different payload. Fail closed — do NOT overwrite.
                return ApplyResult(
                    ApplyOutcome.CONFLICT_HASH_MISMATCH,
                    event.event_id,
                    event.correlation_id,
                    reason_code="IDEMPOTENCY_HASH_MISMATCH",
                    detail=(
                        f"idempotencyKey {event.idempotency_key!r} already applied "
                        "with a different payload or event type"
                    ),
                )
            # Same key, same payload: already applied. No second effect.
            return ApplyResult(
                ApplyOutcome.IDEMPOTENT_SUPPRESSED,
                event.event_id,
                event.correlation_id,
                reason_code="ALREADY_APPLIED",
                detail="duplicate delivery suppressed",
            )

        record = self._records.get(event.settlement_id)
        if record is not None and STATUS_RANK[status] <= STATUS_RANK[record.status]:
            return ApplyResult(
                ApplyOutcome.CONFLICT_ILLEGAL_TRANSITION,
                event.event_id,
                event.correlation_id,
                reason_code="ILLEGAL_TRANSITION",
                detail=(
                    f"{event.settlement_id} is {record.status}; "
                    f"{status} is not a forward transition"
                ),
            )

        # -- the only mutating path -----------------------------------------
        self._by_key[event.idempotency_key] = incoming_request
        self._records[event.settlement_id] = _SettlementRecord(
            settlement_id=event.settlement_id,
            status=status,
            currency=event.currency.upper(),
            amount=event.amount,
            last_event_id=event.event_id,
            correlation_id=event.correlation_id,
        )
        self._effects.append(
            {
                "settlementId": event.settlement_id,
                "status": status,
                "idempotencyKey": event.idempotency_key,
                "requestHash": incoming_hash,
                "eventId": event.event_id,
                "correlationId": event.correlation_id,
            }
        )
        return ApplyResult(
            ApplyOutcome.APPLIED,
            event.event_id,
            event.correlation_id,
            reason_code="APPLIED",
            detail=f"{event.settlement_id} -> {status}",
        )


# ── peek-lock bus (test double) ──────────────────────────────────────────────


class Disposition(str, Enum):
    COMPLETED = "completed"
    ABANDONED = "abandoned"
    DEAD_LETTERED = "deadlettered"


@dataclass
class _Lease:
    lock_token: str
    event: CapturedEvent
    received_at: float
    disposition: Optional[Disposition] = None
    reason: str = ""


class Lease:
    """A peek-lock lease. Exactly one of complete/abandon/deadletter, once."""

    def __init__(self, bus: "PeekLockBus", token: str, event: CapturedEvent) -> None:
        self._bus = bus
        self.lock_token = token
        self.event = event

    @property
    def resolved(self) -> bool:
        return self._bus.disposition_of(self.lock_token) is not None

    def complete(self) -> None:
        self._bus.complete(self.lock_token)

    def abandon(self) -> None:
        self._bus.abandon(self.lock_token)

    def deadletter(self, reason: str) -> None:
        self._bus.deadletter(self.lock_token, reason)


class PeekLockBus:
    """In-process peek-lock broker double.

    Deliberately does NOT auto-resolve an unresolved lease on lock expiry —
    letting the lock lapse is precisely the defect under test, so the harness
    records it rather than papering over it.
    """

    def __init__(
        self,
        events: Iterable[CapturedEvent],
        *,
        lock_duration_seconds: float = DEFAULT_LOCK_DURATION_SECONDS,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self._queue: List[CapturedEvent] = list(events)
        self._lock_duration = lock_duration_seconds
        self._now = 0.0
        self._clock = clock or (lambda: self._now)
        self._leases: Dict[str, _Lease] = {}
        self._dead_letters: List[Dict[str, Any]] = []
        self._delivery_counts: Dict[str, int] = {}
        self._token_seq = 0

    # -- clock ---------------------------------------------------------------

    def advance(self, seconds: float) -> None:
        """Advance the simulated clock (no sleeping, no wall-clock dependency)."""
        self._now += seconds

    # -- broker surface ------------------------------------------------------

    def receive(self) -> Optional[Lease]:
        if not self._queue:
            return None
        event = self._queue.pop(0)
        self._token_seq += 1
        token = f"lock-{self._token_seq:06d}"
        self._leases[token] = _Lease(token, event, self._clock())
        self._delivery_counts[event.event_id] = (
            self._delivery_counts.get(event.event_id, 0) + 1
        )
        return Lease(self, token, event)

    def _resolve(
        self, token: str, disposition: Disposition, reason: str = ""
    ) -> _Lease:
        lease = self._leases.get(token)
        if lease is None:
            raise HarnessError(f"unknown lock token {token!r}")
        if lease.disposition is not None:
            raise HarnessError(
                f"lock token {token!r} already {lease.disposition.value}; "
                "exactly one disposition is permitted"
            )
        lease.disposition = disposition
        lease.reason = reason
        return lease

    def complete(self, token: str) -> None:
        self._resolve(token, Disposition.COMPLETED)

    def abandon(self, token: str) -> None:
        lease = self._resolve(token, Disposition.ABANDONED)
        # Nack -> redelivered. At-least-once, exactly as the real broker.
        self._queue.append(lease.event)

    def deadletter(self, token: str, reason: str) -> None:
        if not reason:
            raise HarnessError("deadletter requires a reason")
        lease = self._resolve(token, Disposition.DEAD_LETTERED, reason)
        self._dead_letters.append({**lease.event.as_dict(), "deadletterReason": reason})

    def disposition_of(self, token: str) -> Optional[Disposition]:
        lease = self._leases.get(token)
        return lease.disposition if lease else None

    # -- discipline assertions ----------------------------------------------

    def leaked_locks(self) -> List[Dict[str, Any]]:
        """Leases whose lock has expired with no disposition — the defect.

        Per AGENTS.md: the consumer MUST call exactly one of complete /
        abandon / deadletter within the lock duration. Letting the lock expire
        is silent error suppression.
        """
        now = self._clock()
        return [
            {
                "lockToken": lease.lock_token,
                "eventId": lease.event.event_id,
                "correlationId": lease.event.correlation_id,
                "heldSeconds": round(now - lease.received_at, 3),
                "lockDurationSeconds": self._lock_duration,
            }
            for lease in self._leases.values()
            if lease.disposition is None
            and (now - lease.received_at) >= self._lock_duration
        ]

    def unresolved_leases(self) -> List[str]:
        """Every lease with no disposition yet, expired or not."""
        return [t for t, l in self._leases.items() if l.disposition is None]

    @property
    def dead_letters(self) -> List[Dict[str, Any]]:
        return [dict(letter) for letter in self._dead_letters]

    def disposition_counts(self) -> Dict[str, int]:
        counts = {d.value: 0 for d in Disposition}
        counts["unresolved"] = 0
        for lease in self._leases.values():
            if lease.disposition is None:
                counts["unresolved"] += 1
            else:
                counts[lease.disposition.value] += 1
        return counts

    def delivery_count(self, event_id: str) -> int:
        return self._delivery_counts.get(event_id, 0)

    @property
    def depth(self) -> int:
        return len(self._queue)


@dataclass
class DriveReport:
    delivered: int
    applied: int
    suppressed: int
    dead_lettered: int
    dispositions: Dict[str, int]
    leaked_locks: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def discipline_ok(self) -> bool:
        return not self.leaked_locks and self.dispositions.get("unresolved", 0) == 0


def drive(
    bus: PeekLockBus,
    projection: SettlementProjection,
    *,
    max_messages: int = 10_000,
    handler: Optional[Callable[[Lease, SettlementProjection], None]] = None,
    advance_per_message: float = 0.0,
) -> DriveReport:
    """Drive a consumer over the bus.

    The default handler observes the documented discipline: apply the event,
    complete on a processable outcome (including duplicates — a duplicate is a
    normal completed outcome), dead-letter with a reason on an unprocessable
    one. A custom ``handler`` may be injected to model a defective consumer;
    ``drive`` deliberately never resolves a lease on the handler's behalf.
    """
    delivered = applied = suppressed = dead_lettered = 0
    while delivered < max_messages:
        lease = bus.receive()
        if lease is None:
            break
        delivered += 1
        if advance_per_message:
            bus.advance(advance_per_message)
        if handler is not None:
            handler(lease, projection)
            continue
        result = projection.apply(lease.event)
        if result.dead_letter:
            lease.deadletter(f"{result.reason_code}: {result.detail}")
            dead_lettered += 1
        else:
            lease.complete()
            if result.outcome is ApplyOutcome.APPLIED:
                applied += 1
            else:
                suppressed += 1
    return DriveReport(
        delivered=delivered,
        applied=applied,
        suppressed=suppressed,
        dead_lettered=dead_lettered,
        dispositions=bus.disposition_counts(),
        leaked_locks=bus.leaked_locks(),
    )


# ── replay ───────────────────────────────────────────────────────────────────


def duplicate_every_event(events: Sequence[CapturedEvent]) -> List[CapturedEvent]:
    """At-least-once delivery: every event delivered twice, order preserved."""
    doubled: List[CapturedEvent] = []
    for event in events:
        doubled.append(event)
        doubled.append(event)
    return doubled


@dataclass
class ReplayResult:
    capture_id: str
    correlation_id: str
    window_fingerprint: str
    baseline_fingerprint: str
    fresh_replay_fingerprint: str
    redelivery_fingerprint: str
    duplicated_fingerprint: str
    baseline_effect_count: int
    redelivery_effect_count: int
    duplicated_effect_count: int
    baseline: DriveReport
    redelivery: DriveReport
    duplicated: DriveReport
    findings: List[str] = field(default_factory=list)

    @property
    def deterministic(self) -> bool:
        return self.fresh_replay_fingerprint == self.baseline_fingerprint

    @property
    def idempotent(self) -> bool:
        return (
            self.redelivery_fingerprint == self.baseline_fingerprint
            and self.redelivery_effect_count == self.baseline_effect_count
        )

    @property
    def converges_under_duplication(self) -> bool:
        return (
            self.duplicated_fingerprint == self.baseline_fingerprint
            and self.duplicated_effect_count == self.baseline_effect_count
        )

    @property
    def discipline_ok(self) -> bool:
        return (
            self.baseline.discipline_ok
            and self.redelivery.discipline_ok
            and self.duplicated.discipline_ok
        )

    @property
    def ok(self) -> bool:
        return (
            self.deterministic
            and self.idempotent
            and self.converges_under_duplication
            and self.discipline_ok
        )

    def as_dict(self) -> Dict[str, Any]:
        return {
            "captureId": self.capture_id,
            "correlationId": self.correlation_id,
            "windowFingerprint": self.window_fingerprint,
            "fingerprints": {
                "baseline": self.baseline_fingerprint,
                "freshReplay": self.fresh_replay_fingerprint,
                "redelivery": self.redelivery_fingerprint,
                "duplicated": self.duplicated_fingerprint,
            },
            "effectCounts": {
                "baseline": self.baseline_effect_count,
                "redelivery": self.redelivery_effect_count,
                "duplicated": self.duplicated_effect_count,
            },
            "dispositions": {
                "baseline": self.baseline.dispositions,
                "redelivery": self.redelivery.dispositions,
                "duplicated": self.duplicated.dispositions,
            },
            "leakedLocks": {
                "baseline": self.baseline.leaked_locks,
                "redelivery": self.redelivery.leaked_locks,
                "duplicated": self.duplicated.leaked_locks,
            },
            "checks": {
                "deterministicRecovery": "GREEN" if self.deterministic else "RED",
                "duplicateDeliveryNoSecondEffect": (
                    "GREEN" if self.idempotent else "RED"
                ),
                "convergesUnderDuplication": (
                    "GREEN" if self.converges_under_duplication else "RED"
                ),
                "peekLockDiscipline": "GREEN" if self.discipline_ok else "RED",
            },
            "findings": self.findings,
            "ok": self.ok,
        }


def replay_window(window: EventWindow) -> ReplayResult:
    """Replay a captured window four ways and compare terminal state.

    1. baseline    — fold the window once on a fresh projection.
    2. freshReplay — fold the same window on a second fresh projection.
                     Proves determinism (same input -> same output).
    3. redelivery  — fold the window AGAIN over the baseline projection.
                     Proves idempotency (no second effect).
    4. duplicated  — fold an at-least-once stream (every event twice) on a
                     fresh projection. Proves convergence, not merely
                     not-crashing.
    """
    baseline_projection = SettlementProjection()
    baseline_bus = PeekLockBus(window.events)
    baseline_report = drive(baseline_bus, baseline_projection)
    baseline_fp = baseline_projection.fingerprint()
    baseline_effects = len(baseline_projection.effects)

    fresh_projection = SettlementProjection()
    fresh_report = drive(PeekLockBus(window.events), fresh_projection)

    redelivery_bus = PeekLockBus(window.events)
    redelivery_report = drive(redelivery_bus, baseline_projection)

    duplicated_projection = SettlementProjection()
    duplicated_bus = PeekLockBus(duplicate_every_event(window.events))
    duplicated_report = drive(duplicated_bus, duplicated_projection)

    findings: List[str] = []
    if fresh_projection.fingerprint() != baseline_fp:
        findings.append("replay of the same window produced a different terminal state")
    if baseline_projection.fingerprint() != baseline_fp:
        findings.append("redelivery mutated the terminal state")
    if len(baseline_projection.effects) != baseline_effects:
        findings.append("redelivery produced a second effect")
    if duplicated_projection.fingerprint() != baseline_fp:
        findings.append("duplicated delivery did not converge to the baseline state")
    for label, report in (
        ("baseline", baseline_report),
        ("redelivery", redelivery_report),
        ("duplicated", duplicated_report),
    ):
        if not report.discipline_ok:
            findings.append(
                f"{label} pass violated peek-lock discipline: "
                f"{len(report.leaked_locks)} leaked lock(s), "
                f"{report.dispositions.get('unresolved', 0)} unresolved lease(s)"
            )
    # fresh_report is only consulted for discipline; its counts mirror baseline.
    if not fresh_report.discipline_ok:
        findings.append("freshReplay pass violated peek-lock discipline")

    return ReplayResult(
        capture_id=window.capture_id,
        correlation_id=window.correlation_id,
        window_fingerprint=window.fingerprint(),
        baseline_fingerprint=baseline_fp,
        fresh_replay_fingerprint=fresh_projection.fingerprint(),
        redelivery_fingerprint=baseline_projection.fingerprint(),
        duplicated_fingerprint=duplicated_projection.fingerprint(),
        baseline_effect_count=baseline_effects,
        redelivery_effect_count=len(baseline_projection.effects),
        duplicated_effect_count=len(duplicated_projection.effects),
        baseline=baseline_report,
        redelivery=redelivery_report,
        duplicated=duplicated_report,
        findings=findings,
    )


# ── evidence ─────────────────────────────────────────────────────────────────


def build_evidence(
    results: Sequence[ReplayResult], *, correlation_id: str, source: str
) -> Dict[str, Any]:
    checks = {
        "replayReproducesIdenticalTerminalState": (
            "GREEN" if results and all(r.deterministic for r in results) else "RED"
        ),
        "duplicateDeliveryProducesNoSecondEffect": (
            "GREEN" if results and all(r.idempotent for r in results) else "RED"
        ),
        "convergesUnderAtLeastOnceDelivery": (
            "GREEN"
            if results and all(r.converges_under_duplication for r in results)
            else "RED"
        ),
        "peekLockDisciplineHeld": (
            "GREEN" if results and all(r.discipline_ok for r in results) else "RED"
        ),
    }
    return {
        "tool": TOOL,
        "gapId": GAP_ID,
        "mode": MODE,
        "mutates": MUTATES,
        "touchesLiveBus": TOUCHES_LIVE_BUS,
        "movesMoney": False,
        "severity": "INFO" if all(v == "GREEN" for v in checks.values()) else "HIGH",
        "correlationId": correlation_id,
        "source": source,
        "capturedAt": _utc_now(),
        "windows": [r.as_dict() for r in results],
        "checks": checks,
        "summary": {
            "windows": len(results),
            "green": sum(1 for r in results if r.ok),
            "red": sum(1 for r in results if not r.ok),
            "findings": [f for r in results for f in r.findings],
        },
    }


def evidence_exit_code(evidence: Mapping[str, Any]) -> int:
    """0 when every check is GREEN; 2 otherwise (fail-closed)."""
    checks = evidence.get("checks") or {}
    if not checks:
        return 2
    return 0 if all(v == "GREEN" for v in checks.values()) else 2


# ── CLI ──────────────────────────────────────────────────────────────────────


def run(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Settlement event replay + idempotency harness (G-P1-015). "
            "READ-ONLY; replays captured windows against test doubles only."
        )
    )
    ap.add_argument(
        "--window",
        action="append",
        default=[],
        metavar="PATH",
        help="captured event window JSON (repeatable)",
    )
    ap.add_argument(
        "--self-test",
        action="store_true",
        help="replay the built-in synthetic window (no capture file needed)",
    )
    ap.add_argument("--json", dest="json_out", default=None, help="write evidence JSON")
    ap.add_argument("--correlation-id", default=None)
    args = ap.parse_args(argv)

    correlation_id = (
        args.correlation_id
        or os.environ.get("KORENET_CORRELATION_ID")
        or f"corr-{uuid.uuid4()}"
    )

    try:
        windows: List[EventWindow] = [load_window(p) for p in args.window]
        if args.self_test:
            windows.append(synthetic_window(correlation_id))
        if not windows:
            raise HarnessError(
                "no event window supplied — pass --window PATH or --self-test "
                "(fail-closed: an empty run is not a pass)"
            )
        results = [replay_window(w) for w in windows]
        evidence = build_evidence(results, correlation_id=correlation_id, source=TOOL)
    except Exception as exc:  # noqa: BLE001 — fail-closed, never a silent pass
        evidence = {
            "tool": TOOL,
            "gapId": GAP_ID,
            "mode": MODE,
            "mutates": MUTATES,
            "touchesLiveBus": TOUCHES_LIVE_BUS,
            "movesMoney": False,
            "severity": "HIGH",
            "correlationId": correlation_id,
            "source": TOOL,
            "capturedAt": _utc_now(),
            "windows": [],
            "checks": {},
            "error": f"{type(exc).__name__}: {exc}",
            "summary": {"windows": 0, "green": 0, "red": 0, "findings": [str(exc)]},
        }

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(evidence, fh, indent=2)

    print("=" * 72)
    print("SETTLEMENT REPLAY + IDEMPOTENCY HARNESS  ·  READ-ONLY · TEST DOUBLES ONLY")
    print(f"{GAP_ID}  ·  correlationId={evidence['correlationId']}")
    print("=" * 72)
    if evidence.get("error"):
        print(f"  ERROR  {evidence['error']}")
    for window in evidence["windows"]:
        print(f"window {window['captureId']}  ({window['correlationId']})")
        print(f"  windowFingerprint  {window['windowFingerprint']}")
        for name, value in window["fingerprints"].items():
            mark = "==" if value == window["fingerprints"]["baseline"] else "!="
            print(f"  {mark} {name:<12} {value}")
        print(f"  effectCounts       {window['effectCounts']}")
        print(f"  dispositions       {window['dispositions']['baseline']}")
        for finding in window["findings"]:
            print(f"  FINDING            {finding}")
    print("-" * 72)
    for name, value in evidence["checks"].items():
        print(f"  {value:<6} {name}")
    print("-" * 72)
    print("This tool arms nothing, mutates nothing, and moves no value.")

    code = evidence_exit_code(evidence)
    print(f"exit={code} ({'GREEN' if code == 0 else 'RED — fail-closed'})")
    return code


def main() -> int:
    return run()


if __name__ == "__main__":
    sys.exit(main())
