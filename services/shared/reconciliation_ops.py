"""Reconciliation & Operational Excellence engine — KoreNet Top-50 (#41–#50).

A single, deterministic, fail-closed, offline-testable core that gives KoreNet
five-layer reconciliation, an exception workbench, automated break resolution, an
event-driven treasury fabric, telemetry/observability, a recovery framework, a
migration/rollback control plane, payment-evidence generation, regulatory
reporting and an operational-readiness platform.

It does **not** move money — it reconciles, classifies, traces, reports and
governs rollout.  Every artifact is KoreID/hash anchored (double-anchored audit
evidence) and every illegal action fails closed (NO_SILENT_FAILURES).

Enhancements implemented here:

  * #41 Five-Layer Reconciliation Engine 2.0   -> :class:`FiveLayerReconciliationEngine`
  * #42 Exception Management Workbench           -> :class:`ExceptionWorkbench`
  * #43 Automated Break Resolution Engine         -> :class:`AutomatedBreakResolver`
  * #44 Event-Driven Treasury Fabric              -> :class:`TreasuryEventFabric` (wraps EventBus)
  * #45 Treasury Telemetry & Observability         -> :class:`TelemetryPlatform` (wraps AuditStore)
  * #46 Dead Letter / Retry / Replay / Recovery    -> :class:`RecoveryFramework`
  * #47 Migration & Rollback Control Plane          -> :class:`MigrationControlPlane`
  * #48 Payment Evidence Generation Service         -> :class:`PaymentEvidenceGenerator` (wraps AuditStore)
  * #49 Regulatory Reporting Automation Engine       -> :class:`RegulatoryReportingEngine`
  * #50 Operational Readiness & Runbook Platform     -> :class:`OperationalReadinessPlatform`

The high-level :class:`ReconciliationOpsEngine` wires these together so the HTTP
surface (services/korerecon-ops) stays thin.

Money is ``Decimal`` end to end. Pure standard library. No network I/O, no floats.
"""

from __future__ import annotations

import itertools
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
    from audit_evidence import AuditStore, EvidencePack
    from event_governance import EventBus, EventBusError
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from .audit_evidence import AuditStore, EvidencePack  # type: ignore[no-redef]
    from .event_governance import EventBus, EventBusError  # type: ignore[no-redef]

__all__ = [
    "OpsError",
    "ReconError",
    "ExceptionError",
    "RecoveryError",
    "MigrationError",
    "ReportError",
    "ReadinessError",
    "ReconLayer",
    "BreakType",
    "ReconBreak",
    "ReconResult",
    "FiveLayerReconciliationEngine",
    "CaseStatus",
    "Severity",
    "AgingBucket",
    "ExceptionCase",
    "ExceptionWorkbench",
    "ResolutionRule",
    "AutomatedBreakResolver",
    "TreasuryDomain",
    "TreasuryEventFabric",
    "Span",
    "TelemetryPlatform",
    "FailedItem",
    "RecoveryFramework",
    "Migration",
    "MigrationControlPlane",
    "PaymentEvidenceGenerator",
    "ReportType",
    "RegulatoryReport",
    "RegulatoryReportingEngine",
    "Runbook",
    "ReadinessCheck",
    "ReadinessAssessment",
    "OperationalReadinessPlatform",
    "ReconciliationOpsEngine",
]


# --------------------------------------------------------------------------- errors
class OpsError(Exception):
    """Base fail-closed error for the reconciliation & ops engine."""


class ReconError(OpsError):
    """Raised on reconciliation input / rule violations."""


class ExceptionError(OpsError):
    """Raised on exception-workbench lifecycle violations."""


class RecoveryError(OpsError):
    """Raised on recovery-framework violations."""


class MigrationError(OpsError):
    """Raised on migration/rollback control-plane violations."""


class ReportError(OpsError):
    """Raised on regulatory-reporting violations."""


class ReadinessError(OpsError):
    """Raised on operational-readiness violations."""


# --------------------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _money(value: Any, *, field_name: str = "amount") -> Decimal:
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise ReconError(f"{field_name} is not a valid decimal: {value!r}") from exc
    if amount != amount:  # NaN guard
        raise ReconError(f"{field_name} must not be NaN")
    return amount


# ===================================================== #41 five-layer reconciliation
class ReconLayer(str, Enum):
    """The five operational layers reconciled together (#41)."""

    BANK = "BANK"
    SETTLEMENT = "SETTLEMENT"
    LEDGER = "LEDGER"
    LIQUIDITY = "LIQUIDITY"
    INFRASTRUCTURE = "INFRASTRUCTURE"

    @classmethod
    def coerce(cls, value: "ReconLayer | str") -> "ReconLayer":
        if isinstance(value, ReconLayer):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise ReconError(f"unknown reconciliation layer: {value!r}") from exc


class BreakType(str, Enum):
    MISSING = "MISSING"  # reference absent from a layer that others carry
    AMOUNT_MISMATCH = "AMOUNT_MISMATCH"
    STATUS_MISMATCH = "STATUS_MISMATCH"
    ORPHAN = "ORPHAN"  # reference present in only one layer


@dataclass(frozen=True)
class ReconBreak:
    id: str
    reference: str
    break_type: BreakType
    layers: Tuple[str, ...]
    expected: Optional[Decimal]
    actual: Optional[Decimal]
    delta: Optional[Decimal]
    detail: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "reference": self.reference,
            "break_type": self.break_type.value,
            "layers": list(self.layers),
            "expected": str(self.expected) if self.expected is not None else None,
            "actual": str(self.actual) if self.actual is not None else None,
            "delta": str(self.delta) if self.delta is not None else None,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ReconResult:
    id: str
    scope: str
    matched: Tuple[str, ...]
    breaks: Tuple[ReconBreak, ...]
    layer_totals: Mapping[str, Decimal]
    balanced: bool
    reconciles_to_zero: bool

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "scope": self.scope,
            "matched": list(self.matched),
            "matched_count": len(self.matched),
            "breaks": [b.as_dict() for b in self.breaks],
            "break_count": len(self.breaks),
            "layer_totals": {k: str(v) for k, v in self.layer_totals.items()},
            "balanced": self.balanced,
            "reconciles_to_zero": self.reconciles_to_zero,
            # Truth labels: "matched"/"balanced" describe agreement between
            # CALLER-SUPPLIED layer records only. Nothing here authenticates
            # the sources or verifies rail settlement — those stay False and
            # no canonical evidence class is asserted.
            "provenance": "caller-supplied-unverified",
            "sourceAuthenticityVerified": False,
            "settlementVerified": False,
            "canonicalEvidenceClass": None,
        }


