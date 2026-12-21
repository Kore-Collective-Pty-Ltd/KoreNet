"""
KoreNet Payment State Machine
Complete transaction lifecycle management with 30+ states and exception handling.
All transactions follow this lifecycle from CREATED to FINAL_SETTLED.
"""

import logging
from enum import Enum
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

logger = logging.getLogger("KoreNet.PaymentStateMachine")


class PaymentState(str, Enum):
    """All possible payment states in the KoreNet lifecycle."""

    # ── Normal lifecycle states ──
    CREATED = "CREATED"
    INGESTED = "INGESTED"
    UETR_ASSIGNED = "UETR_ASSIGNED"
    KORE_NOW_INTERCEPTED = "KORE_NOW_INTERCEPTED"
    AML_PRECHECK = "AML_PRECHECK"
    PEP_SCREEN = "PEP_SCREEN"
    SANCTIONS_CHECK = "SANCTIONS_CHECK"
    COMPLIANCE_PASS = "COMPLIANCE_PASS"
    ROUTER_SELECTION = "ROUTER_SELECTION"
    ROUTE_CONFIRMED = "ROUTE_CONFIRMED"
    INFINITY_READY = "INFINITY_READY"
    ESCROW_OPEN = "ESCROW_OPEN"
    ESCROW_LOCK = "ESCROW_LOCK"
    OMEGA_RELEASE_AUTHORIZED = "OMEGA_RELEASE_AUTHORIZED"
    PRESERTTLED = "PRESERTTLED"
    RAIL_DISPATCH = "RAIL_DISPATCH"
    RAIL_ACKNOWLEDGED = "RAIL_ACKNOWLEDGED"
    ATOMIC_SETTLEMENT = "ATOMIC_SETTLEMENT"
    LEDGER_DEBIT_POSTED = "LEDGER_DEBIT_POSTED"
    LEDGER_CREDIT_POSTED = "LEDGER_CREDIT_POSTED"
    LEDGER_MERGED = "LEDGER_MERGED"
    COMMON_LEDGER_SYNC = "COMMON_LEDGER_SYNC"
    RECONCILIATION_CONFIRMED = "RECONCILIATION_CONFIRMED"
    BANK_SLIP_REQUESTED = "BANK_SLIP_REQUESTED"
    BANK_SLIP_CAPTURED = "BANK_SLIP_CAPTURED"
    FINAL_RELEASE = "FINAL_RELEASE"
    FUNDS_VISIBLE = "FUNDS_VISIBLE"
    FUNDS_AVAILABLE = "FUNDS_AVAILABLE"
    FUNDS_SPENDABLE = "FUNDS_SPENDABLE"
    VISIBILITY_BROADCAST = "VISIBILITY_BROADCAST"
    PAYPACK_GENERATED = "PAYPACK_GENERATED"
    POST_SETTLEMENT_MONITORING = "POST_SETTLEMENT_MONITORING"
    FINAL_SETTLED = "FINAL_SETTLED"

    # ── Exception states ──
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    AML_REVIEW = "AML_REVIEW"
    SANCTIONS_REVIEW = "SANCTIONS_REVIEW"
    REPAIR_REQUIRED = "REPAIR_REQUIRED"
    UNRECOVERABLE = "UNRECOVERABLE"
    SLIP_MISSING = "SLIP_MISSING"


EXCEPTION_STATES: Set[PaymentState] = {
    PaymentState.FAILED,
    PaymentState.BLOCKED,
    PaymentState.AML_REVIEW,
    PaymentState.SANCTIONS_REVIEW,
    PaymentState.REPAIR_REQUIRED,
    PaymentState.UNRECOVERABLE,
    PaymentState.SLIP_MISSING,
}

TERMINAL_STATES: Set[PaymentState] = {
    PaymentState.FINAL_SETTLED,
    PaymentState.FAILED,
    PaymentState.UNRECOVERABLE,
}

