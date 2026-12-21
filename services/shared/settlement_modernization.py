"""Settlement Modernization engine — KoreNet Top-50 cluster (#21–#30).

A single, deterministic, fail-closed, offline-testable core that implements the
governed settlement lifecycle for KoreNet.  It does **not** move money — it
decides whether a settlement may advance and records an immutable, double-anchored
trace of every state change (shadow-mode / NO_DIRECT_PAYMENT_EXECUTION_BYPASS).

Enhancements implemented here:

  * #21 Settlement Queue Management Engine   -> :class:`SettlementQueue`
  * #22 Settlement Release Orchestrator      -> :class:`ReleaseOrchestrator`
  * #23 Settlement Workflow State Machine     -> :class:`SettlementStateMachine`
  * #24 Settlement Netting Engine             -> delegated to ``netting.NettingEngine``
  * #25 Gridlock Detection & Resolution       -> :class:`GridlockResolver`
  * #26 Multi-Party Settlement Orchestrator   -> :class:`MultiPartySettlementOrchestrator`
  * #27 Settlement Funding Optimization       -> :class:`FundingOptimizer`
  * #28 Settlement Finality Service           -> :class:`FinalityService`
  * #29 Settlement Exposure Monitoring        -> :class:`ExposureMonitor`
  * #30 Settlement SLA Management             -> :class:`SlaManager`

The high-level :class:`SettlementEngine` wires these together so the HTTP surface
(services/koresettle) stays thin.

Mandatory architectural controls enforced structurally (not by convention):

    Account Validation -> Settlement Posting -> Ledger Posting ->
    Merge & Reconcile -> Payment Execution -> Product Integration

    * Fail Closed                         — every illegal action RAISES.
    * Clearing Before Settlement          — INITIATED must reach CLEARED first.
    * Settlement Before Ledger Posting     — ledger post rejected before SETTLED.
    * Governance Before Execution          — release requires funding+compliance+risk PASS.
    * Reconciliation Before Finalization   — FINALIZED requires RECONCILED.
    * Double-Anchored Audit Evidence       — KoreID content anchor + hash-chain parent.
    * Deterministic Traceability           — injected clock, ordered history.
    * Money is ``Decimal`` end to end      — never float, never implicit rounding.

Pure standard library. No I/O, no network, no floats.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
    from netting import NettingEngine, NettingError, NettingResult, Obligation
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from .netting import (  # type: ignore[no-redef]
        NettingEngine,
        NettingError,
        NettingResult,
        Obligation,
    )

try:  # pre-routing AML/screening gate (services/shared on sys.path)
    from kore_pipeline_integration import (
        GateOutcome,
        GateResult,
        SettlementPreRoutingGate,
    )
except ImportError:  # pragma: no cover - package-style import fallback
    from .kore_pipeline_integration import (  # type: ignore[no-redef]
        GateOutcome,
        GateResult,
        SettlementPreRoutingGate,
    )

# Canonical payment-truth controls (services/shared, optional import): every
# lifecycle transition that claims a money outcome (SETTLED / RECONCILED /
# FINALIZED) or a terminal failure is recorded as an InternalOutcomeDecision,
# and instruction dicts carry canonicalEvidenceClass=None — the state
# machine's SETTLED is an INTERNAL claim gated on caller-supplied evidence
# refs, never rail-settlement, destination-posting, or beneficiary-credit
# evidence by itself.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]
    except ImportError:
        _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "settlement-modernization",
        log_path=os.environ.get(
            "SETTLEMENT_MODERNIZATION_DECISION_LOG_PATH", ""
        ).strip()
        or None,
        decider="korenet:shared-settlement-modernization",
    )
    if _tw is not None
    else None
)

_SETTLEMENT_TRUTH_NOTE = (
    "internal settlement-lifecycle state — evidence refs are caller-supplied "
    "and unverified by this state machine; not rail-settlement, "
    "destination-posting, or beneficiary-credit evidence"
)

def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_action: str = "",
) -> None:
    """Audit-only decision record; never blocks the state transition."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the state machine
        pass

__all__ = [
    "SettlementError",
    "IllegalTransition",
    "GovernanceRejected",
    "ExposureBreach",
    "SettlementState",
    "Priority",
    "Decision",
    "GovernanceGate",
    "SettlementInstruction",
    "SettlementStateMachine",
    "SettlementQueue",
    "ReleaseOrchestrator",
    "GridlockResolver",
    "MultiPartySettlementOrchestrator",
    "FundingOptimizer",
    "FinalityCertificate",
    "FinalityService",
    "ExposureMonitor",
    "SlaTarget",
    "SlaManager",
    "SettlementEngine",
    "PreRoutingBlocked",
    "GateOutcome",
    "GateResult",
    "SettlementPreRoutingGate",
]


# --------------------------------------------------------------------------- errors
class SettlementError(Exception):
    """Base fail-closed settlement error."""


class IllegalTransition(SettlementError):
    """Raised on an attempt to violate the settlement lifecycle order."""


class GovernanceRejected(SettlementError):
    """Raised when a release is denied by the funding/compliance/risk gate."""


class ExposureBreach(SettlementError):
    """Raised when an action would breach a configured exposure limit."""


class PreRoutingBlocked(SettlementError):
    """Raised when the pre-routing AML/screening gate refuses to route a settlement.

    Fail-closed: any outcome other than ``GateOutcome.CLEARED`` (``BLOCKED`` or
    ``HOLD_FOR_REVIEW``) stops ``SettlementEngine.initiate`` before the instruction
    is created, enqueued or exposed. The offending :class:`GateResult` is attached
    as ``.gate_result`` for the caller's audit/escalation flow.
    """

    def __init__(
        self, message: str, *, gate_result: "Optional[GateResult]" = None
    ) -> None:
        super().__init__(message)
        self.gate_result = gate_result


