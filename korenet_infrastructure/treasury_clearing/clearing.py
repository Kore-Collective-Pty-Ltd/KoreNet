# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
r"""Enhancement #1 — Clearing Control Orchestrator (+ #10 intraday funding control).

Every inbound/outbound/payroll/prefund/sweep flow is decomposed into a pair of
legs booked through the mandatory **Clearing Control** account, so that:

    net effect on Clearing per flow == 0   ->  Clearing reconciles to zero daily.

Lifecycle (fail-closed, settle-before-post):

    RECEIVED -> VALIDATED -> CLEARED -> SETTLED -> POSTED
                     \            \
                      -> REJECTED   -> HELD (funding shortfall)

* VALIDATED: passed the Treasury Policy Engine (purity, ring-fence, matrix).
* CLEARED:   intraday funding confirmed for every internal debit leg (#10).
* SETTLED:   money legs posted to the treasury sub-ledger (settlement finality).
* POSTED:    ledger posting finalized + zero-balance reconciliation asserted.

Booking rules per flow (K = clearing account, A = amount):
    INBOUND  external->S : +K ; -K,+S            (net K 0, S +A)
    OUTBOUND SO->external : -SO,+K ; -K          (net K 0, SO -A)
    PAYROLL  P->external  : -P,+K ; -K           (net K 0, P -A)
    PREFUND  T->D         : -T,+K ; -K,+D        (net K 0, T -A, D +A)
    SWEEP    D->T         : -D,+K ; -K,+T        (net K 0, D -A, T +A)
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Tuple

from .domains import AccountDomain, DomainRegistry, FlowType
from .errors import (
    ClearingError,
    InsufficientFundingError,
    InvalidStateTransition,
)
from .gate import NoBypassTransactionGate
from .instruction_store import InMemoryInstructionStore
from .money import Money
from .policy import TreasuryPolicyEngine
from .store import LedgerStore
from .telemetry import TelemetryEmitter
from .uetr import UetrService


class ClearingState(str, Enum):
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    CLEARED = "CLEARED"
    SETTLED = "SETTLED"
    POSTED = "POSTED"
    REJECTED = "REJECTED"
    HELD = "HELD"


_ALLOWED_TRANSITIONS: Dict[ClearingState, Tuple[ClearingState, ...]] = {
    ClearingState.RECEIVED: (ClearingState.VALIDATED, ClearingState.REJECTED),
    ClearingState.VALIDATED: (ClearingState.CLEARED, ClearingState.HELD, ClearingState.REJECTED),
    ClearingState.HELD: (ClearingState.CLEARED, ClearingState.REJECTED),
    ClearingState.CLEARED: (ClearingState.SETTLED, ClearingState.REJECTED),
    ClearingState.SETTLED: (ClearingState.POSTED,),
    ClearingState.POSTED: (),
    ClearingState.REJECTED: (),
}


@dataclass
class _Leg:
    account_id: str
    domain: str
    direction: str  # DEBIT | CREDIT

    def to_dict(self) -> dict:
        return {
            "account_id": self.account_id,
            "domain": self.domain,
            "direction": self.direction,
        }


@dataclass
class ClearingInstruction:
    clearing_id: str
    correlation_id: str
    uetr: str
    flow_type: FlowType
    source_id: str
    dest_id: str
    amount: Money
    clearing_account_id: str
    corridor: str = ""
    rail: str = ""
    state: ClearingState = ClearingState.RECEIVED
    history: List[dict] = field(default_factory=list)
    reject_reason: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "clearing_id": self.clearing_id,
            "correlation_id": self.correlation_id,
            "uetr": self.uetr,
            "flow_type": self.flow_type.value,
            "source_id": self.source_id,
            "dest_id": self.dest_id,
            "amount": self.amount.to_dict(),
            "clearing_account_id": self.clearing_account_id,
            "corridor": self.corridor,
            "rail": self.rail,
            "state": self.state.value,
            "reject_reason": self.reject_reason,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "history": list(self.history),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ClearingInstruction":
        """Reconstruct an instruction from :meth:`to_dict` output (durable-store hydration)."""
        amount = data["amount"]
        return cls(
            clearing_id=data["clearing_id"],
            correlation_id=data["correlation_id"],
            uetr=data["uetr"],
            flow_type=FlowType(data["flow_type"]),
            source_id=data["source_id"],
            dest_id=data["dest_id"],
            amount=Money(int(amount["minor"]), amount["currency"]),
            clearing_account_id=data["clearing_account_id"],
            corridor=data.get("corridor", ""),
            rail=data.get("rail", ""),
            state=ClearingState(data["state"]),
            history=list(data.get("history", [])),
            reject_reason=data.get("reject_reason", ""),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
        )


class ClearingControlOrchestrator:
    def __init__(
        self,
        registry: DomainRegistry,
        policy: TreasuryPolicyEngine,
        ledger: LedgerStore,
        uetr_service: UetrService,
        telemetry: TelemetryEmitter,
        store=None,
    ) -> None:
        self._registry = registry
        self._policy = policy
        self._ledger = ledger
        self._uetr = uetr_service
        self._telemetry = telemetry
        self._store = store if store is not None else InMemoryInstructionStore()
        self._gate = NoBypassTransactionGate(
            clearing_state_lookup=self._state_lookup,
            clearing_owner_lookup=self._owner_lookup,
        )

    # ── gate lookups ────────────────────────────────────────────────────
    def _state_lookup(self, clearing_id: str) -> Optional[str]:
        inst = self._store.get(clearing_id)
        return inst.state.value if inst else None

    def _owner_lookup(self, clearing_id: str) -> Optional[tuple]:
        inst = self._store.get(clearing_id)
        return (inst.correlation_id, inst.uetr) if inst else None

    # ── intake ──────────────────────────────────────────────────────────
    def receive(
        self,
        *,
        flow_type: FlowType,
        source_id: str,
        dest_id: str,
        amount: Money,
        uetr: Optional[str] = None,
        correlation_id: Optional[str] = None,
        corridor: str = "",
        rail: str = "",
    ) -> ClearingInstruction:
        correlation_id = correlation_id or uuid.uuid4().hex
        uetr = self._uetr.validate(uetr) if uetr else self._uetr.generate()
        clearing_account = self._registry.clearing_account(amount.currency)
        instruction = ClearingInstruction(
            clearing_id=uuid.uuid4().hex,
            correlation_id=correlation_id,
            uetr=uetr,
            flow_type=flow_type,
            source_id=source_id,
            dest_id=dest_id,
            amount=amount,
            clearing_account_id=clearing_account.account_id,
            corridor=corridor,
            rail=rail,
        )
        self._store.add(instruction)
        self._uetr.record_hop(uetr, "CLEARING_RECEIVED", instruction.clearing_id)
        self._telemetry.emit(
            "clearing.received",
            correlation_id=correlation_id,
            payload={"clearing_id": instruction.clearing_id, "flow": flow_type.value,
                     "amount": amount.to_dict(), "uetr": uetr},
        )
        return instruction

    # ── state helpers ───────────────────────────────────────────────────
    def _transition(self, inst: ClearingInstruction, to: ClearingState, note: str = "") -> None:
        allowed = _ALLOWED_TRANSITIONS.get(inst.state, ())
        if to not in allowed:
            raise InvalidStateTransition(
                f"cannot move clearing {inst.clearing_id} from {inst.state.value} "
                f"to {to.value}"
            )
        inst.state = to
        inst.updated_at = datetime.now(timezone.utc).isoformat()
        inst.history.append(
            {"state": to.value, "note": note, "at": inst.updated_at}
        )

    def get(self, clearing_id: str) -> ClearingInstruction:
        inst = self._store.get(clearing_id)
        if inst is None:
            raise ClearingError(f"unknown clearing instruction '{clearing_id}'")
        return inst

    # ── pipeline stages ─────────────────────────────────────────────────
    def validate(self, clearing_id: str) -> ClearingInstruction:
        rejected_error: Optional[Exception] = None
        with self._store.lock(clearing_id) as inst:
            if inst is None:
                raise ClearingError(f"unknown clearing instruction '{clearing_id}'")
            try:
                self._policy.validate_flow(inst.flow_type, inst.source_id, inst.dest_id)
            except Exception as exc:  # fail closed; persist the rejection then route
                self._reject(inst, str(exc))
                rejected_error = exc
            else:
                self._transition(inst, ClearingState.VALIDATED, "policy validated")
        if rejected_error is not None:
            self._telemetry.emit_error(
                "clearing.rejected",
                correlation_id=self.get(clearing_id).correlation_id,
                code=getattr(rejected_error, "code", "POLICY_VIOLATION"),
                message=str(rejected_error),
                category=getattr(rejected_error, "category", "compliance"),
                payload={"clearing_id": clearing_id},
            )
            raise rejected_error
        inst = self.get(clearing_id)
        self._uetr.record_hop(inst.uetr, "CLEARING_VALIDATED", clearing_id)
        self._telemetry.emit(
            "clearing.validated", correlation_id=inst.correlation_id,
            payload={"clearing_id": clearing_id},
        )
        return inst

    def clear(self, clearing_id: str) -> ClearingInstruction:
        """Confirm intraday funding for every internal debit leg (#10) then CLEAR."""
        shortfall: Optional[dict] = None
        with self._store.lock(clearing_id) as inst:
            if inst is None:
                raise ClearingError(f"unknown clearing instruction '{clearing_id}'")
            if inst.state is ClearingState.RECEIVED:
                # allow a fused validate+clear caller to still be safe
                raise InvalidStateTransition("must validate before clear")
            debit_account = self._funding_account(inst)
            if debit_account is not None:
                bal = self._ledger.balance(debit_account, inst.amount.currency)
                if bal.minor < inst.amount.minor:
                    self._transition(
                        inst, ClearingState.HELD,
                        f"funding shortfall on {debit_account}: have {bal.minor}, "
                        f"need {inst.amount.minor}",
                    )
                    shortfall = {
                        "correlation_id": inst.correlation_id,
                        "debit_account": debit_account,
                        "have_minor": bal.minor,
                        "need_minor": inst.amount.minor,
                    }
                else:
                    self._transition(inst, ClearingState.CLEARED, "funding confirmed")
            else:
                self._transition(inst, ClearingState.CLEARED, "funding confirmed")
        if shortfall is not None:
            self._telemetry.emit_error(
                "clearing.held",
                correlation_id=shortfall["correlation_id"],
                code="INSUFFICIENT_FUNDING",
                message=f"funding shortfall on {shortfall['debit_account']}",
                category="settlement",
                severity="MEDIUM",
                payload={"clearing_id": clearing_id,
                         "have_minor": shortfall["have_minor"], "need_minor": shortfall["need_minor"]},
            )
            raise InsufficientFundingError(
                f"funding shortfall on {shortfall['debit_account']}: "
                f"have {shortfall['have_minor']}, need {shortfall['need_minor']}"
            )
        inst = self.get(clearing_id)
        self._uetr.record_hop(inst.uetr, "CLEARED", clearing_id)
        self._telemetry.emit(
            "clearing.cleared", correlation_id=inst.correlation_id,
            payload={"clearing_id": clearing_id},
        )
        return inst

    def settle(self, clearing_id: str) -> ClearingInstruction:
        """No-bypass gate + book settlement legs (settle-before-post)."""
        inst = self.get(clearing_id)
        # Enhancement #25 — cannot settle unless properly cleared through this hub.
        self._gate.assert_cleared(
            clearing_id=clearing_id,
            correlation_id=inst.correlation_id,
            uetr=inst.uetr,
            required_state=ClearingState.CLEARED.value,
        )
        legs: List[_Leg] = []
        with self._store.lock(clearing_id) as inst:
            if inst is None:
                raise ClearingError(f"unknown clearing instruction '{clearing_id}'")
            # Re-check under the row lock so two replicas cannot both book legs
            # for the same instruction (double-spend guard). The lock is held
            # until the state change commits, so a racing settle blocks and then
            # sees SETTLED and fails here.
            if inst.state is not ClearingState.CLEARED:
                raise InvalidStateTransition(
                    f"cannot settle clearing {clearing_id} from {inst.state.value}; "
                    f"must be {ClearingState.CLEARED.value}"
                )
            legs = self._book_legs(inst, stage=ClearingState.SETTLED.value)
            self._transition(inst, ClearingState.SETTLED, f"{len(legs)} legs booked")
        inst = self.get(clearing_id)
        self._uetr.record_hop(inst.uetr, "SETTLED", clearing_id)
        self._telemetry.emit(
            "settlement.settled", correlation_id=inst.correlation_id,
            payload={"clearing_id": clearing_id, "legs": [l.to_dict() for l in legs]},
        )
        return inst

    def post(self, clearing_id: str) -> ClearingInstruction:
        """Finalize ledger posting and assert the clearing zero-balance invariant."""
        nonzero_net: Optional[int] = None
        correlation_id = ""
        with self._store.lock(clearing_id) as inst:
            if inst is None:
                raise ClearingError(f"unknown clearing instruction '{clearing_id}'")
            clearing_net = self._ledger.movements(clearing_id=clearing_id)
            net = sum(
                m.signed_minor()
                for m in clearing_net
                if m.account_id == inst.clearing_account_id
            )
            if net != 0:
                nonzero_net = net
                correlation_id = inst.correlation_id
            else:
                self._transition(inst, ClearingState.POSTED, "ledger posted; clearing net=0")
        if nonzero_net is not None:
            self._telemetry.emit_error(
                "reconciliation.clearing_nonzero",
                correlation_id=correlation_id,
                code="CLEARING_NONZERO",
                message=f"clearing net for {clearing_id} is {nonzero_net}, expected 0",
                category="settlement",
                severity="HIGH",
                payload={"clearing_id": clearing_id, "net_minor": nonzero_net},
            )
            raise ClearingError(
                f"clearing zero-balance invariant broken for {clearing_id}: net={nonzero_net}"
            )
        inst = self.get(clearing_id)
        self._uetr.record_hop(inst.uetr, "POSTED", clearing_id)
        self._telemetry.emit(
            "ledger.posted", correlation_id=inst.correlation_id,
            payload={"clearing_id": clearing_id, "clearing_net_minor": 0},
        )
        return inst

    def process(self, clearing_id: str) -> ClearingInstruction:
        """Drive a received instruction through the full happy path in order."""
        self.validate(clearing_id)
        self.clear(clearing_id)
        self.settle(clearing_id)
        return self.post(clearing_id)

    # ── booking internals ───────────────────────────────────────────────
    def _funding_account(self, inst: ClearingInstruction) -> Optional[str]:
        """The internal account that must be pre-funded for this flow, if any."""
        if inst.flow_type is FlowType.INBOUND:
            return None  # source is external; funds arrive
        # source is the debited internal account for OUTBOUND/PAYROLL/PREFUND/SWEEP
        acct = self._registry.try_get(inst.source_id)
        return acct.account_id if acct and acct.domain.is_internal else None

    def _book_legs(self, inst: ClearingInstruction, stage: str) -> List[_Leg]:
        registry = self._registry
        K = inst.clearing_account_id
        A = inst.amount
        booked: List[_Leg] = []

        def book(account_id: str, direction: str) -> None:
            acct = registry.try_get(account_id)
            domain = acct.domain.value if acct else AccountDomain.EXTERNAL.value
            # Only track internal + clearing balances; external is out of topology.
            if acct is not None:
                self._ledger.post_movement(
                    correlation_id=inst.correlation_id,
                    uetr=inst.uetr,
                    account_id=account_id,
                    domain=domain,
                    direction=direction,
                    amount=A,
                    flow_type=inst.flow_type.value,
                    clearing_id=inst.clearing_id,
                    stage=stage,
                )
            booked.append(_Leg(account_id=account_id, domain=domain, direction=direction))

        flow = inst.flow_type
        if flow is FlowType.INBOUND:
            book(K, "CREDIT")            # funds into clearing from external
            book(K, "DEBIT")             # clearing -> switch
            book(inst.dest_id, "CREDIT")
        elif flow in (FlowType.OUTBOUND, FlowType.PAYROLL):
            book(inst.source_id, "DEBIT")
            book(K, "CREDIT")
            book(K, "DEBIT")             # clearing -> external
        elif flow in (FlowType.PREFUND, FlowType.SWEEP):
            book(inst.source_id, "DEBIT")
            book(K, "CREDIT")
            book(K, "DEBIT")
            book(inst.dest_id, "CREDIT")
        else:  # pragma: no cover - exhaustive
            raise ClearingError(f"unsupported flow type {flow}")
        return booked

    def _reject(self, inst: ClearingInstruction, reason: str) -> None:
        inst.reject_reason = reason
        self._transition(inst, ClearingState.REJECTED, reason)

    def reject(self, clearing_id: str, reason: str) -> ClearingInstruction:
        with self._store.lock(clearing_id) as inst:
            if inst is None:
                raise ClearingError(f"unknown clearing instruction '{clearing_id}'")
            self._reject(inst, reason)
            correlation_id = inst.correlation_id
        self._telemetry.emit(
            "clearing.rejected", correlation_id=correlation_id,
            severity="MEDIUM", payload={"clearing_id": clearing_id, "reason": reason},
        )
        return self.get(clearing_id)

    # ── reconciliation view (#1 zero-daily) ─────────────────────────────
    def clearing_net_balances(self) -> Dict[str, Money]:
        """Net balance of every Clearing account — must be zero at EOD."""
        out: Dict[str, Money] = {}
        for acct in self._registry.accounts_in(AccountDomain.CLEARING):
            out[acct.account_id] = self._ledger.balance(acct.account_id, acct.currency)
        return out

    def assert_clearing_zero(self) -> Dict[str, int]:
        nets = {aid: bal.minor for aid, bal in self.clearing_net_balances().items()}
        nonzero = {aid: v for aid, v in nets.items() if v != 0}
        if nonzero:
            self._telemetry.emit_error(
                "reconciliation.clearing_nonzero_eod",
                correlation_id="eod-recon",
                code="CLEARING_NONZERO_EOD",
                message=f"clearing accounts not zeroed: {nonzero}",
                category="settlement",
                severity="HIGH",
                payload={"nonzero": nonzero},
            )
            raise ClearingError(f"clearing accounts not zeroed at EOD: {nonzero}")
        return nets

    def list_instructions(self, state: Optional[ClearingState] = None) -> List[ClearingInstruction]:
        return self._store.list(state)
