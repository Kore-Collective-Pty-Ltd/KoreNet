"""Offline USETTL evidence lifecycle model. No network, signing, dispatch or minting."""
from dataclasses import dataclass
from enum import Enum

class Stage(Enum):
    INIT = "INIT"
    LOCKED = "LOCKED"
    CONDITIONAL = "CONDITIONAL_NON_SPENDABLE"
    ACCEPTED = "ACCEPTED"
    DELIVERY_PENDING = "DELIVERY_PENDING"
    RECONCILED = "RECONCILED"
    CANCEL_PENDING = "CANCEL_PENDING"
    RECOVERY = "RECOVERY"

@dataclass(frozen=True)
class ShadowPayment:
    reference: str
    amount_minor: int
    currency: str
    stage: Stage = Stage.INIT

    def __post_init__(self):
        if not self.reference.startswith("synthetic-") or self.amount_minor <= 0:
            raise ValueError("Synthetic positive-value fixtures only")

    def observe(self, event: str):
        # Events are synthetic observations, never commands or authenticated receipts.
        transitions = {
            (Stage.INIT, "mock_escrow_verified"): Stage.LOCKED,
            (Stage.LOCKED, "mock_conditional_record"): Stage.CONDITIONAL,
            (Stage.CONDITIONAL, "mock_external_acceptance"): Stage.ACCEPTED,
            (Stage.ACCEPTED, "mock_authorized_delivery"): Stage.DELIVERY_PENDING,
            (Stage.DELIVERY_PENDING, "mock_independent_credit_and_repayment"): Stage.RECONCILED,
            (Stage.DELIVERY_PENDING, "timeout"): Stage.RECOVERY,
        }
        for stage in (Stage.INIT, Stage.LOCKED, Stage.CONDITIONAL, Stage.ACCEPTED):
            transitions[(stage, "timeout")] = Stage.CANCEL_PENDING
        target = transitions.get((self.stage, event))
        if target is None:
            raise ValueError("Invalid or duplicate observation")
        return ShadowPayment(self.reference, self.amount_minor, self.currency, target)

    @property
    def production_enabled(self):
        return False