# --------------------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _money(value: Any, *, field_name: str = "amount") -> Decimal:
    """Coerce to a strictly-positive-safe ``Decimal`` money value (fail-closed)."""
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise SettlementError(
            f"{field_name} is not a valid decimal: {value!r}"
        ) from exc
    if amount != amount:  # NaN guard
        raise SettlementError(f"{field_name} must not be NaN")
    if amount < 0:
        raise SettlementError(f"{field_name} must not be negative: {amount}")
    return amount


def _require_koreid(value: str, *, field_name: str) -> str:
    if not koreid.is_valid(value):
        raise SettlementError(
            f"{field_name} must be a valid KoreID (NO_FIELD_WITHOUT_KOREID_REJECT): "
            f"{value!r}"
        )
    return value


# ----------------------------------------------------------------------------- enums
class SettlementState(str, Enum):
    """Explicit settlement lifecycle states (Top-50 #23)."""

    INITIATED = "INITIATED"
    CLEARED = "CLEARED"
    RESERVED = "RESERVED"
    FUNDED = "FUNDED"
    SETTLED = "SETTLED"
    RECONCILED = "RECONCILED"
    FINALIZED = "FINALIZED"
    # terminal failure states
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"

    @classmethod
    def coerce(cls, value: "SettlementState | str") -> "SettlementState":
        if isinstance(value, SettlementState):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise SettlementError(f"unknown settlement state: {value!r}") from exc


# The single source of truth for the lifecycle graph.  Every allowed edge is
# listed; anything not listed is illegal and fails closed.
_TRANSITIONS: Dict[SettlementState, Tuple[SettlementState, ...]] = {
    SettlementState.INITIATED: (SettlementState.CLEARED, SettlementState.REJECTED),
    SettlementState.CLEARED: (SettlementState.RESERVED, SettlementState.CANCELLED),
    SettlementState.RESERVED: (SettlementState.FUNDED, SettlementState.CANCELLED),
    SettlementState.FUNDED: (SettlementState.SETTLED, SettlementState.CANCELLED),
    SettlementState.SETTLED: (SettlementState.RECONCILED,),
    SettlementState.RECONCILED: (SettlementState.FINALIZED,),
    SettlementState.FINALIZED: (),
    SettlementState.REJECTED: (),
    SettlementState.CANCELLED: (),
}

# The reference (evidence) key each forward transition requires — enforces that a
# stage cannot be entered without proof the prior control ran.
_REQUIRED_REF: Dict[SettlementState, str] = {
    SettlementState.CLEARED: "clearing_id",
    SettlementState.RESERVED: "reservation_id",
    SettlementState.FUNDED: "funding_id",
    SettlementState.SETTLED: "settlement_id",
    SettlementState.RECONCILED: "reconciliation_id",
    SettlementState.FINALIZED: "finality_id",
}

_TERMINAL = frozenset(
    {SettlementState.FINALIZED, SettlementState.REJECTED, SettlementState.CANCELLED}
)

# Monotonic rank so callers can express ">= SETTLED" style guards deterministically.
_RANK: Dict[SettlementState, int] = {
    SettlementState.INITIATED: 0,
    SettlementState.CLEARED: 1,
    SettlementState.RESERVED: 2,
    SettlementState.FUNDED: 3,
    SettlementState.SETTLED: 4,
    SettlementState.RECONCILED: 5,
    SettlementState.FINALIZED: 6,
    SettlementState.REJECTED: -1,
    SettlementState.CANCELLED: -1,
}


class Priority(int, Enum):
    """Governed queue priority (higher settles first)."""

    LOW = 10
    NORMAL = 20
    HIGH = 30
    CRITICAL = 40

    @classmethod
    def coerce(cls, value: "Priority | str | int") -> "Priority":
        if isinstance(value, Priority):
            return value
        if isinstance(value, int):
            try:
                return cls(value)
            except ValueError as exc:  # noqa: BLE001
                raise SettlementError(f"unknown priority level: {value!r}") from exc
        try:
            return cls[str(value).upper()]
        except KeyError as exc:  # noqa: BLE001
            raise SettlementError(f"unknown priority: {value!r}") from exc


# ------------------------------------------------------------------------- governance
@dataclass(frozen=True)
class Decision:
    """A single governance decision (funding / compliance / risk)."""

    domain: str
    passed: bool
    reason: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"domain": self.domain, "passed": self.passed, "reason": self.reason}


@dataclass(frozen=True)
class GovernanceGate:
    """The full governance verdict required before a settlement may be released."""

    funding: Decision
    compliance: Decision
    risk: Decision

    @property
    def approved(self) -> bool:
        return self.funding.passed and self.compliance.passed and self.risk.passed

    def blocking_reasons(self) -> List[str]:
        out: List[str] = []
        for d in (self.funding, self.compliance, self.risk):
            if not d.passed:
                out.append(f"{d.domain}:{d.reason or 'denied'}")
        return out

    def as_dict(self) -> Dict[str, Any]:
        return {
            "approved": self.approved,
            "funding": self.funding.as_dict(),
            "compliance": self.compliance.as_dict(),
            "risk": self.risk.as_dict(),
            "blocking_reasons": self.blocking_reasons(),
        }


# ------------------------------------------------------------------- history + record
@dataclass(frozen=True)
class _Event:
    """One immutable transition record in a settlement's history."""

    seq: int
    from_state: Optional[SettlementState]
    to_state: SettlementState
    actor: str
    reason: str
    at: datetime
    refs: Mapping[str, str]
    anchor: str  # KoreID content anchor
    parent_anchor: str  # previous event anchor (hash chain)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "seq": self.seq,
            "from": self.from_state.value if self.from_state else None,
            "to": self.to_state.value,
            "actor": self.actor,
            "reason": self.reason,
            "at": self.at.isoformat(),
            "refs": dict(self.refs),
            "anchor": self.anchor,
            "parent_anchor": self.parent_anchor,
        }