class FiveLayerReconciliationEngine:
    """Reconcile Bank/Settlement/Ledger/Liquidity/Infrastructure records (#41).

    Each layer supplies a sequence of records ``{reference, amount, status?}``.
    References are matched across layers; a difference in presence, amount or
    status yields a typed :class:`ReconBreak`.  ``balanced`` is True only when there
    are no breaks and every layer total is equal (reconciles to zero).
    """

    def __init__(
        self,
        *,
        amount_tolerance: Any = "0",
        require_layers: Optional[Sequence["ReconLayer | str"]] = None,
    ) -> None:
        self._tol = abs(_money(amount_tolerance, field_name="amount_tolerance"))
        self._require = (
            frozenset(ReconLayer.coerce(x) for x in require_layers)
            if require_layers is not None
            else frozenset(ReconLayer)
        )

    def reconcile(
        self,
        scope: str,
        layers: Mapping[Any, Sequence[Mapping[str, Any]]],
    ) -> ReconResult:
        if not scope:
            raise ReconError("scope is required")
        # Normalise inputs into {layer: {ref: (amount, status)}}.
        norm: Dict[ReconLayer, Dict[str, Tuple[Decimal, Optional[str]]]] = {}
        for raw_layer, records in layers.items():
            layer = ReconLayer.coerce(raw_layer)
            bucket: Dict[str, Tuple[Decimal, Optional[str]]] = {}
            for rec in records:
                ref = str(rec.get("reference", "")).strip()
                if not ref:
                    raise ReconError(f"{layer.value} record missing reference")
                if ref in bucket:
                    raise ReconError(
                        f"duplicate reference {ref!r} in layer {layer.value}"
                    )
                amount = _money(
                    rec.get("amount", "0"), field_name=f"{layer.value}.amount"
                )
                status = rec.get("status")
                bucket[ref] = (amount, str(status) if status is not None else None)
            norm[layer] = bucket

        present_layers = sorted(norm.keys(), key=lambda l: l.value)
        all_refs = sorted({ref for bucket in norm.values() for ref in bucket})

        breaks: List[ReconBreak] = []
        matched: List[str] = []
        counter = itertools.count(1)

        def _mint_break(ref: str, bt: BreakType, extra: Mapping[str, Any]) -> str:
            return koreid.mint(
                "BREAK",
                "RECON",
                {
                    "scope": scope,
                    "reference": ref,
                    "type": bt.value,
                    **dict(extra),
                    "n": next(counter),
                },
            )

        for ref in all_refs:
            holding = [l for l in present_layers if ref in norm[l]]
            if len(holding) == 1:
                layer = holding[0]
                amt, _status = norm[layer][ref]
                breaks.append(
                    ReconBreak(
                        id=_mint_break(ref, BreakType.ORPHAN, {"layer": layer.value}),
                        reference=ref,
                        break_type=BreakType.ORPHAN,
                        layers=(layer.value,),
                        expected=None,
                        actual=amt,
                        delta=None,
                        detail=f"reference only present in {layer.value}",
                    )
                )
                continue

            amounts = {l: norm[l][ref][0] for l in holding}
            statuses = {l: norm[l][ref][1] for l in holding}
            ref_amount = amounts[holding[0]]

            # MISSING: some required/other layer lacks this ref.
            missing = [
                l for l in present_layers if ref not in norm[l] and l in self._require
            ]
            if missing:
                breaks.append(
                    ReconBreak(
                        id=_mint_break(
                            ref,
                            BreakType.MISSING,
                            {"missing": [m.value for m in missing]},
                        ),
                        reference=ref,
                        break_type=BreakType.MISSING,
                        layers=tuple(m.value for m in missing),
                        expected=ref_amount,
                        actual=None,
                        delta=None,
                        detail=f"reference missing from {[m.value for m in missing]}",
                    )
                )

            # AMOUNT_MISMATCH across the layers that hold it.
            max_amt = max(amounts.values())
            min_amt = min(amounts.values())
            if (max_amt - min_amt) > self._tol:
                breaks.append(
                    ReconBreak(
                        id=_mint_break(
                            ref,
                            BreakType.AMOUNT_MISMATCH,
                            {"amounts": {l.value: str(a) for l, a in amounts.items()}},
                        ),
                        reference=ref,
                        break_type=BreakType.AMOUNT_MISMATCH,
                        layers=tuple(l.value for l in holding),
                        expected=max_amt,
                        actual=min_amt,
                        delta=(max_amt - min_amt),
                        detail="amount differs across layers beyond tolerance",
                    )
                )

            # STATUS_MISMATCH (only if statuses are supplied and differ).
            supplied = {s for s in statuses.values() if s is not None}
            if len(supplied) > 1:
                breaks.append(
                    ReconBreak(
                        id=_mint_break(
                            ref,
                            BreakType.STATUS_MISMATCH,
                            {"statuses": {l.value: statuses[l] for l in holding}},
                        ),
                        reference=ref,
                        break_type=BreakType.STATUS_MISMATCH,
                        layers=tuple(l.value for l in holding),
                        expected=None,
                        actual=None,
                        delta=None,
                        detail=f"status differs across layers: {sorted(supplied)}",
                    )
                )

            if not missing and (max_amt - min_amt) <= self._tol and len(supplied) <= 1:
                matched.append(ref)

        layer_totals = {
            l.value: sum((amt for amt, _ in norm[l].values()), Decimal(0))
            for l in present_layers
        }
        totals_equal = len(set(layer_totals.values())) <= 1
        balanced = not breaks and totals_equal
        result_id = koreid.mint(
            "RECON",
            "RECON",
            {
                "scope": scope,
                "matched": matched,
                "breaks": [b.id for b in breaks],
                "layer_totals": {k: str(v) for k, v in layer_totals.items()},
            },
        )
        return ReconResult(
            id=result_id,
            scope=scope,
            matched=tuple(matched),
            breaks=tuple(breaks),
            layer_totals=layer_totals,
            balanced=balanced,
            reconciles_to_zero=totals_equal,
        )