# Valid state transitions: source -> set of allowed targets
_TRANSITIONS: Dict[PaymentState, Set[PaymentState]] = {
    PaymentState.CREATED: {PaymentState.INGESTED, PaymentState.FAILED},
    PaymentState.INGESTED: {PaymentState.UETR_ASSIGNED, PaymentState.FAILED},
    PaymentState.UETR_ASSIGNED: {PaymentState.KORE_NOW_INTERCEPTED, PaymentState.FAILED},
    PaymentState.KORE_NOW_INTERCEPTED: {PaymentState.AML_PRECHECK, PaymentState.FAILED},
    PaymentState.AML_PRECHECK: {
        PaymentState.PEP_SCREEN,
        PaymentState.AML_REVIEW,
        PaymentState.FAILED,
    },
    PaymentState.PEP_SCREEN: {
        PaymentState.SANCTIONS_CHECK,
        PaymentState.AML_REVIEW,
        PaymentState.FAILED,
    },
    PaymentState.SANCTIONS_CHECK: {
        PaymentState.COMPLIANCE_PASS,
        PaymentState.SANCTIONS_REVIEW,
        PaymentState.BLOCKED,
        PaymentState.FAILED,
    },
    PaymentState.COMPLIANCE_PASS: {PaymentState.ROUTER_SELECTION, PaymentState.FAILED},
    PaymentState.ROUTER_SELECTION: {
        PaymentState.ROUTE_CONFIRMED,
        PaymentState.BLOCKED,
        PaymentState.FAILED,
    },
    PaymentState.ROUTE_CONFIRMED: {
        PaymentState.INFINITY_READY,
        PaymentState.BLOCKED,
        PaymentState.FAILED,
    },
    PaymentState.INFINITY_READY: {PaymentState.ESCROW_OPEN, PaymentState.BLOCKED, PaymentState.FAILED},
    PaymentState.ESCROW_OPEN: {PaymentState.ESCROW_LOCK, PaymentState.FAILED},
    PaymentState.ESCROW_LOCK: {
        PaymentState.OMEGA_RELEASE_AUTHORIZED,
        PaymentState.BLOCKED,
        PaymentState.FAILED,
    },
    PaymentState.OMEGA_RELEASE_AUTHORIZED: {
        PaymentState.PRESERTTLED,
        PaymentState.RAIL_DISPATCH,
        PaymentState.FAILED,
    },
    PaymentState.PRESERTTLED: {PaymentState.RAIL_DISPATCH, PaymentState.FAILED},
    PaymentState.RAIL_DISPATCH: {PaymentState.RAIL_ACKNOWLEDGED, PaymentState.FAILED},
    PaymentState.RAIL_ACKNOWLEDGED: {PaymentState.ATOMIC_SETTLEMENT, PaymentState.FAILED},
    PaymentState.ATOMIC_SETTLEMENT: {PaymentState.LEDGER_DEBIT_POSTED, PaymentState.FAILED},
    PaymentState.LEDGER_DEBIT_POSTED: {PaymentState.LEDGER_CREDIT_POSTED, PaymentState.FAILED},
    PaymentState.LEDGER_CREDIT_POSTED: {PaymentState.LEDGER_MERGED, PaymentState.FAILED},
    PaymentState.LEDGER_MERGED: {PaymentState.COMMON_LEDGER_SYNC, PaymentState.FAILED},
    PaymentState.COMMON_LEDGER_SYNC: {PaymentState.RECONCILIATION_CONFIRMED, PaymentState.FAILED},
    PaymentState.RECONCILIATION_CONFIRMED: {PaymentState.BANK_SLIP_REQUESTED, PaymentState.FAILED},
    PaymentState.BANK_SLIP_REQUESTED: {
        PaymentState.BANK_SLIP_CAPTURED,
        PaymentState.SLIP_MISSING,
        PaymentState.FAILED,
    },
    PaymentState.BANK_SLIP_CAPTURED: {PaymentState.FINAL_RELEASE, PaymentState.FAILED},
    PaymentState.FINAL_RELEASE: {PaymentState.FUNDS_VISIBLE, PaymentState.FAILED},
    PaymentState.FUNDS_VISIBLE: {PaymentState.FUNDS_AVAILABLE, PaymentState.FAILED},
    PaymentState.FUNDS_AVAILABLE: {PaymentState.FUNDS_SPENDABLE, PaymentState.FAILED},
    PaymentState.FUNDS_SPENDABLE: {PaymentState.VISIBILITY_BROADCAST, PaymentState.FAILED},
    PaymentState.VISIBILITY_BROADCAST: {PaymentState.PAYPACK_GENERATED, PaymentState.FAILED},
    PaymentState.PAYPACK_GENERATED: {PaymentState.POST_SETTLEMENT_MONITORING, PaymentState.FAILED},
    PaymentState.POST_SETTLEMENT_MONITORING: {PaymentState.FINAL_SETTLED, PaymentState.REPAIR_REQUIRED, PaymentState.FAILED},
    # Exception state transitions
    PaymentState.AML_REVIEW: {PaymentState.PEP_SCREEN, PaymentState.BLOCKED, PaymentState.FAILED},
    PaymentState.SANCTIONS_REVIEW: {
        PaymentState.COMPLIANCE_PASS,
        PaymentState.BLOCKED,
        PaymentState.FAILED,
    },
    PaymentState.BLOCKED: {PaymentState.FAILED, PaymentState.UNRECOVERABLE},
    PaymentState.SLIP_MISSING: {
        PaymentState.BANK_SLIP_CAPTURED,
        PaymentState.FINAL_RELEASE,
        PaymentState.REPAIR_REQUIRED,
    },
    PaymentState.REPAIR_REQUIRED: {PaymentState.CREATED, PaymentState.UNRECOVERABLE},
}