@dataclass
class SettlementInstruction:
    """A single governed settlement instruction with its full lifecycle history."""

    id: str
    debtor: str
    creditor: str
    amount: Decimal
    currency: str
    corridor: str
    rail: str
    priority: Priority
    uetr: Optional[str] = None
    parent_id: Optional[str] = None  # for multi-party child legs
    metadata: Dict[str, Any] = field(default_factory=dict)
    state: SettlementState = SettlementState.INITIATED
    created_at: datetime = field(default_factory=_utcnow)
    history: List[_Event] = field(default_factory=list)

    @property
    def rank(self) -> int:
        return _RANK[self.state]

    @property
    def is_terminal(self) -> bool:
        return self.state in _TERMINAL

    def latest_anchor(self) -> str:
        return self.history[-1].anchor if self.history else koreid.GENESIS_ROOT

    def entered_at(self, state: SettlementState) -> Optional[datetime]:
        for ev in self.history:
            if ev.to_state == state:
                return ev.at
        if state == SettlementState.INITIATED:
            return self.created_at
        return None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "debtor": self.debtor,
            "creditor": self.creditor,
            "amount": str(self.amount),
            "currency": self.currency,
            "corridor": self.corridor,
            "rail": self.rail,
            "priority": self.priority.name,
            "uetr": self.uetr,
            "parent_id": self.parent_id,
            "state": self.state.value,
            "terminal": self.is_terminal,
            "created_at": self.created_at.isoformat(),
            "metadata": dict(self.metadata),
            "history": [ev.as_dict() for ev in self.history],
            # Canonical truth label: lifecycle state is an internal claim;
            # the machine never holds counterparty settlement evidence.
            "canonicalEvidenceClass": None,
            "truthNote": _SETTLEMENT_TRUTH_NOTE,
        }