# ======================================================== #42 exception workbench
class CaseStatus(str, Enum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"
    WONTFIX = "WONTFIX"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @classmethod
    def coerce(cls, value: "Severity | str") -> "Severity":
        if isinstance(value, Severity):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise ExceptionError(f"unknown severity: {value!r}") from exc


_CASE_TERMINAL = frozenset({CaseStatus.RESOLVED, CaseStatus.WONTFIX})


# SLA aging thresholds for open exception cases (#42 aging-bucket escalation).
# Nostro/vostro break ops classify unresolved breaks by age and escalate on SLA
# breach. Boundaries are (aging, overdue, critical), each a timedelta.
AGING_THRESHOLDS: Tuple[timedelta, timedelta, timedelta] = (
    timedelta(days=1),
    timedelta(days=3),
    timedelta(days=7),
)


class AgingBucket(str, Enum):
    FRESH = "FRESH"  # younger than the aging boundary
    AGING = "AGING"  # aging boundary .. overdue boundary
    OVERDUE = "OVERDUE"  # overdue boundary .. critical boundary
    CRITICAL = "CRITICAL"  # at/after the critical boundary

    @classmethod
    def classify(
        cls,
        age: timedelta,
        thresholds: Tuple[timedelta, timedelta, timedelta] = AGING_THRESHOLDS,
    ) -> "AgingBucket":
        aging, overdue, critical = thresholds
        if age >= critical:
            return cls.CRITICAL
        if age >= overdue:
            return cls.OVERDUE
        if age >= aging:
            return cls.AGING
        return cls.FRESH


@dataclass
class ExceptionCase:
    id: str
    kind: str
    severity: Severity
    reference: str
    detail: str
    source: str
    created_at: datetime
    status: CaseStatus = CaseStatus.OPEN
    assignee: Optional[str] = None
    resolution: Optional[str] = None
    notes: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "severity": self.severity.value,
            "reference": self.reference,
            "detail": self.detail,
            "source": self.source,
            "created_at": self.created_at.isoformat(),
            "status": self.status.value,
            "assignee": self.assignee,
            "resolution": self.resolution,
            "notes": list(self.notes),
            "metadata": dict(self.metadata),
        }

    def age(self, now: datetime) -> timedelta:
        """Wall-clock age of the case relative to ``now`` (caller-supplied clock)."""
        return now - self.created_at

    def aging_bucket(
        self,
        now: datetime,
        thresholds: Tuple[timedelta, timedelta, timedelta] = AGING_THRESHOLDS,
    ) -> "AgingBucket":
        return AgingBucket.classify(self.age(now), thresholds)


