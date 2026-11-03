"""Enhancement #9 — Settlement Queue, Prioritization & Release Engine.

Holds CLEARED clearing instructions in a governed queue and releases them in
priority order, only when their rail's operating window is open (#22) and only
through the no-bypass settle path (#25). The queue never settles an instruction
itself — it calls the Clearing Control Orchestrator, which enforces that the
instruction is in ``CLEARED`` state, so prioritization can never become a bypass.

Priority: urgency rank, then larger amounts first, then FIFO arrival order.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from .calendar import OperatingCalendarService, utcnow
from .clearing import ClearingControlOrchestrator, ClearingState
from .errors import TreasuryClearingError
from .money import Money
from .queue_store import InMemoryQueueStore
from .routing import Urgency
from .telemetry import TelemetryEmitter


class QueueStatus(str, Enum):
    QUEUED = "QUEUED"
    RELEASED = "RELEASED"
    HELD = "HELD"
    FAILED = "FAILED"


_URGENCY_RANK = {
    Urgency.INSTANT: 0,
    Urgency.HIGH: 1,
    Urgency.NORMAL: 2,
    Urgency.LOW: 3,
}


class QueueError(TreasuryClearingError):
    code = "SETTLEMENT_QUEUE_ERROR"
    category = "settlement"


@dataclass
class QueueEntry:
    clearing_id: str
    rail: str
    urgency: Urgency
    amount_minor: int
    currency: str
    seq: int = 0
    status: QueueStatus = QueueStatus.QUEUED
    reason: str = ""
    enqueued_at: str = field(default_factory=lambda: utcnow().isoformat())
    released_at: str = ""

    @property
    def priority_key(self):
        # lower tuple sorts first: urgency rank, then larger amount, then FIFO seq
        return (_URGENCY_RANK.get(self.urgency, 2), -self.amount_minor, self.seq)

    def to_dict(self) -> dict:
        return {
            "clearing_id": self.clearing_id,
            "rail": self.rail,
            "urgency": self.urgency.value,
            "amount_minor": self.amount_minor,
            "currency": self.currency,
            "seq": self.seq,
            "status": self.status.value,
            "reason": self.reason,
            "enqueued_at": self.enqueued_at,
            "released_at": self.released_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "QueueEntry":
        return cls(
            clearing_id=data["clearing_id"],
            rail=data["rail"],
            urgency=Urgency(data["urgency"]),
            amount_minor=int(data["amount_minor"]),
            currency=data["currency"],
            seq=int(data["seq"]),
            status=QueueStatus(data["status"]),
            reason=data.get("reason", ""),
            enqueued_at=data["enqueued_at"],
            released_at=data.get("released_at", ""),
        )


class SettlementQueueEngine:
    def __init__(
        self,
        orchestrator: ClearingControlOrchestrator,
        calendar: OperatingCalendarService,
        telemetry: TelemetryEmitter,
        store=None,
    ) -> None:
        self._orchestrator = orchestrator
        self._calendar = calendar
        self._telemetry = telemetry
        self._store = store if store is not None else InMemoryQueueStore()

    # ── enqueue ─────────────────────────────────────────────────────────
    def enqueue(self, clearing_id: str, *, rail: str, urgency: Urgency = Urgency.NORMAL) -> QueueEntry:
        inst = self._orchestrator.get(clearing_id)
        if inst.state not in (ClearingState.CLEARED, ClearingState.VALIDATED, ClearingState.RECEIVED):
            raise QueueError(
                f"cannot queue clearing {clearing_id} in state {inst.state.value}; "
                f"queue holds pre-settlement instructions only"
            )
        existing = self._store.get(clearing_id)
        if existing is not None and existing.status == QueueStatus.QUEUED:
            return existing
        entry = QueueEntry(
            clearing_id=clearing_id,
            rail=rail,
            urgency=urgency,
            amount_minor=inst.amount.minor,
            currency=inst.amount.currency,
        )
        entry = self._store.add(entry)
        self._telemetry.emit(
            "settlement.queued", correlation_id=inst.correlation_id,
            payload=entry.to_dict(),
        )
        return entry

    # ── release ─────────────────────────────────────────────────────────
    def _attempt_release(self, entry: QueueEntry, now: Optional[datetime]) -> Optional[Exception]:
        """Mutate ``entry`` to its post-release status; return an exception to raise
        (settle/post failed) or ``None``. Never raises inline, so the caller's row
        lock persists the FAILED status before the error propagates."""
        inst = self._orchestrator.get(entry.clearing_id)
        window = self._calendar.try_get(entry.rail)
        if window is not None and not window.is_open(now):
            entry.status = QueueStatus.HELD
            entry.reason = f"rail '{entry.rail}' closed"
            self._telemetry.emit(
                "settlement.release_held", correlation_id=inst.correlation_id,
                severity="MEDIUM", payload=entry.to_dict(),
            )
            return None
        if inst.state is not ClearingState.CLEARED:
            entry.status = QueueStatus.HELD
            entry.reason = f"instruction not CLEARED (state={inst.state.value})"
            return None
        try:
            # No-bypass settle + post are enforced by the orchestrator.
            self._orchestrator.settle(entry.clearing_id)
            self._orchestrator.post(entry.clearing_id)
        except Exception as exc:  # fail closed + route
            entry.status = QueueStatus.FAILED
            entry.reason = str(exc)
            self._telemetry.emit_error(
                "settlement.release_failed", correlation_id=inst.correlation_id,
                code=getattr(exc, "code", "RELEASE_FAILED"), message=str(exc),
                category=getattr(exc, "category", "settlement"), payload=entry.to_dict(),
            )
            return exc
        entry.status = QueueStatus.RELEASED
        entry.released_at = utcnow().isoformat()
        self._telemetry.emit(
            "settlement.released", correlation_id=inst.correlation_id,
            payload=entry.to_dict(),
        )
        return None

    def release(self, clearing_id: str, *, now: Optional[datetime] = None) -> QueueEntry:
        error: Optional[Exception] = None
        released_entry: Optional[QueueEntry] = None
        with self._store.lock(clearing_id) as entry:
            if entry is None:
                raise QueueError(f"clearing {clearing_id} is not queued")
            error = self._attempt_release(entry, now)
            released_entry = entry
        if error is not None:
            raise error
        return released_entry

    def release_ready(self, *, now: Optional[datetime] = None, limit: Optional[int] = None) -> List[QueueEntry]:
        """Release all releasable entries in strict priority order."""
        pending = [e for e in self._store.list() if e.status in (QueueStatus.QUEUED, QueueStatus.HELD)]
        pending.sort(key=lambda e: e.priority_key)
        released: List[QueueEntry] = []
        for entry in pending:
            if limit is not None and len(released) >= limit:
                break
            result = self.release(entry.clearing_id, now=now)
            if result.status is QueueStatus.RELEASED:
                released.append(result)
        return released

    # ── views ───────────────────────────────────────────────────────────
    def hold(self, clearing_id: str, reason: str) -> QueueEntry:
        with self._store.lock(clearing_id) as entry:
            if entry is None:
                raise QueueError(f"clearing {clearing_id} is not queued")
            entry.status = QueueStatus.HELD
            entry.reason = reason
            return entry

    def snapshot(self) -> dict:
        entries = [e.to_dict() for e in sorted(self._store.list(), key=lambda e: e.priority_key)]
        by_status: Dict[str, int] = {}
        for e in entries:
            by_status[e["status"]] = by_status.get(e["status"], 0) + 1
        return {"entries": entries, "by_status": by_status, "depth": len(entries)}

    def list_by_status(self, status: QueueStatus) -> List[QueueEntry]:
        return sorted(
            (e for e in self._store.list() if e.status is status),
            key=lambda e: e.priority_key,
        )
