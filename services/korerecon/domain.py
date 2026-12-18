"""KoreRecon domain — event-sourced reconciliation & break management, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``MatchProfile`` — a reusable reconciliation configuration (currency +
    absolute tolerance). Lifecycle ACTIVE -> RETIRED.

  * ``Reconciliation`` — a reconciliation run. Lifecycle DRAFT -> COMPLETED.
    Internal and external records are added while DRAFT; ``run`` executes the
    real matching engine and freezes the matched set + breaks + summary. A run
    with zero breaks is ``reconciled``.

  * ``Break`` — a single reconciliation break's lifecycle: OPEN -> INVESTIGATING
    -> ADJUSTMENT_PROPOSED (gated) -> RESOLVED, with WRITTEN_OFF reachable. Any
    corrective posting is NEVER executed here — a break reaches
    ADJUSTMENT_PROPOSED and STOPS; the adjustment is a gated runbook.

Money is exact ``Money``; matching is deterministic. Invalid transitions RAISE
(``ReconDomainError``). Nothing moves value; every adjustment is gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from matching import ReconError, reconcile
from money import Money

__all__ = [
    "ReconDomainError",
    "ProfileState",
    "ReconState",
    "BreakState",
    "DomainEvent",
    "ProfileCreated",
    "ProfileRetired",
    "ReconciliationCreated",
    "InternalRecordAdded",
    "ExternalRecordAdded",
    "ReconciliationRun",
    "BreakOpened",
    "BreakInvestigating",
    "AdjustmentProposed",
    "BreakResolved",
    "BreakWrittenOff",
    "MatchProfile",
    "Reconciliation",
    "Break",
]

SOURCE = "korerecon"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ReconDomainError(Exception):
    """Raised on any invalid reconciliation-domain transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class ProfileState(str, enum.Enum):
    ACTIVE = "active"
    RETIRED = "retired"


class ReconState(str, enum.Enum):
    DRAFT = "draft"
    COMPLETED = "completed"


class BreakState(str, enum.Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    ADJUSTMENT_PROPOSED = "adjustment_proposed"  # gated
    RESOLVED = "resolved"
    WRITTEN_OFF = "written_off"


# --------------------------------------------------------------------------- events


@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip(
            "_"
        )
        return f"korenet.recon.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {
            k: v
            for k, v in self.__dict__.items()
            if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
        }
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(),
            "source": SOURCE,
            "payload": _jsonable(payload),
        }


# -- MatchProfile events


@dataclass(frozen=True)
class ProfileCreated(DomainEvent):
    name: str = ""
    currency: str = ""
    tolerance: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProfileRetired(DomainEvent):
    reason: str = ""


# -- Reconciliation events


@dataclass(frozen=True)
class ReconciliationCreated(DomainEvent):
    name: str = ""
    currency: str = ""
    tolerance: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class InternalRecordAdded(DomainEvent):
    record_id: str = ""
    key: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExternalRecordAdded(DomainEvent):
    record_id: str = ""
    key: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReconciliationRun(DomainEvent):
    matched: List[Dict[str, Any]] = field(default_factory=list)
    breaks: List[Dict[str, Any]] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)


# -- Break events


@dataclass(frozen=True)
class BreakOpened(DomainEvent):
    reconciliation_id: str = ""
    reason: str = ""
    side: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BreakInvestigating(DomainEvent):
    investigator: str = ""


@dataclass(frozen=True)
class AdjustmentProposed(DomainEvent):
    runbook_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BreakResolved(DomainEvent):
    resolution_reference: str = ""