class ExceptionWorkbench:
    """Unified workspace for breaks/failures/investigations/interventions (#42)."""

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock
        self._sink = event_sink
        self._cases: Dict[str, ExceptionCase] = {}
        self._lock = threading.RLock()

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def open_case(
        self,
        *,
        kind: str,
        severity: "Severity | str",
        reference: str,
        detail: str = "",
        source: str = "manual",
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> ExceptionCase:
        if not kind:
            raise ExceptionError("kind is required")
        sev = Severity.coerce(severity)
        with self._lock:
            now = self._clock()
            cid = koreid.mint(
                "EXC",
                "OPS",
                {
                    "kind": kind,
                    "reference": reference,
                    "severity": sev.value,
                    "source": source,
                    "at": now.isoformat(),
                    "n": len(self._cases) + 1,
                },
            )
            case = ExceptionCase(
                id=cid,
                kind=kind,
                severity=sev,
                reference=reference,
                detail=detail,
                source=source,
                created_at=now,
                metadata=dict(metadata or {}),
            )
            self._cases[cid] = case
            self._emit(
                "ops.exception.opened",
                {
                    "id": cid,
                    "kind": kind,
                    "severity": sev.value,
                    "reference": reference,
                },
            )
            return case

    def from_break(
        self,
        br: ReconBreak,
        *,
        severity: "Severity | str" = Severity.MEDIUM,
        source: str = "reconciliation",
    ) -> ExceptionCase:
        return self.open_case(
            kind=br.break_type.value,
            severity=severity,
            reference=br.reference,
            detail=br.detail,
            source=source,
            metadata={
                "break_id": br.id,
                "layers": list(br.layers),
                "delta": str(br.delta) if br.delta is not None else None,
            },
        )

    def get(self, case_id: str) -> ExceptionCase:
        try:
            return self._cases[case_id]
        except KeyError as exc:  # noqa: BLE001
            raise ExceptionError(f"unknown case: {case_id!r}") from exc

    def _guard_open(self, case: ExceptionCase, action: str) -> None:
        if case.status in _CASE_TERMINAL:
            raise ExceptionError(
                f"case {case.id} is terminal ({case.status.value}); cannot {action}"
            )

    def assign(self, case_id: str, actor: str) -> ExceptionCase:
        with self._lock:
            case = self.get(case_id)
            self._guard_open(case, "assign")
            case.assignee = actor
            self._note(case, actor, f"assigned to {actor}")
            return case

    def investigate(self, case_id: str, actor: str, note: str = "") -> ExceptionCase:
        with self._lock:
            case = self.get(case_id)
            self._guard_open(case, "investigate")
            case.status = CaseStatus.INVESTIGATING
            self._note(case, actor, note or "investigation started")
            self._emit("ops.exception.investigating", {"id": case.id})
            return case

    def add_note(self, case_id: str, actor: str, note: str) -> ExceptionCase:
        with self._lock:
            case = self.get(case_id)
            self._note(case, actor, note)
            return case

    def resolve(self, case_id: str, actor: str, resolution: str) -> ExceptionCase:
        if not resolution:
            raise ExceptionError("resolution reason is required")
        with self._lock:
            case = self.get(case_id)
            self._guard_open(case, "resolve")
            case.status = CaseStatus.RESOLVED
            case.resolution = resolution
            self._note(case, actor, f"resolved: {resolution}")
            self._emit(
                "ops.exception.resolved",
                {"id": case.id, "resolution": resolution, "actor": actor},
            )
            return case

    def escalate(self, case_id: str, actor: str, reason: str) -> ExceptionCase:
        with self._lock:
            case = self.get(case_id)
            self._guard_open(case, "escalate")
            case.status = CaseStatus.ESCALATED
            if case.severity != Severity.CRITICAL:
                case.severity = Severity.HIGH
            self._note(case, actor, f"escalated: {reason}")
            self._emit("ops.exception.escalated", {"id": case.id, "reason": reason})
            return case

    def wontfix(self, case_id: str, actor: str, reason: str) -> ExceptionCase:
        if not reason:
            raise ExceptionError("wontfix reason is required")
        with self._lock:
            case = self.get(case_id)
            self._guard_open(case, "wontfix")
            case.status = CaseStatus.WONTFIX
            case.resolution = reason
            self._note(case, actor, f"wontfix: {reason}")
            self._emit("ops.exception.wontfix", {"id": case.id, "reason": reason})
            return case

    def _note(self, case: ExceptionCase, actor: str, note: str) -> None:
        case.notes.append(
            {"at": self._clock().isoformat(), "actor": actor, "note": note}
        )

    def search(
        self,
        *,
        status: Optional["CaseStatus | str"] = None,
        severity: Optional["Severity | str"] = None,
        kind: Optional[str] = None,
        assignee: Optional[str] = None,
    ) -> List[ExceptionCase]:
        want_status = CaseStatus(str(status).upper()) if status else None
        want_sev = Severity.coerce(severity) if severity else None
        out = []
        for case in self._cases.values():
            if want_status and case.status != want_status:
                continue
            if want_sev and case.severity != want_sev:
                continue
            if kind and case.kind != kind:
                continue
            if assignee and case.assignee != assignee:
                continue
            out.append(case)
        return sorted(out, key=lambda c: c.created_at)

    def all(self) -> List[ExceptionCase]:
        return sorted(self._cases.values(), key=lambda c: c.created_at)

    def aging_report(
        self,
        *,
        thresholds: Tuple[timedelta, timedelta, timedelta] = AGING_THRESHOLDS,
        include_terminal: bool = False,
    ) -> Dict[str, Any]:
        """Bucket cases by age for the ops aging dashboard (#42).

        Terminal cases are excluded by default (they no longer age). Uses the
        injected clock so the report is deterministic under test.
        """
        now = self._clock()
        buckets: Dict[str, int] = {b.value: 0 for b in AgingBucket}
        oldest: Optional[ExceptionCase] = None
        with self._lock:
            for case in self._cases.values():
                if not include_terminal and case.status in _CASE_TERMINAL:
                    continue
                buckets[case.aging_bucket(now, thresholds).value] += 1
                if oldest is None or case.created_at < oldest.created_at:
                    oldest = case
        return {
            "as_of": now.isoformat(),
            "buckets": buckets,
            "open_total": sum(buckets.values()),
            "oldest_case_id": oldest.id if oldest else None,
        }

    def escalate_stale(
        self,
        *,
        threshold: timedelta = AGING_THRESHOLDS[1],
        actor: str = "ops-sla-monitor",
        reason: str = "aging SLA breach",
    ) -> List[ExceptionCase]:
        """Auto-escalate non-terminal cases older than ``threshold`` (SLA breach).

        Idempotent: terminal and already-ESCALATED cases are skipped, so repeated
        sweeps neither re-escalate nor churn notes. Fail-closed on a non-positive
        threshold. Bumps non-critical severity to HIGH, mirroring ``escalate``.
        """
        if threshold <= timedelta(0):
            raise ExceptionError("escalate_stale threshold must be positive")
        now = self._clock()
        escalated: List[ExceptionCase] = []
        with self._lock:
            for case in self._cases.values():
                if case.status in _CASE_TERMINAL or case.status == CaseStatus.ESCALATED:
                    continue
                if case.age(now) < threshold:
                    continue
                case.status = CaseStatus.ESCALATED
                if case.severity != Severity.CRITICAL:
                    case.severity = Severity.HIGH
                self._note(case, actor, f"{reason} (age {case.age(now)})")
                self._emit(
                    "ops.exception.escalated",
                    {"id": case.id, "reason": reason, "auto": True},
                )
                escalated.append(case)
        return sorted(escalated, key=lambda c: c.created_at)


# =================================================== #43 automated break resolution
@dataclass(frozen=True)
class ResolutionRule:
    name: str
    predicate: Callable[[ExceptionCase], bool]
    resolution: str


class AutomatedBreakResolver:
    """Rule-based automatic classification & resolution of known breaks (#43).

    Rules are evaluated in registration order; the first matching rule auto-resolves
    the case in the supplied :class:`ExceptionWorkbench`.  Unmatched cases are left
    OPEN for a human (never silently closed).
    """

    def __init__(self, *, rounding_epsilon: Any = "0.01") -> None:
        self._epsilon = abs(_money(rounding_epsilon, field_name="rounding_epsilon"))
        self._rules: List[ResolutionRule] = []
        self._register_defaults()

    def register(self, rule: ResolutionRule) -> None:
        self._rules.append(rule)

    def rules(self) -> List[str]:
        return [r.name for r in self._rules]

    def _register_defaults(self) -> None:
        eps = self._epsilon

        def _rounding(case: ExceptionCase) -> bool:
            if case.kind != BreakType.AMOUNT_MISMATCH.value:
                return False
            delta = case.metadata.get("delta")
            if delta is None:
                return False
            try:
                return abs(_money(delta, field_name="delta")) <= eps
            except ReconError:
                return False

        def _known_timing(case: ExceptionCase) -> bool:
            return case.kind == BreakType.MISSING.value and bool(
                case.metadata.get("timing")
            )

        def _duplicate(case: ExceptionCase) -> bool:
            return case.kind == BreakType.ORPHAN.value and (
                bool(case.metadata.get("duplicate"))
                or "duplicate" in case.detail.lower()
            )

        self._rules.extend(
            [
                ResolutionRule(
                    "rounding-tolerance",
                    _rounding,
                    "auto: amount within rounding tolerance",
                ),
                ResolutionRule(
                    "known-timing",
                    _known_timing,
                    "auto: known timing difference (in-flight)",
                ),
                ResolutionRule(
                    "duplicate-orphan", _duplicate, "auto: duplicate orphan entry"
                ),
            ]
        )

    def try_resolve(
        self,
        workbench: ExceptionWorkbench,
        case_id: str,
        *,
        actor: str = "auto-resolver",
    ) -> Optional[str]:
        """Apply rules to a case; auto-resolve on first match. Returns rule name."""
        case = workbench.get(case_id)
        if case.status in _CASE_TERMINAL:
            return None
        for rule in self._rules:
            if rule.predicate(case):
                workbench.resolve(case_id, actor, f"[{rule.name}] {rule.resolution}")
                return rule.name
        return None

    def resolve_all(
        self, workbench: ExceptionWorkbench, *, actor: str = "auto-resolver"
    ) -> Dict[str, Optional[str]]:
        out: Dict[str, Optional[str]] = {}
        for case in workbench.all():
            if case.status not in _CASE_TERMINAL:
                out[case.id] = self.try_resolve(workbench, case.id, actor=actor)
        return out


# ====================================================== #44 event-driven treasury fabric
class TreasuryDomain(str, Enum):
    FUNDING = "FUNDING"
    LIQUIDITY = "LIQUIDITY"
    PAYMENTS = "PAYMENTS"
    SETTLEMENT = "SETTLEMENT"
    RECONCILIATION = "RECONCILIATION"
    ERROR = "ERROR"

    @classmethod
    def coerce(cls, value: "TreasuryDomain | str") -> "TreasuryDomain":
        if isinstance(value, TreasuryDomain):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise OpsError(f"unknown treasury domain: {value!r}") from exc


_DOMAIN_TOPIC = {
    TreasuryDomain.FUNDING: "treasury-funding-events",
    TreasuryDomain.LIQUIDITY: "treasury-liquidity-events",
    TreasuryDomain.PAYMENTS: "treasury-payment-events",
    TreasuryDomain.SETTLEMENT: "treasury-settlement-events",
    TreasuryDomain.RECONCILIATION: "treasury-reconciliation-events",
    TreasuryDomain.ERROR: "korenet-infrastructure-errors",
}


class TreasuryEventFabric:
    """Standardized treasury event fabric over the governed EventBus (#44).

    Emits domain-typed events (Funding/Liquidity/Payments/Settlement/Reconciliation/
    Error) with the mandatory envelope (correlationId/causationId/severity/source/
    timestamp) enforced by the underlying :class:`EventBus`.
    """

    def __init__(
        self,
        *,
        bus: Optional[EventBus] = None,
        clock: Callable[[], datetime] = _utcnow,
        source: str = "treasury-fabric",
    ) -> None:
        self._bus = bus or EventBus(clock=clock)
        self._source = source

    @property
    def bus(self) -> EventBus:
        return self._bus

    def emit(
        self,
        domain: "TreasuryDomain | str",
        subject: str,
        payload: Mapping[str, Any],
        *,
        correlation_id: str,
        severity: str = "LOW",
        causation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        d = TreasuryDomain.coerce(domain)
        topic = _DOMAIN_TOPIC[d]
        try:
            event = self._bus.publish(
                topic,
                subject,
                dict(payload),
                correlation_id=correlation_id,
                severity=severity,
                source=self._source,
                causation_id=causation_id,
                idempotency_key=idempotency_key,
            )
        except EventBusError as exc:
            raise OpsError(f"treasury fabric publish rejected: {exc}") from exc
        return event.as_dict()

    def subscribe(
        self, domain: "TreasuryDomain | str", handler: Callable[[Any], None]
    ) -> None:
        d = TreasuryDomain.coerce(domain)
        self._bus.subscribe(_DOMAIN_TOPIC[d], handler)

    def recent(self, domain: "TreasuryDomain | str") -> List[Dict[str, Any]]:
        d = TreasuryDomain.coerce(domain)
        return self._bus.peek(_DOMAIN_TOPIC[d])


# ==================================================== #45 telemetry & observability
@dataclass
class Span:
    trace_id: str
    span_id: str
    name: str
    correlation_id: str
    started_at: datetime
    attributes: Dict[str, Any] = field(default_factory=dict)
    ended_at: Optional[datetime] = None
    status: str = "OK"

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.ended_at is None:
            return None
        return (self.ended_at - self.started_at).total_seconds()

    def as_dict(self) -> Dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "name": self.name,
            "correlation_id": self.correlation_id,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "duration_seconds": self.duration_seconds,
            "status": self.status,
            "attributes": dict(self.attributes),
        }


_HEALTH_STATES = ("UP", "DEGRADED", "DOWN")


class TelemetryPlatform:
    """End-to-end tracing, metrics, audit trail & health (#45).

    Tracing spans + counters/gauges/histograms + a KoreID-anchored audit trail
    (reusing :class:`AuditStore`) + a component health board.  Deterministic under
    an injected clock.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        audit_store: Optional[AuditStore] = None,
    ) -> None:
        self._clock = clock
        self.audit = audit_store or AuditStore(clock=clock)
        self._spans: Dict[str, Span] = {}
        self._counters: Dict[str, Decimal] = {}
        self._gauges: Dict[str, Decimal] = {}
        self._histograms: Dict[str, List[Decimal]] = {}
        self._health: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()

    # -- tracing -----------------------------------------------------------
    def start_span(
        self,
        name: str,
        *,
        correlation_id: str,
        trace_id: Optional[str] = None,
        attributes: Optional[Mapping[str, Any]] = None,
    ) -> Span:
        if not name:
            raise OpsError("span name is required")
        if not correlation_id:
            raise OpsError("correlation_id is required for a span")
        with self._lock:
            span = Span(
                trace_id=trace_id or uuid.uuid4().hex,
                span_id=uuid.uuid4().hex,
                name=name,
                correlation_id=correlation_id,
                started_at=self._clock(),
                attributes=dict(attributes or {}),
            )
            self._spans[span.span_id] = span
            return span

    def end_span(self, span_id: str, *, status: str = "OK") -> Span:
        with self._lock:
            span = self._spans.get(span_id)
            if span is None:
                raise OpsError(f"unknown span: {span_id}")
            if span.ended_at is not None:
                raise OpsError(f"span {span_id} already ended")
            span.ended_at = self._clock()
            span.status = status
            return span

    def spans(self, *, correlation_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return [
            s.as_dict()
            for s in self._spans.values()
            if correlation_id is None or s.correlation_id == correlation_id
        ]

    # -- metrics -----------------------------------------------------------
    def counter(self, name: str, value: Any = 1) -> Decimal:
        with self._lock:
            v = _money(value, field_name="counter")
            self._counters[name] = self._counters.get(name, Decimal(0)) + v
            return self._counters[name]

    def gauge(self, name: str, value: Any) -> Decimal:
        with self._lock:
            self._gauges[name] = _money(value, field_name="gauge")
            return self._gauges[name]

    def observe(self, name: str, value: Any) -> None:
        with self._lock:
            self._histograms.setdefault(name, []).append(
                _money(value, field_name="observation")
            )

    def metrics_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            hist: Dict[str, Any] = {}
            for name, samples in self._histograms.items():
                ordered = sorted(samples)
                n = len(ordered)
                hist[name] = {
                    "count": n,
                    "min": str(ordered[0]) if n else None,
                    "max": str(ordered[-1]) if n else None,
                    "sum": str(sum(ordered, Decimal(0))),
                    "p50": str(ordered[(n - 1) // 2]) if n else None,
                }
            return {
                "counters": {k: str(v) for k, v in self._counters.items()},
                "gauges": {k: str(v) for k, v in self._gauges.items()},
                "histograms": hist,
            }

    # -- audit trail -------------------------------------------------------
    def audit_record(
        self, category: str, correlation_id: str, payload: Mapping[str, Any]
    ) -> Dict[str, Any]:
        return self.audit.record(category, correlation_id, payload).as_dict()

    # -- health ------------------------------------------------------------
    def report_health(
        self, component: str, status: str, *, detail: str = ""
    ) -> Dict[str, Any]:
        status = str(status).strip().upper()
        if status not in _HEALTH_STATES:
            raise OpsError(
                f"invalid health status {status!r}; expected {_HEALTH_STATES}"
            )
        with self._lock:
            entry = {
                "component": component,
                "status": status,
                "detail": detail,
                "at": self._clock().isoformat(),
            }
            self._health[component] = entry
            return dict(entry)

    def health_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            components = dict(self._health)
        if any(c["status"] == "DOWN" for c in components.values()):
            overall = "DOWN"
        elif any(c["status"] == "DEGRADED" for c in components.values()):
            overall = "DEGRADED"
        else:
            overall = "UP"
        return {"overall": overall, "components": components}


# ============================================ #46 dead-letter / retry / replay / recovery
_ITEM_STATES = ("PENDING", "RETRYING", "RECOVERED", "DEAD")


@dataclass
class FailedItem:
    id: str
    kind: str
    payload: Dict[str, Any]
    max_attempts: int
    attempts: int = 0
    status: str = "PENDING"
    last_error: str = ""
    history: List[Dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "payload": dict(self.payload),
            "max_attempts": self.max_attempts,
            "attempts": self.attempts,
            "status": self.status,
            "last_error": self.last_error,
            "history": list(self.history),
        }


class RecoveryFramework:
    """Dead-letter, retry (bounded backoff), replay and recovery (#46).

    Captures failed work items, retries them against a supplied handler with a
    deterministic exponential backoff schedule, dead-letters after ``max_attempts``,
    and supports explicit replay of any (including dead-lettered) item.  Backoff is
    *computed and reported*, never slept — scheduling is the caller's concern.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        base_backoff_seconds: int = 2,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock
        self._base = max(1, int(base_backoff_seconds))
        self._sink = event_sink
        self._items: Dict[str, FailedItem] = {}
        self._lock = threading.RLock()

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _log(self, item: FailedItem, event: str, detail: str) -> None:
        item.history.append(
            {"at": self._clock().isoformat(), "event": event, "detail": detail}
        )

    def backoff_seconds(self, attempts: int) -> int:
        """Deterministic exponential backoff for the given attempt count."""
        if attempts <= 0:
            return 0
        return self._base * (2 ** (attempts - 1))

    def capture(
        self,
        kind: str,
        payload: Mapping[str, Any],
        *,
        error: str = "",
        max_attempts: int = 3,
    ) -> FailedItem:
        if max_attempts <= 0:
            raise RecoveryError("max_attempts must be positive")
        with self._lock:
            iid = koreid.mint(
                "DLQ",
                "OPS",
                {"kind": kind, "payload": dict(payload), "n": len(self._items) + 1},
            )
            item = FailedItem(
                id=iid,
                kind=kind,
                payload=dict(payload),
                max_attempts=int(max_attempts),
                last_error=error,
            )
            self._log(item, "captured", error)
            self._items[iid] = item
            self._emit("ops.recovery.captured", {"id": iid, "kind": kind})
            return item

    def get(self, item_id: str) -> FailedItem:
        try:
            return self._items[item_id]
        except KeyError as exc:  # noqa: BLE001
            raise RecoveryError(f"unknown recovery item: {item_id!r}") from exc

    def retry(
        self, item_id: str, handler: Callable[[Mapping[str, Any]], None]
    ) -> FailedItem:
        """Attempt the item once via ``handler``; recover, re-queue or dead-letter."""
        with self._lock:
            item = self.get(item_id)
            if item.status in ("RECOVERED", "DEAD"):
                raise RecoveryError(
                    f"item {item_id} is terminal ({item.status}); use replay"
                )
            item.attempts += 1
            item.status = "RETRYING"
        try:
            handler(dict(item.payload))
        except (
            Exception
        ) as exc:  # noqa: BLE001 - recovery must capture any handler error
            with self._lock:
                item.last_error = str(exc)
                if item.attempts >= item.max_attempts:
                    item.status = "DEAD"
                    self._log(item, "dead-lettered", str(exc))
                    self._emit(
                        "ops.recovery.deadletter",
                        {"id": item.id, "attempts": item.attempts, "error": str(exc)},
                    )
                else:
                    item.status = "PENDING"
                    self._log(
                        item,
                        "retry-failed",
                        f"{exc} (next backoff {self.backoff_seconds(item.attempts)}s)",
                    )
                return item
        with self._lock:
            item.status = "RECOVERED"
            item.last_error = ""
            self._log(item, "recovered", f"after {item.attempts} attempt(s)")
            self._emit(
                "ops.recovery.recovered", {"id": item.id, "attempts": item.attempts}
            )
            return item

    def replay(
        self, item_id: str, handler: Callable[[Mapping[str, Any]], None]
    ) -> FailedItem:
        """Force a replay of any item (including DEAD/RECOVERED)."""
        with self._lock:
            item = self.get(item_id)
            item.attempts += 1
            item.status = "RETRYING"
        try:
            handler(dict(item.payload))
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                item.last_error = str(exc)
                item.status = "DEAD"
                self._log(item, "replay-failed", str(exc))
                return item
        with self._lock:
            item.status = "RECOVERED"
            item.last_error = ""
            self._log(item, "replay-recovered", f"attempt {item.attempts}")
            self._emit("ops.recovery.replayed", {"id": item.id})
            return item

    def dead_letters(self) -> List[FailedItem]:
        return [i for i in self._items.values() if i.status == "DEAD"]

    def all(self) -> List[FailedItem]:
        return list(self._items.values())


# ============================================== #47 migration & rollback control plane
_MIG_STATES = ("PLANNED", "ACTIVE", "ROLLED_BACK", "COMPLETED")


@dataclass
class Migration:
    id: str
    name: str
    old_target: str
    new_target: str
    stages: Tuple[int, ...]  # ascending new-traffic weights 0..100
    fallback_target: Optional[str]
    status: str = "PLANNED"
    stage_index: int = -1  # -1 = not started (0% to new)
    fallback_active: bool = False
    history: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def current_weight(self) -> int:
        if self.status == "ROLLED_BACK":
            return 0
        if self.status == "COMPLETED":
            return 100
        if self.stage_index < 0:
            return 0
        return self.stages[self.stage_index]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "old_target": self.old_target,
            "new_target": self.new_target,
            "stages": list(self.stages),
            "fallback_target": self.fallback_target,
            "status": self.status,
            "stage_index": self.stage_index,
            "current_weight": self.current_weight,
            "fallback_active": self.fallback_active,
            "history": list(self.history),
        }


class MigrationControlPlane:
    """Traffic shifting, fallback routing, rollback & progressive activation (#47).

    A migration declares an ascending stage schedule of new-target traffic weights.
    ``route(key)`` deterministically assigns a routing key to old/new via a stable
    hash so activation is progressive and reproducible.  Rollback instantly returns
    all traffic to the old target; an active fallback overrides to the fallback
    target (backward-compatibility during rollout).
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock
        self._sink = event_sink
        self._migrations: Dict[str, Migration] = {}
        self._lock = threading.RLock()

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _log(self, m: Migration, event: str, detail: str) -> None:
        m.history.append(
            {"at": self._clock().isoformat(), "event": event, "detail": detail}
        )

    def create(
        self,
        *,
        name: str,
        old_target: str,
        new_target: str,
        stages: Sequence[int],
        fallback_target: Optional[str] = None,
    ) -> Migration:
        if not name or not old_target or not new_target:
            raise MigrationError("name, old_target and new_target are required")
        stg = tuple(int(s) for s in stages)
        if not stg:
            raise MigrationError("at least one stage weight is required")
        prev = -1
        for s in stg:
            if not (0 <= s <= 100):
                raise MigrationError(f"stage weight out of range 0..100: {s}")
            if s <= prev:
                raise MigrationError("stage weights must be strictly ascending")
            prev = s
        if stg[-1] != 100:
            raise MigrationError("final stage must reach 100 for completion")
        with self._lock:
            mid = koreid.mint(
                "MIG",
                "OPS",
                {
                    "name": name,
                    "old": old_target,
                    "new": new_target,
                    "stages": list(stg),
                },
            )
            m = Migration(
                id=mid,
                name=name,
                old_target=old_target,
                new_target=new_target,
                stages=stg,
                fallback_target=fallback_target,
            )
            self._log(m, "created", f"{len(stg)} stages")
            self._migrations[mid] = m
            self._emit("ops.migration.created", {"id": mid, "name": name})
            return m

    def get(self, migration_id: str) -> Migration:
        try:
            return self._migrations[migration_id]
        except KeyError as exc:  # noqa: BLE001
            raise MigrationError(f"unknown migration: {migration_id!r}") from exc

    def advance(self, migration_id: str) -> Migration:
        with self._lock:
            m = self.get(migration_id)
            if m.status in ("ROLLED_BACK", "COMPLETED"):
                raise MigrationError(
                    f"migration {m.id} is terminal ({m.status}); cannot advance"
                )
            m.stage_index += 1
            m.status = "ACTIVE"
            if m.stage_index >= len(m.stages) - 1:
                m.stage_index = len(m.stages) - 1
                m.status = "COMPLETED"
            self._log(m, "advanced", f"stage {m.stage_index} -> {m.current_weight}%")
            self._emit(
                "ops.migration.advanced",
                {"id": m.id, "weight": m.current_weight, "status": m.status},
            )
            return m

    def rollback(self, migration_id: str, reason: str) -> Migration:
        if not reason:
            raise MigrationError("rollback reason is required")
        with self._lock:
            m = self.get(migration_id)
            m.status = "ROLLED_BACK"
            self._log(m, "rolled-back", reason)
            self._emit("ops.migration.rolledback", {"id": m.id, "reason": reason})
            return m

    def set_fallback(self, migration_id: str, active: bool) -> Migration:
        with self._lock:
            m = self.get(migration_id)
            if active and not m.fallback_target:
                raise MigrationError(
                    f"migration {m.id} has no fallback_target configured"
                )
            m.fallback_active = bool(active)
            self._log(m, "fallback", f"active={m.fallback_active}")
            return m

    @staticmethod
    def _bucket(key: str) -> int:
        # Stable deterministic 0..99 bucket from a KoreID content hash of the key.
        kid = koreid.mint("ROUTE", "OPS", {"key": key})
        return int(kid[-4:], 16) % 100

    def route(self, migration_id: str, key: str) -> Dict[str, Any]:
        m = self.get(migration_id)
        if m.fallback_active and m.fallback_target:
            return {"target": m.fallback_target, "reason": "fallback-active"}
        if m.status == "ROLLED_BACK":
            return {"target": m.old_target, "reason": "rolled-back"}
        bucket = self._bucket(key)
        if bucket < m.current_weight:
            return {
                "target": m.new_target,
                "reason": f"bucket {bucket} < {m.current_weight}%",
            }
        return {
            "target": m.old_target,
            "reason": f"bucket {bucket} >= {m.current_weight}%",
        }

    def all(self) -> List[Migration]:
        return sorted(self._migrations.values(), key=lambda x: x.name)


# ================================================= #48 payment evidence generation
class PaymentEvidenceGenerator:
    """Immutable, double-anchored payment evidence packs (#48).

    Records the settlement proof, traceability events and audit artifacts for a
    ``correlationId`` into a KoreID-anchored :class:`AuditStore`, then assembles a
    signed :class:`EvidencePack` whose manifest hash provides the second anchor.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        audit_store: Optional[AuditStore] = None,
    ) -> None:
        self._clock = clock
        self.audit = audit_store or AuditStore(clock=clock)

    def generate(
        self,
        correlation_id: str,
        *,
        settlement_proof: Mapping[str, Any],
        traceability: Sequence[Mapping[str, Any]] = (),
        artifacts: Sequence[Mapping[str, Any]] = (),
        redact_keys: Sequence[str] = (),
    ) -> Dict[str, Any]:
        if not correlation_id:
            raise OpsError("correlation_id is required")
        if not settlement_proof:
            raise OpsError("settlement_proof is required for payment evidence")
        self.audit.record("settlement_proof", correlation_id, dict(settlement_proof))
        for i, ev in enumerate(traceability):
            self.audit.record(
                f"traceability", correlation_id, {"seq": i + 1, **dict(ev)}
            )
        for i, art in enumerate(artifacts):
            self.audit.record("artifact", correlation_id, {"seq": i + 1, **dict(art)})
        pack: EvidencePack = self.audit.build_pack(
            correlation_id, redact_keys=redact_keys
        )
        d = pack.as_dict()
        d["double_anchored"] = {
            "content_anchor": pack.id,  # KoreID content anchor
            "manifest_hash": pack.manifest_hash,  # SHA-256 manifest anchor
        }
        d["verified"] = pack.verify()
        # Truth labels (canonical payment-truth doctrine): the pack anchors
        # whatever settlement_proof the CALLER supplied — it authenticates
        # integrity of the bundle, not the truth of the settlement claim.
        # Nothing here verifies rail settlement, destination posting, or
        # beneficiary credit, so those flags stay explicitly False and no
        # evidence class is asserted.
        d["provenance"] = "caller-supplied-unverified"
        d["sourceAuthenticityVerified"] = False
        d["settlementVerified"] = False
        d["beneficiaryCreditVerified"] = False
        d["canonicalEvidenceClass"] = None
        return d


# ================================================= #49 regulatory reporting engine
class ReportType(str, Enum):
    TREASURY = "TREASURY"
    SETTLEMENT = "SETTLEMENT"
    LIQUIDITY = "LIQUIDITY"
    COMPLIANCE = "COMPLIANCE"

    @classmethod
    def coerce(cls, value: "ReportType | str") -> "ReportType":
        if isinstance(value, ReportType):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise ReportError(f"unknown report type: {value!r}") from exc


@dataclass(frozen=True)
class RegulatoryReport:
    id: str
    report_type: ReportType
    period: str
    generated_at: datetime
    row_count: int
    summary: Mapping[str, Any]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "report_type": self.report_type.value,
            "period": self.period,
            "generated_at": self.generated_at.isoformat(),
            "row_count": self.row_count,
            "summary": dict(self.summary),
        }


