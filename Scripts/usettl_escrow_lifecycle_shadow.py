"""Isolated synthetic-only escrow evidence model.

This module is an offline regression fixture, not an authenticated evidence
verifier or settlement engine. It cannot sign, dispatch, mint, or release funds.
"""
from dataclasses import dataclass, replace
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
class SyntheticHold:
    source: str
    evidence_id: str
    reference: str
    amount_minor: int
    currency: str
    restricted: bool
    observed_at: int
    expires_at: int


@dataclass(frozen=True)
class ShadowPayment:
    reference: str
    amount_minor: int
    currency: str
    stage: Stage = Stage.INIT
    bank_hold: SyntheticHold | None = None
    token_hold: SyntheticHold | None = None

    def __post_init__(self):
        if (
            not self.reference.startswith("synthetic-")
            or type(self.amount_minor) is not int
            or self.amount_minor <= 0
            or len(self.currency) != 3
            or not self.currency.isascii()
            or not self.currency.isalpha()
            or self.currency != self.currency.upper()
        ):
            raise ValueError("Synthetic positive-value fixtures only")

    def _validate_pair(self, bank, token, now):
        if type(now) is not int:
            raise ValueError("Synthetic clock must be integer seconds")
        if bank is None or token is None:
            raise ValueError("Both holds required")
        if bank.source != "mock-bank" or token.source != "mock-chain":
            raise ValueError("Independent fixture sources required")
        if bank.evidence_id == token.evidence_id:
            raise ValueError("Distinct evidence IDs required")
        for hold in (bank, token):
            if (
                not hold.evidence_id.startswith("synthetic-")
                or hold.reference != self.reference
                or type(hold.amount_minor) is not int
                or hold.amount_minor != self.amount_minor
                or hold.currency != self.currency
                or hold.restricted is not True
                or type(hold.observed_at) is not int
                or type(hold.expires_at) is not int
                or not hold.observed_at <= now < hold.expires_at
            ):
                raise ValueError("Missing, mismatched, or stale hold fixture")

    def observe_holds(self, bank: SyntheticHold, token: SyntheticHold, *, now: int):
        if self.stage != Stage.INIT:
            raise ValueError("Duplicate or out-of-order hold observation")
        self._validate_pair(bank, token, now)
        return replace(self, stage=Stage.LOCKED, bank_hold=bank, token_hold=token)

    def observe(self, event: str, *, now: int):
        # These are synthetic observations, never commands or genuine receipts.
        transitions = {
            (Stage.LOCKED, "mock_conditional_record"): Stage.CONDITIONAL,
            (Stage.CONDITIONAL, "mock_external_acceptance"): Stage.ACCEPTED,
            (Stage.ACCEPTED, "mock_authorized_delivery"): Stage.DELIVERY_PENDING,
            (
                Stage.DELIVERY_PENDING,
                "mock_independent_credit_and_repayment",
            ): Stage.RECONCILED,
            (Stage.DELIVERY_PENDING, "timeout"): Stage.RECOVERY,
        }
        for stage in (Stage.INIT, Stage.LOCKED, Stage.CONDITIONAL, Stage.ACCEPTED):
            transitions[(stage, "timeout")] = Stage.CANCEL_PENDING
        target = transitions.get((self.stage, event))
        if target is None:
            raise ValueError("Invalid or duplicate observation")
        if event != "timeout" and self.stage in (
            Stage.LOCKED,
            Stage.CONDITIONAL,
            Stage.ACCEPTED,
        ):
            self._validate_pair(self.bank_hold, self.token_hold, now)
        return replace(self, stage=target)

    @property
    def represented_value_minor(self):
        """The two holds represent one amount; this is never a real balance."""
        return self.amount_minor if self.bank_hold and self.token_hold else 0

    @property
    def production_enabled(self):
        return False