@dataclass(frozen=True)
class BreakWrittenOff(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- MatchProfile


@dataclass
class MatchProfile:
    aggregate_id: str
    state: ProfileState = ProfileState.ACTIVE
    name: str = ""
    currency: str = ""
    tolerance: Optional[Money] = None
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        name: str,
        currency: str,
        tolerance: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[MatchProfile, ProfileCreated]":
        if not name:
            raise ReconDomainError("profile name is required")
        if not isinstance(tolerance, Money) or tolerance.currency != currency.upper():
            raise ReconDomainError("tolerance currency must match profile currency")
        if tolerance.is_negative:
            raise ReconDomainError("tolerance must be non-negative")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = ProfileCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            currency=currency.upper(),
            tolerance=tolerance.to_dict(),
        )
        p = cls(aggregate_id=agg_id)
        p.apply(evt)
        return p, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "MatchProfile":
        p = cls(aggregate_id=aggregate_id)
        for e in events:
            p.apply(e)
        return p

    def retire(self, *, reason: str = "", correlation_id: str) -> ProfileRetired:
        if self.state != ProfileState.ACTIVE:
            raise ReconDomainError("only an ACTIVE profile can be retired")
        evt = ProfileRetired(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise ReconDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ProfileCreated(self, e: ProfileCreated) -> None:
        self.state = ProfileState.ACTIVE
        self.name = e.name
        self.currency = e.currency
        self.tolerance = Money.from_dict(e.tolerance)

    def _apply_ProfileRetired(self, e: ProfileRetired) -> None:
        self.state = ProfileState.RETIRED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "profileId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "tolerance": self.tolerance.to_dict() if self.tolerance else None,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Reconciliation


@dataclass
class Reconciliation:
    aggregate_id: str
    state: ReconState = ReconState.DRAFT
    name: str = ""
    currency: str = ""
    tolerance: Optional[Money] = None
    internal: List[Dict[str, Any]] = field(default_factory=list)
    external: List[Dict[str, Any]] = field(default_factory=list)
    matched: List[Dict[str, Any]] = field(default_factory=list)
    breaks: List[Dict[str, Any]] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        name: str,
        currency: str,
        tolerance: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Reconciliation, ReconciliationCreated]":
        if not name:
            raise ReconDomainError("reconciliation name is required")
        if not isinstance(tolerance, Money) or tolerance.currency != currency.upper():
            raise ReconDomainError(
                "tolerance currency must match reconciliation currency"
            )
        if tolerance.is_negative:
            raise ReconDomainError("tolerance must be non-negative")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = ReconciliationCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            currency=currency.upper(),
            tolerance=tolerance.to_dict(),
        )
        r = cls(aggregate_id=agg_id)
        r.apply(evt)
        return r, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "Reconciliation":
        r = cls(aggregate_id=aggregate_id)
        for e in events:
            r.apply(e)
        return r

    def add_internal(
        self, *, record_id: str, key: str, amount: Money, correlation_id: str
    ) -> InternalRecordAdded:
        self._require_draft_record(record_id, key, amount, self.internal)
        evt = InternalRecordAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            record_id=record_id,
            key=key,
            amount=amount.to_dict(),
        )
        self.apply(evt)
        return evt

    def add_external(
        self, *, record_id: str, key: str, amount: Money, correlation_id: str
    ) -> ExternalRecordAdded:
        self._require_draft_record(record_id, key, amount, self.external)
        evt = ExternalRecordAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            record_id=record_id,
            key=key,
            amount=amount.to_dict(),
        )
        self.apply(evt)
        return evt

    def _require_draft_record(
        self, record_id: str, key: str, amount: Money, existing: List[Dict[str, Any]]
    ) -> None:
        if self.state != ReconState.DRAFT:
            raise ReconDomainError(
                "records can only be added to a DRAFT reconciliation"
            )
        if not isinstance(record_id, str) or not record_id.strip():
            raise ReconDomainError("record_id must be a nonblank string")
        if not isinstance(key, str) or not key.strip():
            raise ReconDomainError("key must be a nonblank string")
        if any(r["record_id"] == record_id for r in existing):
            raise ReconDomainError("record_id already added")
        if not isinstance(amount, Money) or amount.currency != self.currency:
            raise ReconDomainError("record currency must match reconciliation currency")

    def run(self, *, correlation_id: str) -> ReconciliationRun:
        if self.state != ReconState.DRAFT:
            raise ReconDomainError("only a DRAFT reconciliation can be run")
        if not self.internal and not self.external:
            raise ReconDomainError("cannot run an empty reconciliation")
        internal = [
            {"id": r["record_id"], "key": r["key"], "amount": r["amount"]}
            for r in self.internal
        ]
        external = [
            {"id": r["record_id"], "key": r["key"], "amount": r["amount"]}
            for r in self.external
        ]
        try:
            result = reconcile(
                internal, external, self.tolerance, self.currency  # type: ignore[arg-type]
            )
        except ReconError as exc:
            raise ReconDomainError(str(exc)) from exc
        evt = ReconciliationRun(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            matched=result["matched"],
            breaks=result["breaks"],
            summary=result["summary"],
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise ReconDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ReconciliationCreated(self, e: ReconciliationCreated) -> None:
        self.state = ReconState.DRAFT
        self.name = e.name
        self.currency = e.currency
        self.tolerance = Money.from_dict(e.tolerance)

    def _apply_InternalRecordAdded(self, e: InternalRecordAdded) -> None:
        self.internal.append(
            {"record_id": e.record_id, "key": e.key, "amount": e.amount}
        )

    def _apply_ExternalRecordAdded(self, e: ExternalRecordAdded) -> None:
        self.external.append(
            {"record_id": e.record_id, "key": e.key, "amount": e.amount}
        )

    def _apply_ReconciliationRun(self, e: ReconciliationRun) -> None:
        self.state = ReconState.COMPLETED
        self.matched = list(e.matched)
        self.breaks = list(e.breaks)
        self.summary = dict(e.summary)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "reconciliationId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "tolerance": self.tolerance.to_dict() if self.tolerance else None,
            "internalCount": len(self.internal),
            "externalCount": len(self.external),
            "matched": self.matched,
            "breaks": self.breaks,
            "summary": self.summary,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Break


@dataclass
class Break:
    aggregate_id: str
    state: BreakState = BreakState.OPEN
    reconciliation_id: str = ""
    reason: str = ""
    side: str = ""
    amount: Optional[Money] = None
    investigator: str = ""
    resolution_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        reconciliation_id: str,
        reason: str,
        side: str,
        amount: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Break, BreakOpened]":
        if not reconciliation_id:
            raise ReconDomainError("reconciliation_id is required")
        if not reason:
            raise ReconDomainError("reason is required")
        if not isinstance(amount, Money):
            raise ReconDomainError("amount must be Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = BreakOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            reconciliation_id=reconciliation_id,
            reason=reason,
            side=side,
            amount=amount.to_dict(),
        )
        b = cls(aggregate_id=agg_id)
        b.apply(evt)
        return b, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Break":
        b = cls(aggregate_id=aggregate_id)
        for e in events:
            b.apply(e)
        return b

    def investigate(
        self, *, investigator: str, correlation_id: str
    ) -> BreakInvestigating:
        if self.state != BreakState.OPEN:
            raise ReconDomainError("only an OPEN break can move to investigating")
        if not investigator:
            raise ReconDomainError("investigator is required")
        evt = BreakInvestigating(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            investigator=investigator,
        )
        self.apply(evt)
        return evt

    def propose_adjustment(
        self, *, runbook_id: str, correlation_id: str
    ) -> AdjustmentProposed:
        """Investigating break -> PROPOSE a corrective adjustment. Never posts here."""
        if self.state != BreakState.INVESTIGATING:
            raise ReconDomainError(
                "adjustment can only be proposed for an INVESTIGATING break"
            )
        evt = AdjustmentProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            amount=self.amount.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def resolve(
        self, *, resolution_reference: str, correlation_id: str
    ) -> BreakResolved:
        if self.state != BreakState.ADJUSTMENT_PROPOSED:
            raise ReconDomainError("only an adjustment-proposed break can be resolved")
        if not resolution_reference:
            raise ReconDomainError("resolution_reference is required")
        evt = BreakResolved(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            resolution_reference=resolution_reference,
        )
        self.apply(evt)
        return evt

    def write_off(self, *, reason: str, correlation_id: str) -> BreakWrittenOff:
        if self.state in (BreakState.RESOLVED, BreakState.WRITTEN_OFF):
            raise ReconDomainError("break is already resolved")
        evt = BreakWrittenOff(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise ReconDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_BreakOpened(self, e: BreakOpened) -> None:
        self.state = BreakState.OPEN
        self.reconciliation_id = e.reconciliation_id
        self.reason = e.reason
        self.side = e.side
        self.amount = Money.from_dict(e.amount)

    def _apply_BreakInvestigating(self, e: BreakInvestigating) -> None:
        self.state = BreakState.INVESTIGATING
        self.investigator = e.investigator

    def _apply_AdjustmentProposed(self, e: AdjustmentProposed) -> None:
        self.state = BreakState.ADJUSTMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_BreakResolved(self, e: BreakResolved) -> None:
        self.state = BreakState.RESOLVED
        self.resolution_reference = e.resolution_reference

    def _apply_BreakWrittenOff(self, e: BreakWrittenOff) -> None:
        self.state = BreakState.WRITTEN_OFF

    def snapshot(self) -> Dict[str, Any]:
        return {
            "breakId": self.aggregate_id,
            "state": self.state.value,
            "reconciliationId": self.reconciliation_id,
            "reason": self.reason,
            "side": self.side,
            "amount": self.amount.to_dict() if self.amount else None,
            "investigator": self.investigator,
            "resolutionReference": self.resolution_reference,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