class RegulatoryReportingEngine:
    """Automated treasury/settlement/liquidity/compliance reporting (#49).

    Aggregates supplied, source-of-truth rows (never fabricated) into a deterministic
    report keyed by an anchored id.  Rows carry ``amount``/``currency`` and optional
    ``category``; the summary reports totals + counts by currency and by category.
    """

    def __init__(self, *, clock: Callable[[], datetime] = _utcnow) -> None:
        self._clock = clock

    def generate(
        self,
        report_type: "ReportType | str",
        period: str,
        rows: Sequence[Mapping[str, Any]],
    ) -> RegulatoryReport:
        rt = ReportType.coerce(report_type)
        if not period:
            raise ReportError("period is required")
        by_currency: Dict[str, Dict[str, Any]] = {}
        by_category: Dict[str, Dict[str, Any]] = {}
        grand_total = Decimal(0)
        for row in rows:
            amount = _money(row.get("amount", "0"), field_name="row.amount")
            currency = str(row.get("currency", "")).upper() or "UNKNOWN"
            category = str(row.get("category", "")).upper() or "UNCATEGORISED"
            grand_total += amount
            cur = by_currency.setdefault(currency, {"total": Decimal(0), "count": 0})
            cur["total"] += amount
            cur["count"] += 1
            cat = by_category.setdefault(category, {"total": Decimal(0), "count": 0})
            cat["total"] += amount
            cat["count"] += 1
        summary = {
            "grand_total": str(grand_total),
            "by_currency": {
                k: {"total": str(v["total"]), "count": v["count"]}
                for k, v in sorted(by_currency.items())
            },
            "by_category": {
                k: {"total": str(v["total"]), "count": v["count"]}
                for k, v in sorted(by_category.items())
            },
        }
        generated_at = self._clock()
        rid = koreid.mint(
            "REG",
            "REPORT",
            {
                "type": rt.value,
                "period": period,
                "summary": summary,
                "at": generated_at.isoformat(),
            },
        )
        return RegulatoryReport(
            id=rid,
            report_type=rt,
            period=period,
            generated_at=generated_at,
            row_count=len(rows),
            summary=summary,
        )


