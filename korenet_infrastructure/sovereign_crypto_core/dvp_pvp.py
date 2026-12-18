"""Enhancement #25 — DvP / PvP atomic settlement primitives.

Generalized atomic settlement across crypto↔fiat, token↔token, asset↔cash and
corridor settlement. Two legs settle all-or-nothing with proof-linked
debit/credit symmetry: each leg must carry a *verified* proof before commit; if
either leg fails verification the whole settlement is REJECTED and neither leg
is applied.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional

from .envelope import OperationStatus, ProofReference
from .errors import SovereignCoreError


class AtomicSettlementError(SovereignCoreError):
    code = "ATOMIC_SETTLEMENT_ERROR"
    category = "settlement"


class SettlementType(str, Enum):
    DVP = "DVP"  # delivery vs payment (asset vs cash)
    PVP = "PVP"  # payment vs payment (fx)
    TOKEN_TOKEN = "TOKEN_TOKEN"
    ASSET_CASH = "ASSET_CASH"


@dataclass(frozen=True)
class SettlementLeg:
    leg_id: str
    debit_account: str
    credit_account: str
    asset: str
    amount_minor: int
    proof: Optional[ProofReference] = None

    def __post_init__(self) -> None:
        if not self.leg_id:
            raise AtomicSettlementError("leg_id is required")
        if self.debit_account == self.credit_account:
            raise AtomicSettlementError(
                f"leg '{self.leg_id}' debit and credit accounts must differ"
            )
        if self.amount_minor <= 0:
            raise AtomicSettlementError(
                f"leg '{self.leg_id}' amount must be positive (got {self.amount_minor})"
            )


@dataclass
class AtomicSettlement:
    settlement_id: str
    uetr: str
    settlement_type: SettlementType
    leg_a: SettlementLeg
    leg_b: SettlementLeg
    status: OperationStatus = OperationStatus.PENDING

    def __post_init__(self) -> None:
        if self.leg_a.leg_id == self.leg_b.leg_id:
            raise AtomicSettlementError("the two legs must have distinct leg_ids")

    def to_dict(self) -> dict:
        return {
            "settlementId": self.settlement_id,
            "uetr": self.uetr,
            "settlementType": self.settlement_type.value,
            "legA": {
                "legId": self.leg_a.leg_id,
                "asset": self.leg_a.asset,
                "amountMinor": self.leg_a.amount_minor,
            },
            "legB": {
                "legId": self.leg_b.leg_id,
                "asset": self.leg_b.asset,
                "amountMinor": self.leg_b.amount_minor,
            },
            "status": self.status.value,
        }


# LegVerifier: (leg) -> bool. Injected proof check; never fabricated.
LegVerifier = Callable[[SettlementLeg], bool]


class AtomicSettlementEngine:
    """Executes two-leg settlements atomically with proof-linked symmetry."""

    def execute(
        self, settlement: AtomicSettlement, *, verify_leg: LegVerifier
    ) -> OperationStatus:
        if verify_leg is None:
            raise AtomicSettlementError("verify_leg must be injected (fail-closed)")
        if settlement.status != OperationStatus.PENDING:
            raise AtomicSettlementError(
                f"settlement {settlement.settlement_id} is not PENDING "
                f"(is {settlement.status.value})"
            )

        # Both legs must carry a proof reference before any commit is attempted.
        for leg in (settlement.leg_a, settlement.leg_b):
            if leg.proof is None:
                settlement.status = OperationStatus.REJECTED
                raise AtomicSettlementError(
                    f"leg '{leg.leg_id}' has no proof reference; refusing to settle"
                )

        # All-or-nothing verification: if either leg fails, reject the whole set.
        a_ok = bool(verify_leg(settlement.leg_a))
        b_ok = bool(verify_leg(settlement.leg_b))
        if not (a_ok and b_ok):
            settlement.status = OperationStatus.REJECTED
            raise AtomicSettlementError(
                f"atomic settlement {settlement.settlement_id} rejected — "
                f"legA_ok={a_ok} legB_ok={b_ok}; neither leg applied"
            )

        settlement.status = OperationStatus.FINAL
        return settlement.status
