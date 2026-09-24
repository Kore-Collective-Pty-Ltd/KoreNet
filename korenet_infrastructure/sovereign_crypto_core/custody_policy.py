"""Enhancement #16 — Unified custody policy engine.

Machine-readable custody rules applied consistently to vaults, bridges,
mint/burn and withdrawals. A rule matches on (asset class, value tier,
jurisdiction) and dictates the required signer threshold, cooling period and
whether an emergency halt is active.

Fail-closed: if no rule matches a proposed movement, the movement is DENIED
(we never allow an unclassified movement to proceed).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class AssetClass(str, Enum):
    FIAT = "FIAT"
    STABLECOIN = "STABLECOIN"
    TOKENIZED_DEPOSIT = "TOKENIZED_DEPOSIT"
    SOVEREIGN_M1 = "SOVEREIGN_M1"
    CRYPTO_NATIVE = "CRYPTO_NATIVE"
    RESERVE_INSTRUMENT = "RESERVE_INSTRUMENT"


class MovementKind(str, Enum):
    VAULT_WITHDRAWAL = "VAULT_WITHDRAWAL"
    BRIDGE_TRANSFER = "BRIDGE_TRANSFER"
    MINT = "MINT"
    BURN = "BURN"
    TREASURY_MOVEMENT = "TREASURY_MOVEMENT"


class CustodyDecisionType(str, Enum):
    ALLOW = "ALLOW"
    ALLOW_WITH_APPROVALS = "ALLOW_WITH_APPROVALS"
    DENY = "DENY"


@dataclass(frozen=True)
class CustodyPolicyRule:
    """One machine-readable custody rule."""

    asset_class: AssetClass
    #: inclusive lower bound of the value tier, in integer minor units
    min_minor_units: int
    #: exclusive upper bound (None = unbounded)
    max_minor_units: Optional[int]
    jurisdictions: frozenset  # frozenset[str]; empty = any
    kinds: frozenset  # frozenset[MovementKind]; empty = any
    required_signers: int
    cooling_period_seconds: int = 0
    dual_confirmation: bool = False

    def matches(
        self,
        *,
        asset_class: AssetClass,
        amount_minor: int,
        jurisdiction: str,
        kind: MovementKind,
    ) -> bool:
        if self.asset_class != asset_class:
            return False
        if amount_minor < self.min_minor_units:
            return False
        if self.max_minor_units is not None and amount_minor >= self.max_minor_units:
            return False
        if self.jurisdictions and jurisdiction.upper() not in self.jurisdictions:
            return False
        if self.kinds and kind not in self.kinds:
            return False
        return True


@dataclass(frozen=True)
class CustodyDecision:
    decision: CustodyDecisionType
    required_signers: int
    cooling_period_seconds: int
    dual_confirmation: bool
    reason: str
    matched_rule_index: Optional[int] = None

    @property
    def allowed(self) -> bool:
        return self.decision != CustodyDecisionType.DENY

    def to_dict(self) -> dict:
        return {
            "decision": self.decision.value,
            "requiredSigners": self.required_signers,
            "coolingPeriodSeconds": self.cooling_period_seconds,
            "dualConfirmation": self.dual_confirmation,
            "reason": self.reason,
            "matchedRuleIndex": self.matched_rule_index,
        }


@dataclass
class CustodyPolicyEngine:
    """Evaluates proposed movements against ordered custody rules."""

    rules: List[CustodyPolicyRule] = field(default_factory=list)
    #: when armed, ALL movements are denied (emergency halt).
    emergency_halt: bool = False

    def add_rule(self, rule: CustodyPolicyRule) -> None:
        self.rules.append(rule)

    def evaluate(
        self,
        *,
        asset_class: AssetClass,
        amount_minor: int,
        jurisdiction: str,
        kind: MovementKind,
    ) -> CustodyDecision:
        if amount_minor < 0:
            return CustodyDecision(
                CustodyDecisionType.DENY, 0, 0, False, "negative amount"
            )
        if self.emergency_halt:
            return CustodyDecision(
                CustodyDecisionType.DENY,
                0,
                0,
                False,
                "emergency halt is armed — all custody movements blocked",
            )
        # First matching rule wins; order rules most-specific first.
        for idx, rule in enumerate(self.rules):
            if rule.matches(
                asset_class=asset_class,
                amount_minor=amount_minor,
                jurisdiction=jurisdiction,
                kind=kind,
            ):
                decision_type = (
                    CustodyDecisionType.ALLOW_WITH_APPROVALS
                    if rule.required_signers > 1 or rule.dual_confirmation
                    else CustodyDecisionType.ALLOW
                )
                return CustodyDecision(
                    decision=decision_type,
                    required_signers=rule.required_signers,
                    cooling_period_seconds=rule.cooling_period_seconds,
                    dual_confirmation=rule.dual_confirmation,
                    reason=f"matched custody rule #{idx}",
                    matched_rule_index=idx,
                )
        # Fail closed: no rule matched.
        return CustodyDecision(
            CustodyDecisionType.DENY,
            0,
            0,
            False,
            "no custody rule matched — denied by fail-closed default",
        )