# ============================================ #50 operational readiness & runbooks
@dataclass(frozen=True)
class Runbook:
    id: str
    name: str
    owner: str
    steps: Tuple[str, ...]
    controls: Tuple[str, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "owner": self.owner,
            "steps": list(self.steps),
            "controls": list(self.controls),
        }


@dataclass(frozen=True)
class ReadinessCheck:
    control: str
    status: str  # PASS / FAIL / NA
    detail: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"control": self.control, "status": self.status, "detail": self.detail}


@dataclass(frozen=True)
class ReadinessAssessment:
    id: str
    service: str
    assessed_at: datetime
    checks: Tuple[ReadinessCheck, ...]
    score: int  # 0..100 over non-NA checks
    ready: bool

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "service": self.service,
            "assessed_at": self.assessed_at.isoformat(),
            "checks": [c.as_dict() for c in self.checks],
            "score": self.score,
            "ready": self.ready,
            "verdict": "READY" if self.ready else "NOT_READY",
        }


_CHECK_STATES = ("PASS", "FAIL", "NA")


class OperationalReadinessPlatform:
    """Runbooks, controls matrix & production-readiness assessments (#50)."""

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        threshold: int = 100,
    ) -> None:
        self._clock = clock
        if not (0 <= threshold <= 100):
            raise ReadinessError("threshold must be 0..100")
        self._threshold = threshold
        self._runbooks: Dict[str, Runbook] = {}
        self._controls: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()

    # -- runbooks ----------------------------------------------------------
    def register_runbook(
        self,
        *,
        name: str,
        owner: str,
        steps: Sequence[str],
        controls: Sequence[str] = (),
    ) -> Runbook:
        if not name or not owner:
            raise ReadinessError("runbook name and owner are required")
        if not steps:
            raise ReadinessError("a runbook requires at least one step")
        with self._lock:
            rid = koreid.mint(
                "RUNBK", "OPS", {"name": name, "owner": owner, "steps": list(steps)}
            )
            rb = Runbook(
                id=rid,
                name=name,
                owner=owner,
                steps=tuple(steps),
                controls=tuple(controls),
            )
            self._runbooks[rid] = rb
            return rb

    def get_runbook(self, runbook_id: str) -> Runbook:
        try:
            return self._runbooks[runbook_id]
        except KeyError as exc:  # noqa: BLE001
            raise ReadinessError(f"unknown runbook: {runbook_id!r}") from exc

    def runbooks(self) -> List[Runbook]:
        return sorted(self._runbooks.values(), key=lambda r: r.name)

    # -- controls matrix ---------------------------------------------------
    def add_control(
        self, control_id: str, *, description: str, owner: str
    ) -> Dict[str, Any]:
        if not control_id:
            raise ReadinessError("control_id is required")
        with self._lock:
            entry = {
                "control_id": control_id,
                "description": description,
                "owner": owner,
            }
            self._controls[control_id] = entry
            return dict(entry)

    def controls_matrix(self) -> List[Dict[str, Any]]:
        return [
            dict(v)
            for v in sorted(self._controls.values(), key=lambda c: c["control_id"])
        ]

    # -- readiness assessment ---------------------------------------------
    def assess(
        self, service: str, checks: Sequence[Mapping[str, Any]]
    ) -> ReadinessAssessment:
        if not service:
            raise ReadinessError("service is required")
        if not checks:
            raise ReadinessError("at least one readiness check is required")
        prepared: List[ReadinessCheck] = []
        passed = 0
        scored = 0
        any_fail = False
        for c in checks:
            status = str(c.get("status", "")).strip().upper()
            if status not in _CHECK_STATES:
                raise ReadinessError(
                    f"invalid check status {status!r}; expected {_CHECK_STATES}"
                )
            prepared.append(
                ReadinessCheck(
                    control=str(c.get("control", "")),
                    status=status,
                    detail=str(c.get("detail", "")),
                )
            )
            if status == "PASS":
                passed += 1
                scored += 1
            elif status == "FAIL":
                any_fail = True
                scored += 1
        score = int(round((passed / scored) * 100)) if scored else 100
        ready = (not any_fail) and score >= self._threshold
        assessed_at = self._clock()
        aid = koreid.mint(
            "READY",
            "OPS",
            {
                "service": service,
                "score": score,
                "checks": [c.as_dict() for c in prepared],
                "at": assessed_at.isoformat(),
            },
        )
        return ReadinessAssessment(
            id=aid,
            service=service,
            assessed_at=assessed_at,
            checks=tuple(prepared),
            score=score,
            ready=ready,
        )


