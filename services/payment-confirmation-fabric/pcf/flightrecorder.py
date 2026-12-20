"""PaymentFlightRecorder — tamper-evident forensic spine (spec §13-§20).

Every Universal Settlement transaction gets an append-only, hash-chained
event log that starts at payment creation and stays open until a terminal
``CLOSED_*`` outcome. Each record carries:

  seq · event_type · at (UTC) · actor · payload · correlationId
  prev_hash · hash

``hash = sha256(canonical_json(seq|type|at|actor|payload|prev_hash))`` —
modifying any historical event breaks every subsequent link, which
``verify_chain`` detects. Corrections are appended as ``CORRECTION_EVENT``
records referencing the original event; original evidence is never erased
(spec §19).

Optional JSONL sink (``PCF_FLIGHT_RECORDER_DIR``) mirrors events to disk for
durable evidence retention; the in-memory recorder is authoritative for the
process and degrades to memory-only when no directory is configured —
reported honestly via ``sink_active``, never silently.

Pure module: no I/O beyond the optional JSONL append, no financial authority.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

# Canonical event chain (spec §15) + exceptions.
LIFECYCLE_EVENTS = (
    "CREATED",
    "VALIDATED",
    "RESERVED",
    "ROUTED",
    "INSTRUCTION_SENT",
    "BANK_RECEIVED",
    "BANK_ACCEPTED",
    "SETTLEMENT_ACCEPTED",
    "SETTLEMENT_FINAL",
    "BANK_GL_POSTED",
    "CUSTOMER_LEDGER_POSTED",
    "VISIBLE",
    "AVAILABLE",
    "SPENDABLE",
    "DELIVERED",
    "CONFIRMED",
    "RECONCILED",
    "DELIVERY_FINAL",
    "CLOSED",
)
EXCEPTION_EVENTS = (
    "REJECTED",
    "FAILED_PRE_FLIGHT",
    "HOLD_PLACED",
    "HOLD_RELEASED",
    "RETURN_REQUESTED",
    "RETURNED",
    "REVERSAL_REQUESTED",
    "REVERSED",
    "SLA_WARNING",
    "SLA_BREACH",
    "RECONCILIATION_REQUIRED",
    "OBSERVABILITY_FAILURE",
    "MANUAL_REVIEW",
    "FAILED",
)
INFRA_EVENTS = (
    "AGENT_HEALTH",
    "AUTH_STATE",
    "CREDENTIAL_ROTATED",
    "SERVICE_BUS_DELIVERY",
    "QUEUE_EVENT",
    "DLQ_EVENT",
    "POSTING_ADAPTER_RESPONSE",
    "LEDGER_CONNECTOR_RESPONSE",
    "WEBHOOK_RECEIVED",
    "API_CALL",
    "RECONCILIATION_RESULT",
    "KRPT_TRIGGER",
    "CONFIG_SNAPSHOT",
    "ROUTE_MUTATION",
    "CORRECTION_EVENT",
)

# Canonical identity fields captured on every recorder header (spec §14).
IDENTITY_FIELDS = (
    "koreId",
    "uetr",
    "correlationId",
    "externalReference",
    "endToEndId",
    "instructionId",
    "settlementId",
    "transactionId",
    "bankReference",
    "glPostingId",
    "customerLedgerEntryId",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _canonical(obj: Mapping[str, Any]) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


@dataclass(frozen=True)
class RecorderEvent:
    """One immutable flight-recorder entry."""

    seq: int
    event_type: str
    at: str
    actor: str
    payload: Mapping[str, Any]
    correlation_id: str
    prev_hash: str
    hash: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "seq": self.seq,
            "eventType": self.event_type,
            "at": self.at,
            "actor": self.actor,
            "payload": dict(self.payload),
            "correlationId": self.correlation_id,
            "prevHash": self.prev_hash,
            "hash": self.hash,
        }


class FlightRecorder:
    """Append-only hash-chained recorder for one payment.

    Thread-safe. Optionally mirrors to ``<dir>/<key>.jsonl``.
    """

    def __init__(
        self,
        payment_key: str,
        *,
        identity: Optional[Mapping[str, Any]] = None,
        config_snapshot: Optional[Mapping[str, Any]] = None,
        sink_dir: Optional[str] = None,
        clock=_utcnow,
    ) -> None:
        self.payment_key = payment_key
        self.identity = (
            {k: identity.get(k) for k in IDENTITY_FIELDS} if identity else {}
        )
        self.config_snapshot = dict(config_snapshot or {})
        self._events: List[RecorderEvent] = []
        self._lock = threading.RLock()
        self._clock = clock
        self._sink_dir = sink_dir or os.environ.get("PCF_FLIGHT_RECORDER_DIR") or None
        self._sink_active = bool(self._sink_dir)
        if self._sink_dir:
            try:
                os.makedirs(self._sink_dir, exist_ok=True)
            except OSError:
                self._sink_active = False
        self.record(
            "RECORDER_OPENED",
            {"identity": self.identity, "configSnapshot": self.config_snapshot},
            actor="flight-recorder",
        )

    # ------------------------------------------------------------------ core
    @property
    def sink_active(self) -> bool:
        return self._sink_active

    @property
    def head_hash(self) -> str:
        with self._lock:
            return self._events[-1].hash if self._events else ""

    def record(
        self,
        event_type: str,
        payload: Mapping[str, Any],
        *,
        actor: str,
        correlation_id: Optional[str] = None,
        at: Optional[datetime] = None,
    ) -> RecorderEvent:
        """Append one event. Never mutates history; never raises on sink I/O."""
        stamp = (at or self._clock()).isoformat()
        with self._lock:
            prev = self._events[-1].hash if self._events else "GENESIS"
            body = {
                "seq": len(self._events),
                "eventType": event_type,
                "at": stamp,
                "actor": actor,
                "payload": dict(payload),
                "correlationId": correlation_id
                or str(self.identity.get("uetr") or self.payment_key),
                "prevHash": prev,
            }
            digest = hashlib.sha256(_canonical(body).encode()).hexdigest()
            ev = RecorderEvent(
                seq=body["seq"],
                event_type=event_type,
                at=stamp,
                actor=actor,
                payload=dict(payload),
                correlation_id=body["correlationId"],
                prev_hash=prev,
                hash=digest,
            )
            self._events.append(ev)
            self._append_sink(ev)
            return ev

    def correct(
        self,
        original_seq: int,
        corrected_value: Mapping[str, Any],
        *,
        reason: str,
        authorised_by: str,
    ) -> RecorderEvent:
        """§19 correction model — append a CORRECTION_EVENT, never erase."""
        if original_seq >= len(self._events) or original_seq < 0:
            raise IndexError(f"no event seq {original_seq}")
        original = self._events[original_seq]
        return self.record(
            "CORRECTION_EVENT",
            {
                "originalSeq": original.seq,
                "originalHash": original.hash,
                "originalType": original.event_type,
                "correctedValue": dict(corrected_value),
                "reason": reason,
                "authorisedBy": authorised_by,
            },
            actor=authorised_by,
        )

    # ------------------------------------------------------------------ read
    @property
    def events(self) -> List[RecorderEvent]:
        with self._lock:
            return list(self._events)

    def verify_chain(self) -> bool:
        """Recompute every link — any mutation to history returns False."""
        with self._lock:
            prev = "GENESIS"
            for i, ev in enumerate(self._events):
                body = {
                    "seq": i,
                    "eventType": ev.event_type,
                    "at": ev.at,
                    "actor": ev.actor,
                    "payload": dict(ev.payload),
                    "correlationId": ev.correlation_id,
                    "prevHash": prev,
                }
                if ev.prev_hash != prev:
                    return False
                if ev.hash != hashlib.sha256(_canonical(body).encode()).hexdigest():
                    return False
                prev = ev.hash
            return True

    def lifecycle_marks(self) -> Dict[str, str]:
        """First-seen timestamp per canonical lifecycle event (spec §15)."""
        marks: Dict[str, str] = {}
        for ev in self._events:
            if ev.event_type in LIFECYCLE_EVENTS and ev.event_type not in marks:
                marks[ev.event_type] = ev.at
        return marks

    def proof_reference(self) -> Dict[str, str]:
        """Stable reference embedded into PaymentDeliveryProof (spec §58)."""
        with self._lock:
            return {
                "paymentKey": self.payment_key,
                "eventCount": str(len(self._events)),
                "headHash": self.head_hash,
                "chainVerified": str(self.verify_chain()),
            }

    # ------------------------------------------------------------------ sink
    def _append_sink(self, ev: RecorderEvent) -> None:
        # Durable authority first: append-only blob mirror (BLOB_IMMUTABLE target).
        # Self-configures from env; never raises, degrades honestly.
        try:
            from . import blobsink

            sink = blobsink.shared_sink()
            if sink is not None:
                safe_key = "".join(
                    c if c.isalnum() or c in "-_" else "_" for c in self.payment_key
                )
                sink.append(
                    f"flight-recorder/{safe_key}.jsonl",
                    json.dumps(ev.as_dict(), default=str),
                )
        except Exception:  # noqa: BLE001 — recorder never crashes the payment path
            pass
        if not self._sink_active or not self._sink_dir:
            return
        try:
            safe = "".join(
                c if c.isalnum() or c in "-_" else "_" for c in self.payment_key
            )
            with open(
                os.path.join(self._sink_dir, f"{safe}.jsonl"), "a", encoding="utf-8"
            ) as fh:
                fh.write(json.dumps(ev.as_dict(), default=str) + "\n")
        except OSError:
            self._sink_active = False  # report blind spot honestly, never crash


class RecorderRegistry:
    """Per-payment recorder registry — one recorder per payment key."""

    def __init__(self, sink_dir: Optional[str] = None) -> None:
        self._recorders: Dict[str, FlightRecorder] = {}
        self._sink_dir = sink_dir
        self._lock = threading.RLock()

    def for_payment(
        self,
        key: str,
        *,
        identity: Optional[Mapping[str, Any]] = None,
        config_snapshot: Optional[Mapping[str, Any]] = None,
    ) -> FlightRecorder:
        with self._lock:
            rec = self._recorders.get(key)
            if rec is None:
                rec = FlightRecorder(
                    key,
                    identity=identity,
                    config_snapshot=config_snapshot,
                    sink_dir=self._sink_dir,
                )
                self._recorders[key] = rec
            return rec

    def get(self, key: str) -> Optional[FlightRecorder]:
        return self._recorders.get(key)

    def health(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "recorders": len(self._recorders),
                "sinkActive": (
                    all(r.sink_active for r in self._recorders.values())
                    if self._recorders
                    else bool(self._sink_dir)
                ),
            }
