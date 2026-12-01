# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Enhancement #12 — Multi-Party Settlement Workflow.

Splits a collected amount across multiple beneficiaries (merchant payout, partner
fees, tax, multi-beneficiary disbursement) through explicit workflow states, with
each leg executed as a governed OUTBOUND flow through the clearing service.

States: DRAFT -> ALLOCATED -> FUNDED -> DISBURSING -> COMPLETED | FAILED

Allocations must sum EXACTLY to the settlement total (same currency) — no
rounding, fail closed. A partial disbursement (some legs fail) lands in FAILED
with per-leg detail so ops can intervene via the exception workbench.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional

from .clearing import ClearingState
from .errors import TreasuryClearingError
from .money import Money


class MultiPartyState(str, Enum):
    DRAFT = "DRAFT"
    ALLOCATED = "ALLOCATED"
    FUNDED = "FUNDED"
    DISBURSING = "DISBURSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class MultiPartyError(TreasuryClearingError):
    code = "MULTIPARTY_SETTLEMENT_ERROR"
    category = "settlement"


@dataclass
class Allocation:
    beneficiary_id: str
    external_ref: str
    amount: Money
    rail: str = ""
    status: str = "PENDING"  # PENDING | SETTLED | FAILED
    clearing_id: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "beneficiary_id": self.beneficiary_id,
            "external_ref": self.external_ref,
            "amount": self.amount.to_dict(),
            "rail": self.rail,
            "status": self.status,
            "clearing_id": self.clearing_id,
            "error": self.error,
        }


@dataclass
class MultiPartySettlement:
    settlement_id: str
    total: Money
    settlement_source_id: str  # SETTLEMENT_OUT account that funds the legs
    correlation_id: str
    state: MultiPartyState = MultiPartyState.DRAFT
    allocations: List[Allocation] = field(default_factory=list)
    history: List[dict] = field(default_factory=list)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        return {
            "settlement_id": self.settlement_id,
            "total": self.total.to_dict(),
            "settlement_source_id": self.settlement_source_id,
            "correlation_id": self.correlation_id,
            "state": self.state.value,
            "allocations": [a.to_dict() for a in self.allocations],
            "history": list(self.history),
            "created_at": self.created_at,
        }


class MultiPartyWorkflow:
    def __init__(self, service) -> None:
        self._service = service
        self._lock = threading.RLock()
        self._settlements: Dict[str, MultiPartySettlement] = {}

    def _transition(
        self, s: MultiPartySettlement, to: MultiPartyState, note: str = ""
    ) -> None:
        s.state = to
        s.history.append(
            {
                "state": to.value,
                "note": note,
                "at": datetime.now(timezone.utc).isoformat(),
            }
        )

    def create(
        self,
        *,
        total: Money,
        settlement_source_id: str,
        correlation_id: Optional[str] = None,
    ) -> MultiPartySettlement:
        s = MultiPartySettlement(
            settlement_id=uuid.uuid4().hex,
            total=total,
            settlement_source_id=settlement_source_id,
            correlation_id=correlation_id or uuid.uuid4().hex,
        )
        self._transition(s, MultiPartyState.DRAFT, "created")
        with self._lock:
            self._settlements[s.settlement_id] = s
        return s

    def get(self, settlement_id: str) -> MultiPartySettlement:
        with self._lock:
            s = self._settlements.get(settlement_id)
        if s is None:
            raise MultiPartyError(f"unknown multi-party settlement '{settlement_id}'")
        return s

    def allocate(
        self, settlement_id: str, allocations: List[Allocation]
    ) -> MultiPartySettlement:
        s = self.get(settlement_id)
        if s.state is not MultiPartyState.DRAFT:
            raise MultiPartyError(f"cannot allocate in state {s.state.value}")
        if not allocations:
            raise MultiPartyError("at least one allocation is required")
        for a in allocations:
            if a.amount.currency != s.total.currency:
                raise MultiPartyError(
                    f"allocation currency {a.amount.currency} != total {s.total.currency}"
                )
        allocated = sum(a.amount.minor for a in allocations)
        if allocated != s.total.minor:
            raise MultiPartyError(
                f"allocations sum {allocated} != total {s.total.minor} (exact match required)"
            )
        with self._lock:
            s.allocations = list(allocations)
            self._transition(s, MultiPartyState.ALLOCATED, f"{len(allocations)} legs")
        return s

    def fund(
        self, settlement_id: str, *, treasury_core_id: str
    ) -> MultiPartySettlement:
        s = self.get(settlement_id)
        if s.state is not MultiPartyState.ALLOCATED:
            raise MultiPartyError(f"cannot fund in state {s.state.value}")
        # Prefund the settlement source with the total, through Clearing (governed).
        self._service.prefund(
            treasury_core_id=treasury_core_id,
            operational_id=s.settlement_source_id,
            amount=s.total,
            correlation_id=s.correlation_id,
        )
        with self._lock:
            self._transition(s, MultiPartyState.FUNDED, "prefunded via clearing")
        return s

    def disburse(self, settlement_id: str) -> MultiPartySettlement:
        s = self.get(settlement_id)
        if s.state not in (MultiPartyState.FUNDED, MultiPartyState.ALLOCATED):
            raise MultiPartyError(f"cannot disburse in state {s.state.value}")
        with self._lock:
            self._transition(s, MultiPartyState.DISBURSING, "disbursing legs")
        any_failed = False
        for alloc in s.allocations:
            try:
                inst = self._service.outbound(
                    settlement_id=s.settlement_source_id,
                    external_ref=alloc.external_ref,
                    amount=alloc.amount,
                    correlation_id=s.correlation_id,
                    rail=alloc.rail or "",
                )
                if inst.state is ClearingState.POSTED:
                    alloc.status = "SETTLED"
                    alloc.clearing_id = inst.clearing_id
                else:
                    alloc.status = "FAILED"
                    alloc.clearing_id = inst.clearing_id
                    alloc.error = f"not posted (state={inst.state.value})"
                    any_failed = True
            except Exception as exc:
                alloc.status = "FAILED"
                alloc.error = f"{type(exc).__name__}: {exc}"
                any_failed = True
        with self._lock:
            if any_failed:
                self._transition(s, MultiPartyState.FAILED, "one or more legs failed")
            else:
                self._transition(s, MultiPartyState.COMPLETED, "all legs settled")
        return s

    def list_settlements(
        self, state: Optional[MultiPartyState] = None
    ) -> List[MultiPartySettlement]:
        with self._lock:
            items = list(self._settlements.values())
        if state is not None:
            items = [s for s in items if s.state is state]
        return items
