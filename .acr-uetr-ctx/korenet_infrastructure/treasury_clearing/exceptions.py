"""Enhancement #14 — Exception Workbench for Treasury & Settlement Ops.

A single operator surface over everything that needs human/again-attention in the
clearing core: HELD/REJECTED clearing instructions, HELD/FAILED settlement-queue
entries, and (optionally) reconciliation breaks. Provides *controlled*
interventions — retry, release, reject, resolve — each of which goes back through
the governed orchestrator / queue paths, so an operator can never bypass policy,
funding or the no-bypass gate from the workbench.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .clearing import ClearingControlOrchestrator, ClearingState
from .errors import TreasuryClearingError
from .queue import QueueStatus, SettlementQueueEngine
from .telemetry import TelemetryEmitter


class WorkbenchError(TreasuryClearingError):
    code = "EXCEPTION_WORKBENCH_ERROR"
    category = "settlement"


@dataclass
class ExceptionItem:
    exception_id: str          # clearing_id (stable key)
    source: str                # "CLEARING" | "QUEUE"
    kind: str                  # HELD | REJECTED | FAILED
    reason: str
    uetr: str
    correlation_id: str
    amount_minor: int
    currency: str
    resolved: bool = False
    resolution_note: str = ""
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "exception_id": self.exception_id,
            "source": self.source,
            "kind": self.kind,
            "reason": self.reason,
            "uetr": self.uetr,
            "correlation_id": self.correlation_id,
            "amount_minor": self.amount_minor,
            "currency": self.currency,
            "resolved": self.resolved,
            "resolution_note": self.resolution_note,
            "detected_at": self.detected_at,
        }


class ExceptionWorkbench:
    def __init__(
        self,
        orchestrator: ClearingControlOrchestrator,
        settlement_queue: SettlementQueueEngine,
        telemetry: TelemetryEmitter,
    ) -> None:
        self._orchestrator = orchestrator
        self._queue = settlement_queue
        self._telemetry = telemetry
        self._lock = threading.RLock()
        self._resolutions: Dict[str, str] = {}  # clearing_id -> note

    # ── discovery ───────────────────────────────────────────────────────
    def list_open(self, *, include_resolved: bool = False) -> List[ExceptionItem]:
        items: Dict[str, ExceptionItem] = {}
        # Clearing-side exceptions.
        for inst in self._orchestrator.list_instructions():
            if inst.state in (ClearingState.HELD, ClearingState.REJECTED):
                items[inst.clearing_id] = ExceptionItem(
                    exception_id=inst.clearing_id, source="CLEARING",
                    kind=inst.state.value,
                    reason=inst.reject_reason or (inst.history[-1]["note"] if inst.history else ""),
                    uetr=inst.uetr, correlation_id=inst.correlation_id,
                    amount_minor=inst.amount.minor, currency=inst.amount.currency,
                )
        # Queue-side exceptions (may overlay the same clearing_id — queue reason wins).
        snapshot = self._queue.snapshot()
        for entry in snapshot["entries"]:
            if entry["status"] in (QueueStatus.HELD.value, QueueStatus.FAILED.value):
                cid = entry["clearing_id"]
                items[cid] = ExceptionItem(
                    exception_id=cid, source="QUEUE", kind=entry["status"],
                    reason=entry["reason"], uetr="", correlation_id="",
                    amount_minor=entry["amount_minor"], currency=entry["currency"],
                )
        with self._lock:
            for cid, item in items.items():
                if cid in self._resolutions:
                    item.resolved = True
                    item.resolution_note = self._resolutions[cid]
        result = list(items.values())
        if not include_resolved:
            result = [i for i in result if not i.resolved]
        return sorted(result, key=lambda i: i.detected_at)

    def get(self, clearing_id: str) -> Optional[ExceptionItem]:
        for item in self.list_open(include_resolved=True):
            if item.exception_id == clearing_id:
                return item
        return None

    def summary(self) -> dict:
        items = self.list_open(include_resolved=True)
        by_kind: Dict[str, int] = {}
        for i in items:
            if not i.resolved:
                by_kind[i.kind] = by_kind.get(i.kind, 0) + 1
        return {"open": sum(1 for i in items if not i.resolved),
                "resolved": sum(1 for i in items if i.resolved),
                "by_kind": by_kind}

    # ── interventions (all governed) ────────────────────────────────────
    def retry(self, clearing_id: str) -> dict:
        """Re-drive a stuck item through the correct governed path.

        * clearing HELD (funding shortfall) -> re-run funding clear; if funded it
          becomes CLEARED and, if queued, is released when its rail is open.
        * queue HELD/FAILED (rail closed / transient) -> re-attempt release.
        """
        inst = self._orchestrator.get(clearing_id)
        outcome: dict = {"clearing_id": clearing_id, "actions": []}
        if inst.state is ClearingState.HELD:
            self._orchestrator.clear(clearing_id)  # raises if still short-funded
            outcome["actions"].append("re-cleared")
        # If it is (now) CLEARED and queued, attempt a governed release.
        entry = None
        for e in self._queue.snapshot()["entries"]:
            if e["clearing_id"] == clearing_id:
                entry = e
                break
        if entry is not None:
            released = self._queue.release(clearing_id)
            outcome["actions"].append(f"release->{released.status.value}")
            outcome["queue_status"] = released.status.value
        outcome["state"] = self._orchestrator.get(clearing_id).state.value
        self._telemetry.emit(
            "exception.retried", correlation_id=inst.correlation_id, payload=outcome
        )
        return outcome

    def reject(self, clearing_id: str, reason: str) -> dict:
        inst = self._orchestrator.reject(clearing_id, reason)
        self._telemetry.emit(
            "exception.rejected", correlation_id=inst.correlation_id, severity="MEDIUM",
            payload={"clearing_id": clearing_id, "reason": reason},
        )
        return {"clearing_id": clearing_id, "state": inst.state.value, "reason": reason}

    def resolve(self, clearing_id: str, note: str) -> dict:
        if not note:
            raise WorkbenchError("resolution requires a note")
        with self._lock:
            self._resolutions[clearing_id] = note
        self._telemetry.emit(
            "exception.resolved", correlation_id="workbench",
            payload={"clearing_id": clearing_id, "note": note},
        )
        return {"clearing_id": clearing_id, "resolved": True, "note": note}