class StateTransitionRecord:
    """Immutable record of a state transition."""

    __slots__ = ("from_state", "to_state", "timestamp", "reason", "actor")

    def __init__(
        self,
        from_state: PaymentState,
        to_state: PaymentState,
        reason: str = "",
        actor: str = "system",
    ) -> None:
        object.__setattr__(self, "from_state", from_state)
        object.__setattr__(self, "to_state", to_state)
        object.__setattr__(self, "timestamp", datetime.now(timezone.utc).isoformat())
        object.__setattr__(self, "reason", reason)
        object.__setattr__(self, "actor", actor)

    def to_dict(self) -> Dict:
        return {
            "from_state": self.from_state.value,
            "to_state": self.to_state.value,
            "timestamp": self.timestamp,
            "reason": self.reason,
            "actor": self.actor,
        }


class PaymentStateMachine:
    """
    Enforces the KoreNet payment lifecycle.

    FAIL CLOSED: any invalid transition raises ``ValueError``.
    """

    def __init__(self, initial_state: PaymentState = PaymentState.CREATED) -> None:
        self._state = initial_state
        self._history: List[StateTransitionRecord] = []
        logger.info("PaymentStateMachine initialized at state %s", initial_state.value)

    # ── public properties ────────────────────────────────────────────
    @property
    def state(self) -> PaymentState:
        return self._state

    @property
    def history(self) -> List[StateTransitionRecord]:
        return list(self._history)

    @property
    def is_terminal(self) -> bool:
        return self._state in TERMINAL_STATES

    @property
    def is_exception(self) -> bool:
        return self._state in EXCEPTION_STATES

    # ── transitions ──────────────────────────────────────────────────
    def transition(
        self,
        target: PaymentState,
        reason: str = "",
        actor: str = "system",
    ) -> StateTransitionRecord:
        """
        Attempt a state transition.  Raises ``ValueError`` on invalid moves
        (FAIL CLOSED policy).
        """
        allowed = _TRANSITIONS.get(self._state, set())
        if target not in allowed:
            msg = (
                f"Invalid transition {self._state.value} -> {target.value}. "
                f"Allowed targets: {sorted(s.value for s in allowed)}"
            )
            logger.error(msg)
            raise ValueError(msg)

        record = StateTransitionRecord(
            from_state=self._state,
            to_state=target,
            reason=reason,
            actor=actor,
        )
        self._state = target
        self._history.append(record)
        logger.info(
            "Transition %s -> %s  reason=%s  actor=%s",
            record.from_state.value,
            record.to_state.value,
            reason,
            actor,
        )
        return record

    def can_transition(self, target: PaymentState) -> bool:
        """Check whether *target* is reachable from the current state."""
        return target in _TRANSITIONS.get(self._state, set())

    def allowed_transitions(self) -> List[PaymentState]:
        """Return sorted list of states reachable from the current state."""
        return sorted(_TRANSITIONS.get(self._state, set()), key=lambda s: s.value)

    def get_full_lifecycle(self) -> List[str]:
        """Return the complete normal lifecycle ordering."""
        normal = [s for s in PaymentState if s not in EXCEPTION_STATES]
        return [s.value for s in normal]

    def to_dict(self) -> Dict:
        return {
            "current_state": self._state.value,
            "is_terminal": self.is_terminal,
            "is_exception": self.is_exception,
            "history": [r.to_dict() for r in self._history],
            "allowed_transitions": [s.value for s in self.allowed_transitions()],
        }