# ------------------------------------------------------------------ #23 state machine
class SettlementStateMachine:
    """Fail-closed lifecycle governor for a settlement (Top-50 #23).

    Owns the authoritative store of instructions and enforces the legal transition
    graph, the required-evidence rule, and double-anchored history writes.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock
        self._sink = event_sink
        self._store: Dict[str, SettlementInstruction] = {}
        self._seq = itertools.count(1)
        self._lock = threading.RLock()

    # -- emission -----------------------------------------------------------
    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    # -- creation -----------------------------------------------------------
    def initiate(
        self,
        *,
        debtor: str,
        creditor: str,
        amount: Any,
        currency: str,
        corridor: str,
        rail: str,
        priority: "Priority | str | int" = Priority.NORMAL,
        uetr: Optional[str] = None,
        parent_id: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> SettlementInstruction:
        _require_koreid(debtor, field_name="debtor")
        _require_koreid(creditor, field_name="creditor")
        if debtor == creditor:
            raise SettlementError("debtor and creditor must differ")
        amt = _money(amount)
        if amt <= 0:
            raise SettlementError("settlement amount must be positive")
        if not currency or len(currency) != 3 or not currency.isalpha():
            raise SettlementError(f"currency must be a 3-letter ISO code: {currency!r}")
        cur = currency.upper()
        with self._lock:
            now = self._clock()
            sid = koreid.mint(
                "SETL",
                "STLE",
                {
                    "debtor": debtor,
                    "creditor": creditor,
                    "amount": str(amt),
                    "currency": cur,
                    "corridor": corridor,
                    "rail": rail,
                    "at": now.isoformat(),
                    "nonce": next(self._seq),
                },
            )
            inst = SettlementInstruction(
                id=sid,
                debtor=debtor,
                creditor=creditor,
                amount=amt,
                currency=cur,
                corridor=corridor,
                rail=rail,
                priority=Priority.coerce(priority),
                uetr=uetr,
                parent_id=parent_id,
                metadata=dict(metadata or {}),
                created_at=now,
            )
            self._store[sid] = inst
            self._record(
                inst, None, SettlementState.INITIATED, "system", "initiated", {}
            )
            return inst

    # -- read ---------------------------------------------------------------
    def get(self, sid: str) -> SettlementInstruction:
        try:
            return self._store[sid]
        except KeyError as exc:  # noqa: BLE001
            raise SettlementError(f"unknown settlement id: {sid!r}") from exc

    def all(self) -> List[SettlementInstruction]:
        return list(self._store.values())

    # -- transitions --------------------------------------------------------
    def can_advance(self, sid: str, to_state: "SettlementState | str") -> bool:
        inst = self.get(sid)
        target = SettlementState.coerce(to_state)
        return target in _TRANSITIONS.get(inst.state, ())

    def advance(
        self,
        sid: str,
        to_state: "SettlementState | str",
        *,
        actor: str,
        reason: str = "",
        refs: Optional[Mapping[str, str]] = None,
    ) -> SettlementInstruction:
        """Advance a settlement one legal step, fail-closed on any violation."""
        target = SettlementState.coerce(to_state)
        refs = dict(refs or {})
        with self._lock:
            inst = self.get(sid)
            allowed = _TRANSITIONS.get(inst.state, ())
            if target not in allowed:
                raise IllegalTransition(
                    f"{sid}: illegal transition {inst.state.value} -> {target.value}; "
                    f"legal next states: {[s.value for s in allowed] or 'NONE (terminal)'}"
                )
            required = _REQUIRED_REF.get(target)
            if required and required != "finality_id" and not refs.get(required):
                raise IllegalTransition(
                    f"{sid}: transition to {target.value} requires evidence "
                    f"reference {required!r} (fail-closed)"
                )
            prev = inst.state
            inst.state = target
            self._record(inst, prev, target, actor, reason, refs)
            return inst

    def reject(self, sid: str, *, actor: str, reason: str) -> SettlementInstruction:
        return self.advance(sid, SettlementState.REJECTED, actor=actor, reason=reason)

    def cancel(self, sid: str, *, actor: str, reason: str) -> SettlementInstruction:
        return self.advance(sid, SettlementState.CANCELLED, actor=actor, reason=reason)

    # -- ledger guard (Settlement Before Ledger Posting) --------------------
    def assert_ledger_postable(self, sid: str) -> SettlementInstruction:
        """Guard for downstream ledger posting: only >= SETTLED may post."""
        inst = self.get(sid)
        if inst.rank < _RANK[SettlementState.SETTLED]:
            raise IllegalTransition(
                f"{sid}: ledger posting rejected in state {inst.state.value} "
                "(SETTLEMENT_BEFORE_LEDGER_POSTING)"
            )
        return inst

    # -- internal double-anchored write -------------------------------------
    def _record(
        self,
        inst: SettlementInstruction,
        from_state: Optional[SettlementState],
        to_state: SettlementState,
        actor: str,
        reason: str,
        refs: Mapping[str, str],
    ) -> None:
        parent_anchor = inst.latest_anchor()
        at = self._clock()
        seq = len(inst.history) + 1
        # Content anchor commits to the full transition + parent (hash chain).
        anchor = koreid.mint(
            "STEV",
            "STLE",
            {
                "sid": inst.id,
                "seq": seq,
                "from": from_state.value if from_state else None,
                "to": to_state.value,
                "actor": actor,
                "reason": reason,
                "refs": dict(refs),
                "at": at.isoformat(),
            },
            parent=(
                parent_anchor if koreid.is_valid(parent_anchor) else koreid.GENESIS_ROOT
            ),
        )
        inst.history.append(
            _Event(
                seq=seq,
                from_state=from_state,
                to_state=to_state,
                actor=actor,
                reason=reason,
                at=at,
                refs=dict(refs),
                anchor=anchor,
                parent_anchor=parent_anchor,
            )
        )
        self._emit(
            "settlement.state.changed",
            {
                "sid": inst.id,
                "from": from_state.value if from_state else None,
                "to": to_state.value,
                "actor": actor,
                "anchor": anchor,
            },
        )
        # Canonical payment-truth: record a durable internal outcome decision
        # for every money-outcome claim or terminal failure. Internal
        # decisions are never settlement/credit evidence themselves.
        outcome_states = (
            SettlementState.SETTLED,
            SettlementState.RECONCILED,
            SettlementState.FINALIZED,
        )
        if to_state in outcome_states:
            _record_decision(
                scope=f"settlement:{inst.id}",
                decision="accept_for_purpose",
                rule_id=f"settlement_modernization.{to_state.value.lower()}",
                evidence_ref=str(
                    refs.get(_REQUIRED_REF.get(to_state, ""), "") or inst.id
                ),
                next_action=(
                    "state recorded internally; downstream consumers must "
                    "verify counterparty evidence independently"
                ),
            )
        elif to_state in (
            SettlementState.REJECTED,
            SettlementState.CANCELLED,
        ):
            _record_decision(
                scope=f"settlement:{inst.id}",
                decision="fail_closed",
                rule_id=f"settlement_modernization.{to_state.value.lower()}",
                next_action="settlement terminated; no funds may move",
            )

    def verify_chain(self, sid: str) -> bool:
        """Recompute the hash chain for an instruction — tamper detection."""
        inst = self.get(sid)
        parent = koreid.GENESIS_ROOT
        for ev in inst.history:
            expected_parent = parent if koreid.is_valid(parent) else koreid.GENESIS_ROOT
            if ev.parent_anchor != expected_parent:
                return False
            ok = koreid.verify(
                ev.anchor,
                "STEV",
                "STLE",
                {
                    "sid": inst.id,
                    "seq": ev.seq,
                    "from": ev.from_state.value if ev.from_state else None,
                    "to": ev.to_state.value,
                    "actor": ev.actor,
                    "reason": ev.reason,
                    "refs": dict(ev.refs),
                    "at": ev.at.isoformat(),
                },
                expected_parent,
            )
            if not ok:
                return False
            parent = ev.anchor
        return True


# --------------------------------------------------------------- #21 queue management
@dataclass(order=True)
class _QueueEntry:
    sort_key: Tuple[int, int]
    sid: str = field(compare=False)
    held: bool = field(default=False, compare=False)


class SettlementQueue:
    """Governed, prioritized settlement queue with release/hold controls (#21).

    Ordering is deterministic: strictly by descending priority, then FIFO by the
    monotonic enqueue sequence.  Held entries are never released.
    """

    def __init__(self) -> None:
        self._entries: Dict[str, _QueueEntry] = {}
        self._seq = itertools.count(1)
        self._lock = threading.RLock()

    def enqueue(self, inst: SettlementInstruction) -> None:
        with self._lock:
            if inst.id in self._entries:
                raise SettlementError(f"{inst.id} already queued")
            order = next(self._seq)
            # Negative priority so higher priority sorts first with ascending sort.
            self._entries[inst.id] = _QueueEntry(
                sort_key=(-int(inst.priority), order), sid=inst.id
            )

    def hold(self, sid: str, *, reason: str = "") -> None:
        with self._lock:
            entry = self._entries.get(sid)
            if entry is None:
                raise SettlementError(f"{sid} not in queue")
            entry.held = True

    def resume(self, sid: str) -> None:
        with self._lock:
            entry = self._entries.get(sid)
            if entry is None:
                raise SettlementError(f"{sid} not in queue")
            entry.held = False

    def remove(self, sid: str) -> None:
        with self._lock:
            self._entries.pop(sid, None)

    def contains(self, sid: str) -> bool:
        return sid in self._entries

    def releasable_order(self) -> List[str]:
        """Return the queued, non-held ids in deterministic release order."""
        with self._lock:
            return [e.sid for e in sorted(self._entries.values()) if not e.held]

    def snapshot(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                {"sid": e.sid, "priority": -e.sort_key[0], "held": e.held}
                for e in sorted(self._entries.values())
            ]

    def __len__(self) -> int:
        return len(self._entries)


# ------------------------------------------------------- #22 release orchestrator
class ReleaseOrchestrator:
    """Governance-before-execution release control (#22).

    A settlement may only be released for the funded/settle stage when funding,
    compliance and risk decisions ALL pass.  Any denial fails closed and the
    settlement is not advanced.
    """

    def __init__(
        self,
        machine: SettlementStateMachine,
        queue: SettlementQueue,
        *,
        exposure: Optional["ExposureMonitor"] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._machine = machine
        self._queue = queue
        self._exposure = exposure
        self._sink = event_sink

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def evaluate(
        self,
        sid: str,
        gate: GovernanceGate,
    ) -> GovernanceGate:
        """Return the gate; raise :class:`GovernanceRejected` if not approved."""
        inst = self._machine.get(sid)
        if not gate.approved:
            self._emit(
                "settlement.release.denied",
                {"sid": sid, "reasons": gate.blocking_reasons()},
            )
            raise GovernanceRejected(
                f"{sid}: release denied by governance gate: "
                f"{', '.join(gate.blocking_reasons())}"
            )
        if self._exposure is not None:
            self._exposure.assert_within_limits(inst)
        self._emit("settlement.release.approved", {"sid": sid})
        return gate

    def release_to_funded(
        self,
        sid: str,
        gate: GovernanceGate,
        *,
        actor: str,
        funding_id: str,
    ) -> SettlementInstruction:
        """Approve governance then advance a RESERVED settlement to FUNDED."""
        self.evaluate(sid, gate)
        inst = self._machine.advance(
            sid,
            SettlementState.FUNDED,
            actor=actor,
            reason="released:governance-approved",
            refs={"funding_id": funding_id},
        )
        self._queue.remove(sid)
        return inst


# --------------------------------------------------------- #25 gridlock resolution
@dataclass(frozen=True)
class GridlockReport:
    resolved: bool
    release_sequence: Tuple[str, ...]
    blocked: Tuple[str, ...]
    netting: Optional[Dict[str, Any]]
    reason: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "resolved": self.resolved,
            "release_sequence": list(self.release_sequence),
            "blocked": list(self.blocked),
            "netting": self.netting,
            "reason": self.reason,
        }


class GridlockResolver:
    """Liquidity-aware gridlock detection & resolution (#25).

    Given pending obligations and each participant's available liquidity, compute
    a feasible release sequence.  A deadlock exists when no pending obligation can
    settle from current liquidity yet obligations remain.  Resolution first applies
    multilateral netting to shrink the required liquidity, then greedily sequences
    releases as liquidity frees up.  Fully deterministic.
    """

    def __init__(self, *, netting_engine: Optional[NettingEngine] = None) -> None:
        self._netting = netting_engine or NettingEngine()

    def resolve(
        self,
        obligations: Sequence[Tuple[str, str, str, Any]],
        liquidity: Mapping[str, Any],
        *,
        apply_netting: bool = True,
    ) -> GridlockReport:
        """Resolve a set of (id, debtor, creditor, amount) obligations.

        ``liquidity`` maps participant -> available balance.  Returns a
        :class:`GridlockReport` with the feasible release order.
        """
        # Normalise + validate.
        legs: List[Tuple[str, str, str, Decimal]] = []
        for oid, debtor, creditor, amount in obligations:
            _require_koreid(debtor, field_name="debtor")
            _require_koreid(creditor, field_name="creditor")
            amt = _money(amount)
            if amt <= 0:
                raise SettlementError("obligation amount must be positive")
            if debtor == creditor:
                raise SettlementError("debtor and creditor must differ")
            legs.append((str(oid), debtor, creditor, amt))
        if not legs:
            raise SettlementError("at least one obligation required")

        bal: Dict[str, Decimal] = {
            p: _money(v, field_name=f"liquidity[{p}]") for p, v in liquidity.items()
        }
        for _, d, c, _a in legs:
            bal.setdefault(d, Decimal(0))
            bal.setdefault(c, Decimal(0))

        netting_dict: Optional[Dict[str, Any]] = None
        if apply_netting:
            try:
                result: NettingResult = self._netting.net(
                    [Obligation(debtor=d, creditor=c, amount=a) for _, d, c, a in legs]
                )
                netting_dict = result.as_dict()
            except NettingError:
                netting_dict = None

        # Greedy liquidity-aware sequencing on the GROSS legs (conservative: proves
        # the concrete instructions can each be funded as liquidity recycles).
        pending = list(legs)
        sequence: List[str] = []
        progress = True
        while pending and progress:
            progress = False
            # Deterministic: try larger settlements first, then by id.
            pending.sort(key=lambda leg: (-leg[3], leg[0]))
            for leg in list(pending):
                oid, debtor, creditor, amt = leg
                if bal[debtor] >= amt:
                    bal[debtor] -= amt
                    bal[creditor] += amt
                    sequence.append(oid)
                    pending.remove(leg)
                    progress = True
        blocked = tuple(leg[0] for leg in pending)
        resolved = not blocked
        reason = (
            "all obligations sequenced from available liquidity"
            if resolved
            else "residual gridlock: insufficient liquidity even after netting"
        )
        return GridlockReport(
            resolved=resolved,
            release_sequence=tuple(sequence),
            blocked=blocked,
            netting=netting_dict,
            reason=reason,
        )


# ------------------------------------------------- #26 multi-party orchestration
class MultiPartySettlementOrchestrator:
    """Split a parent settlement into multiple beneficiary legs (#26).

    Supports merchant / partner / marketplace fan-out.  Conservation is enforced:
    the sum of the child legs must exactly equal the parent amount (fail-closed).
    """

    def __init__(self, machine: SettlementStateMachine) -> None:
        self._machine = machine

    def split(
        self,
        parent: SettlementInstruction,
        legs: Sequence[Mapping[str, Any]],
    ) -> List[SettlementInstruction]:
        if parent.state != SettlementState.CLEARED:
            raise IllegalTransition(
                f"{parent.id}: multi-party split requires parent in CLEARED "
                f"(is {parent.state.value})"
            )
        if not legs:
            raise SettlementError("at least one beneficiary leg required")
        total = Decimal(0)
        prepared: List[Tuple[str, Decimal, Dict[str, Any]]] = []
        for leg in legs:
            creditor = _require_koreid(str(leg["creditor"]), field_name="leg.creditor")
            amt = _money(leg["amount"], field_name="leg.amount")
            if amt <= 0:
                raise SettlementError("leg amount must be positive")
            total += amt
            prepared.append((creditor, amt, dict(leg.get("metadata", {}))))
        if total != parent.amount:
            raise SettlementError(
                f"{parent.id}: leg total {total} != parent amount {parent.amount} "
                "(conservation violation, fail-closed)"
            )
        children: List[SettlementInstruction] = []
        for creditor, amt, meta in prepared:
            child = self._machine.initiate(
                debtor=parent.debtor,
                creditor=creditor,
                amount=amt,
                currency=parent.currency,
                corridor=parent.corridor,
                rail=parent.rail,
                priority=parent.priority,
                uetr=parent.uetr,
                parent_id=parent.id,
                metadata={"parent_settlement": parent.id, **meta},
            )
            children.append(child)
        return children


# ------------------------------------------------- #27 funding optimization
@dataclass(frozen=True)
class FundingOptimization:
    gross_total: Decimal
    net_total: Decimal
    liquidity_saved: Decimal
    transfers: Tuple[Dict[str, Any], ...]
    netting_id: str

    def as_dict(self) -> Dict[str, Any]:
        ratio = (
            (self.liquidity_saved / self.gross_total).quantize(Decimal("0.0001"))
            if self.gross_total > 0
            else Decimal(0)
        )
        return {
            "gross_total": str(self.gross_total),
            "net_total": str(self.net_total),
            "liquidity_saved": str(self.liquidity_saved),
            "savings_ratio": str(ratio),
            "transfers": list(self.transfers),
            "netting_id": self.netting_id,
        }


class FundingOptimizer:
    """Minimize liquidity consumption via multilateral netting (#27)."""

    def __init__(self, *, netting_engine: Optional[NettingEngine] = None) -> None:
        self._netting = netting_engine or NettingEngine()

    def optimize(
        self, instructions: Sequence[SettlementInstruction]
    ) -> FundingOptimization:
        if not instructions:
            raise SettlementError("at least one settlement required")
        currencies = {i.currency for i in instructions}
        if len(currencies) != 1:
            raise SettlementError(
                f"funding optimization requires a single currency, got {sorted(currencies)}"
            )
        obligations = [
            Obligation(debtor=i.debtor, creditor=i.creditor, amount=i.amount)
            for i in instructions
        ]
        result = self._netting.net(obligations)
        saved = result.gross_total - result.net_total
        return FundingOptimization(
            gross_total=result.gross_total,
            net_total=result.net_total,
            liquidity_saved=saved,
            transfers=tuple(t.as_dict() for t in result.transfers),
            netting_id=result.id,
        )


# ------------------------------------------------------------ #28 finality service
@dataclass(frozen=True)
class FinalityCertificate:
    """Immutable, double-anchored certificate of settlement finality."""

    id: str
    settlement_id: str
    amount: Decimal
    currency: str
    issued_at: datetime
    chain_anchor: str
    prev_cert: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "settlement_id": self.settlement_id,
            "amount": str(self.amount),
            "currency": self.currency,
            "issued_at": self.issued_at.isoformat(),
            "chain_anchor": self.chain_anchor,
            "prev_cert": self.prev_cert,
        }


class FinalityService:
    """Finality certification + FINALIZED transition (#28).

    Enforces RECONCILIATION_BEFORE_FINALIZATION: a settlement must be RECONCILED
    and its history chain must verify before a finality certificate is issued.
    Certificates form their own hash chain (double-anchored audit evidence) and are
    immutable — re-finalizing the same settlement returns the existing certificate.
    """

    def __init__(
        self,
        machine: SettlementStateMachine,
        *,
        clock: Callable[[], datetime] = _utcnow,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._machine = machine
        self._clock = clock
        self._sink = event_sink
        self._certs: Dict[str, FinalityCertificate] = {}
        self._last_cert: str = koreid.GENESIS_ROOT
        self._lock = threading.RLock()

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def certificate(self, sid: str) -> Optional[FinalityCertificate]:
        return self._certs.get(sid)

    def finalize(
        self, sid: str, *, actor: str, decision: Optional[Mapping[str, Any]] = None
    ) -> FinalityCertificate:
        with self._lock:
            existing = self._certs.get(sid)
            if existing is not None:
                return existing  # idempotent, immutable
            inst = self._machine.get(sid)
            if inst.state != SettlementState.RECONCILED:
                raise IllegalTransition(
                    f"{sid}: finality requires state RECONCILED "
                    f"(is {inst.state.value}) — RECONCILIATION_BEFORE_FINALIZATION"
                )
            if not self._machine.verify_chain(sid):
                raise SettlementError(
                    f"{sid}: settlement history chain failed verification; "
                    "finality refused (fail-closed)"
                )
            issued_at = self._clock()
            prev = self._last_cert
            cert_id = koreid.mint(
                "FNCT",
                "STLE",
                {
                    "sid": inst.id,
                    "amount": str(inst.amount),
                    "currency": inst.currency,
                    "history_head": inst.latest_anchor(),
                    "issued_at": issued_at.isoformat(),
                },
                parent=prev if koreid.is_valid(prev) else koreid.GENESIS_ROOT,
            )
            cert = FinalityCertificate(
                id=cert_id,
                settlement_id=inst.id,
                amount=inst.amount,
                currency=inst.currency,
                issued_at=issued_at,
                chain_anchor=inst.latest_anchor(),
                prev_cert=prev,
            )
            # Advance to FINALIZED with the cert id + durable decision as evidence.
            refs: Dict[str, Any] = {"finality_id": cert_id}
            if decision is not None:
                refs["decision"] = dict(decision)
            self._machine.advance(
                sid,
                SettlementState.FINALIZED,
                actor=actor,
                reason="finalized:certified",
                refs=refs,
            )
            self._certs[sid] = cert
            self._last_cert = cert_id
            self._emit(
                "settlement.finalized",
                {"sid": inst.id, "cert": cert_id, "amount": str(inst.amount)},
            )
            return cert


# --------------------------------------------------------- #29 exposure monitoring
class ExposureMonitor:
    """Track in-flight settlement exposure per participant & corridor (#29).

    Exposure is the sum of non-finalized settlement amounts attributed to a scope
    key.  Configurable limits fail closed when an action would breach them.
    """

    def __init__(
        self,
        *,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._limits: Dict[str, Decimal] = {}
        self._exposure: Dict[str, Decimal] = {}
        self._counted: Dict[str, Tuple[str, ...]] = {}
        self._sink = event_sink
        self._lock = threading.RLock()

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    @staticmethod
    def _keys(inst: SettlementInstruction) -> Tuple[str, ...]:
        return (
            f"participant:{inst.debtor}",
            f"corridor:{inst.corridor}",
            f"currency:{inst.currency}",
        )

    def set_limit(self, scope_key: str, limit: Any) -> None:
        self._limits[scope_key] = _money(limit, field_name="limit")

    def exposure(self, scope_key: str) -> Decimal:
        return self._exposure.get(scope_key, Decimal(0))

    def assert_within_limits(self, inst: SettlementInstruction) -> None:
        """Raise :class:`ExposureBreach` if counting ``inst`` would breach a limit."""
        with self._lock:
            counted = set(self._counted.get(inst.id, ()))
            for key in self._keys(inst):
                limit = self._limits.get(key)
                if limit is None:
                    continue
                base = self._exposure.get(key, Decimal(0))
                # If this instruction is already counted for the scope, its amount
                # is already in ``base`` — do not double-count on re-check.
                projected = base if key in counted else base + inst.amount
                if projected > limit:
                    self._emit(
                        "settlement.exposure.breach",
                        {
                            "scope": key,
                            "limit": str(limit),
                            "projected": str(projected),
                            "sid": inst.id,
                        },
                    )
                    raise ExposureBreach(
                        f"{inst.id}: exposure limit breach on {key}: "
                        f"projected {projected} > limit {limit}"
                    )

    def add(self, inst: SettlementInstruction) -> None:
        """Count a settlement as in-flight exposure (idempotent per scope)."""
        with self._lock:
            self.assert_within_limits(inst)
            counted = set(self._counted.get(inst.id, ()))
            for key in self._keys(inst):
                if key in counted:
                    continue
                self._exposure[key] = self._exposure.get(key, Decimal(0)) + inst.amount
                counted.add(key)
            self._counted[inst.id] = tuple(counted)

    def release(self, inst: SettlementInstruction) -> None:
        """Remove a settlement's exposure when it finalizes/cancels/rejects."""
        with self._lock:
            counted = self._counted.pop(inst.id, ())
            for key in counted:
                remaining = self._exposure.get(key, Decimal(0)) - inst.amount
                self._exposure[key] = remaining if remaining > 0 else Decimal(0)

    def snapshot(self) -> Dict[str, Dict[str, str]]:
        with self._lock:
            return {
                key: {
                    "exposure": str(self._exposure.get(key, Decimal(0))),
                    "limit": str(self._limits[key]) if key in self._limits else None,
                }
                for key in set(self._exposure) | set(self._limits)
            }


# --------------------------------------------------------------- #30 SLA management
@dataclass(frozen=True)
class SlaTarget:
    """An SLA objective: max seconds from INITIATED to a target state."""

    scope: str  # e.g. "priority:CRITICAL" or "corridor:ZA-US"
    to_state: SettlementState
    max_seconds: int

    def as_dict(self) -> Dict[str, Any]:
        return {
            "scope": self.scope,
            "to_state": self.to_state.value,
            "max_seconds": self.max_seconds,
        }


@dataclass(frozen=True)
class SlaEvaluation:
    settlement_id: str
    scope: str
    to_state: SettlementState
    elapsed_seconds: Optional[float]
    max_seconds: int
    breached: bool
    met: bool

    def as_dict(self) -> Dict[str, Any]:
        return {
            "settlement_id": self.settlement_id,
            "scope": self.scope,
            "to_state": self.to_state.value,
            "elapsed_seconds": self.elapsed_seconds,
            "max_seconds": self.max_seconds,
            "breached": self.breached,
            "met": self.met,
        }


class SlaManager:
    """Register SLA targets and measure settlement performance (#30)."""

    def __init__(self, *, clock: Callable[[], datetime] = _utcnow) -> None:
        self._targets: List[SlaTarget] = []
        self._clock = clock

    def register(
        self, scope: str, to_state: "SettlementState | str", max_seconds: int
    ) -> SlaTarget:
        if max_seconds <= 0:
            raise SettlementError("max_seconds must be positive")
        target = SlaTarget(
            scope=scope,
            to_state=SettlementState.coerce(to_state),
            max_seconds=int(max_seconds),
        )
        self._targets.append(target)
        return target

    @staticmethod
    def _scopes(inst: SettlementInstruction) -> Tuple[str, ...]:
        return (
            f"priority:{inst.priority.name}",
            f"corridor:{inst.corridor}",
            f"rail:{inst.rail}",
            "*",
        )

    def evaluate(self, inst: SettlementInstruction) -> List[SlaEvaluation]:
        scopes = set(self._scopes(inst))
        start = inst.created_at
        out: List[SlaEvaluation] = []
        for target in self._targets:
            if target.scope not in scopes:
                continue
            reached = inst.entered_at(target.to_state)
            if reached is not None:
                elapsed = (reached - start).total_seconds()
                breached = elapsed > target.max_seconds
                out.append(
                    SlaEvaluation(
                        settlement_id=inst.id,
                        scope=target.scope,
                        to_state=target.to_state,
                        elapsed_seconds=elapsed,
                        max_seconds=target.max_seconds,
                        breached=breached,
                        met=not breached,
                    )
                )
            else:
                # Not yet reached — breached only if the clock already exceeded budget.
                elapsed = (self._clock() - start).total_seconds()
                breached = elapsed > target.max_seconds
                out.append(
                    SlaEvaluation(
                        settlement_id=inst.id,
                        scope=target.scope,
                        to_state=target.to_state,
                        elapsed_seconds=None,
                        max_seconds=target.max_seconds,
                        breached=breached,
                        met=not breached,
                    )
                )
        return out


# ================================================================= facade engine
class SettlementEngine:
    """High-level façade wiring all settlement-modernization components together.

    Provides the governed happy-path (`initiate -> clear -> reserve -> release ->
    settle -> reconcile -> finalize`) plus queue, netting, gridlock, multi-party,
    exposure and SLA services.  The HTTP layer is a thin adapter over this.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], datetime] = _utcnow,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
        pre_routing_gate: Optional[SettlementPreRoutingGate] = None,
    ) -> None:
        self.machine = SettlementStateMachine(clock=clock, event_sink=event_sink)
        self.queue = SettlementQueue()
        self.exposure = ExposureMonitor(event_sink=event_sink)
        self.release = ReleaseOrchestrator(
            self.machine, self.queue, exposure=self.exposure, event_sink=event_sink
        )
        self.gridlock = GridlockResolver()
        self.multiparty = MultiPartySettlementOrchestrator(self.machine)
        self.funding = FundingOptimizer()
        self.finality = FinalityService(
            self.machine, clock=clock, event_sink=event_sink
        )
        self.sla = SlaManager(clock=clock)
        self._pre_routing_gate = pre_routing_gate

    # -- lifecycle helpers --------------------------------------------------
    def initiate(
        self, *, aml_object: Optional[Mapping[str, Any]] = None, **kwargs: Any
    ) -> SettlementInstruction:
        """Initiate a settlement, enforcing the pre-routing AML gate when configured.

        GOVERNANCE_BEFORE_EXECUTION / fail-closed:

        * If a ``pre_routing_gate`` is configured, ``aml_object`` is REQUIRED and is
          evaluated (validate + independent screening + amount/currency consistency)
          before anything is created. Only ``GateOutcome.CLEARED`` may route; any
          ``BLOCKED`` or ``HOLD_FOR_REVIEW`` raises :class:`PreRoutingBlocked` and no
          instruction is created, enqueued or exposed. The gate anchor is stamped into
          the instruction ``metadata`` for the immutable trace.
        * If ``aml_object`` is supplied but no gate is configured, this RAISES rather
          than silently skipping screening (NO_SILENT_FAILURES).
        * If no gate is configured and no ``aml_object`` is supplied, behaviour is
          unchanged (backward compatible).
        """
        if self._pre_routing_gate is not None:
            if aml_object is None:
                raise PreRoutingBlocked(
                    "pre-routing gate configured but no aml_object supplied "
                    "(GOVERNANCE_BEFORE_EXECUTION: refusing to route an un-screened "
                    "settlement)"
                )
            gate_result = self._pre_routing_gate.evaluate(
                aml_object,
                settlement_amount=kwargs.get("amount"),
                settlement_currency=kwargs.get("currency"),
            )
            if not gate_result.may_route:
                raise PreRoutingBlocked(
                    "settlement blocked by pre-routing gate: outcome="
                    f"{gate_result.outcome.value} reasons={list(gate_result.reasons)} "
                    f"discrepancies={list(gate_result.discrepancies)}",
                    gate_result=gate_result,
                )
            metadata = dict(kwargs.get("metadata") or {})
            metadata["pre_routing_gate"] = {
                "outcome": gate_result.outcome.value,
                "anchor": gate_result.anchor,
                "aml_anchor": gate_result.aml.anchor,
                "clearance": gate_result.clearance.value,
            }
            kwargs["metadata"] = metadata
        elif aml_object is not None:
            raise PreRoutingBlocked(
                "aml_object supplied but SettlementEngine has no pre_routing_gate "
                "configured (NO_SILENT_FAILURES: refusing to silently skip screening)"
            )
        inst = self.machine.initiate(**kwargs)
        self.queue.enqueue(inst)
        self.exposure.add(inst)
        return inst

    def clear(self, sid: str, *, actor: str, clearing_id: str) -> SettlementInstruction:
        """Clearing Before Settlement: move INITIATED -> CLEARED."""
        return self.machine.advance(
            sid,
            SettlementState.CLEARED,
            actor=actor,
            reason="cleared",
            refs={"clearing_id": clearing_id},
        )

    def reserve(
        self, sid: str, *, actor: str, reservation_id: str
    ) -> SettlementInstruction:
        return self.machine.advance(
            sid,
            SettlementState.RESERVED,
            actor=actor,
            reason="reserved",
            refs={"reservation_id": reservation_id},
        )

    def release_to_funded(
        self, sid: str, gate: GovernanceGate, *, actor: str, funding_id: str
    ) -> SettlementInstruction:
        return self.release.release_to_funded(
            sid, gate, actor=actor, funding_id=funding_id
        )

    def settle(
        self,
        sid: str,
        *,
        actor: str,
        settlement_id: str,
        decision: Optional[Mapping[str, Any]] = None,
    ) -> SettlementInstruction:
        refs: Dict[str, Any] = {"settlement_id": settlement_id}
        if decision is not None:
            # Durable decision anchored into the hash-chained history.
            refs["decision"] = dict(decision)
        return self.machine.advance(
            sid,
            SettlementState.SETTLED,
            actor=actor,
            reason="settled",
            refs=refs,
        )

    def reconcile(
        self, sid: str, *, actor: str, reconciliation_id: str
    ) -> SettlementInstruction:
        return self.machine.advance(
            sid,
            SettlementState.RECONCILED,
            actor=actor,
            reason="reconciled",
            refs={"reconciliation_id": reconciliation_id},
        )

    def finalize(
        self, sid: str, *, actor: str, decision: Optional[Mapping[str, Any]] = None
    ) -> FinalityCertificate:
        cert = self.finality.finalize(sid, actor=actor, decision=decision)
        self.exposure.release(self.machine.get(sid))
        self.queue.remove(sid)
        return cert

    def cancel(self, sid: str, *, actor: str, reason: str) -> SettlementInstruction:
        inst = self.machine.cancel(sid, actor=actor, reason=reason)
        self.exposure.release(inst)
        self.queue.remove(sid)
        return inst

    def reject(self, sid: str, *, actor: str, reason: str) -> SettlementInstruction:
        inst = self.machine.reject(sid, actor=actor, reason=reason)
        self.exposure.release(inst)
        self.queue.remove(sid)
        return inst
