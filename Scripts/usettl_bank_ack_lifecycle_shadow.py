"""Offline, synthetic-only bank-first USETTL lifecycle regression model.

No bank, ledger, token, RPC, credential or payment adapter is connected.
Events are mock observations, not authenticated evidence or execution commands.
"""

from dataclasses import dataclass, replace
from enum import Enum


class Stage(Enum):
    INIT = "INIT"
    RESERVED = "RESERVED"
    AUTHORIZED = "AUTHORIZED"
    BANK_DELIVERY_PENDING = "BANK_DELIVERY_PENDING"
    AWAIT_BANK_ACK = "AWAIT_BANK_ACK"
    BANK_ACKNOWLEDGED = "BANK_ACKNOWLEDGED"
    CREDIT_OBSERVED = "CREDIT_OBSERVED"
    AVAILABILITY_OBSERVED = "AVAILABILITY_OBSERVED"
    RECONCILED = "RECONCILED"
    CANCEL_PENDING = "CANCEL_PENDING"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"


# A transport receipt is never a bank acknowledgement or customer credit.
_TRANSITIONS = {
    (Stage.INIT, "mock_source_reservation"): (Stage.RESERVED, "mock-source"),
    (Stage.RESERVED, "mock_authorization"): (Stage.AUTHORIZED, "mock-governance"),
    (Stage.AUTHORIZED, "mock_rail_submission"): (
        Stage.BANK_DELIVERY_PENDING,
        "mock-rail",
    ),
    (Stage.BANK_DELIVERY_PENDING, "mock_destination_incoming"): (
        Stage.AWAIT_BANK_ACK,
        "mock-destination-bank",
    ),
    (Stage.AWAIT_BANK_ACK, "mock_bank_ack"): (
        Stage.BANK_ACKNOWLEDGED,
        "mock-destination-bank",
    ),
    (Stage.BANK_ACKNOWLEDGED, "mock_customer_credit"): (
        Stage.CREDIT_OBSERVED,
        "mock-destination-bank",
    ),
    (Stage.CREDIT_OBSERVED, "mock_customer_available"): (
        Stage.AVAILABILITY_OBSERVED,
        "mock-destination-bank",
    ),
    (Stage.AVAILABILITY_OBSERVED, "mock_reconciliation"): (
        Stage.RECONCILED,
        "mock-reconciliation",
    ),
}


@dataclass(frozen=True)
class SyntheticObservation:
    kind: str
    source: str
    evidence_id: str
    reference: str
    account_ref: str
    amount_minor: int
    currency: str
    observed_at: int


@dataclass(frozen=True)
class BankFirstShadow:
    reference: str
    account_ref: str
    amount_minor: int
    currency: str
    reservation_expires_at: int
    stage: Stage = Stage.INIT
    evidence_ids: tuple[str, ...] = ()
    observed_at: int = 0

    def __post_init__(self):
        if (
            not self.reference.startswith("synthetic-")
            or not self.account_ref.startswith("synthetic-")
            or type(self.amount_minor) is not int
            or self.amount_minor <= 0
            or len(self.currency) != 3
            or not self.currency.isascii()
            or not self.currency.isalpha()
            or self.currency != self.currency.upper()
            or type(self.reservation_expires_at) is not int
            or self.reservation_expires_at <= 0
        ):
            raise ValueError("Synthetic positive-value fixtures only")

    def observe(self, evidence: SyntheticObservation, *, now: int):
        transition = _TRANSITIONS.get((self.stage, evidence.kind))
        if transition is None:
            raise ValueError("Out-of-order or unsupported mock observation")
        target, source = transition
        if (
            type(now) is not int
            or type(evidence.observed_at) is not int
            or not self.observed_at <= evidence.observed_at <= now
            or evidence.source != source
            or not evidence.evidence_id.startswith("synthetic-")
            or evidence.evidence_id in self.evidence_ids
            or evidence.reference != self.reference
            or evidence.account_ref != self.account_ref
            or type(evidence.amount_minor) is not int
            or evidence.amount_minor != self.amount_minor
            or evidence.currency != self.currency
        ):
            raise ValueError("Mismatched, duplicate or invalid mock evidence")
        if self.stage in (Stage.INIT, Stage.RESERVED, Stage.AUTHORIZED):
            if now >= self.reservation_expires_at:
                raise ValueError("Reservation expired before rail submission")
        return replace(
            self,
            stage=target,
            evidence_ids=(*self.evidence_ids, evidence.evidence_id),
            observed_at=evidence.observed_at,
        )

    def timeout(self, *, now: int):
        if type(now) is not int or now < self.observed_at:
            raise ValueError("Invalid synthetic time")
        if self.stage in (Stage.INIT, Stage.RESERVED, Stage.AUTHORIZED):
            # No automatic release: cancellation needs reconciliation/authority.
            target = Stage.CANCEL_PENDING
        elif self.stage in (
            Stage.BANK_DELIVERY_PENDING,
            Stage.AWAIT_BANK_ACK,
            Stage.BANK_ACKNOWLEDGED,
            Stage.CREDIT_OBSERVED,
            Stage.AVAILABILITY_OBSERVED,
        ):
            # A submitted payment may already be committed. Never resend/refund.
            target = Stage.RECONCILIATION_REQUIRED
        else:
            raise ValueError("Terminal or recovery stage")
        return replace(self, stage=target, observed_at=now)

    @property
    def production_enabled(self):
        return False