# ================================================================= facade engine
class ReconciliationOpsEngine:
    """High-level façade wiring the reconciliation & ops components together.

    A shared clock and audit store are threaded through the telemetry and
    evidence services so a single correlation id is traceable end to end.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
        amount_tolerance: Any = "0",
    ) -> None:
        self._audit = AuditStore(clock=clock, event_sink=event_sink)
        self.reconciliation = FiveLayerReconciliationEngine(
            amount_tolerance=amount_tolerance
        )
        self.workbench = ExceptionWorkbench(clock=clock, event_sink=event_sink)
        self.resolver = AutomatedBreakResolver()
        self.fabric = TreasuryEventFabric(clock=clock)
        self.telemetry = TelemetryPlatform(clock=clock, audit_store=self._audit)
        self.recovery = RecoveryFramework(clock=clock, event_sink=event_sink)
        self.migration = MigrationControlPlane(clock=clock, event_sink=event_sink)
        self.evidence = PaymentEvidenceGenerator(clock=clock, audit_store=self._audit)
        self.reporting = RegulatoryReportingEngine(clock=clock)
        self.readiness = OperationalReadinessPlatform(clock=clock)

    def reconcile_and_open_cases(
        self,
        scope: str,
        layers: Mapping[Any, Sequence[Mapping[str, Any]]],
        *,
        severity: "Severity | str" = Severity.MEDIUM,
    ) -> Dict[str, Any]:
        """Reconcile then open an exception case for every break (#41 -> #42)."""
        result = self.reconciliation.reconcile(scope, layers)
        cases = [self.workbench.from_break(b, severity=severity) for b in result.breaks]
        return {
            "reconciliation": result.as_dict(),
            "cases_opened": [c.id for c in cases],
        }
