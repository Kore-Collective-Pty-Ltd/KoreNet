"""Enhancement #22 — Singleness-of-money model.

Enforces the "singleness of money" principle: every registered form of money
must be redeemable at par (1:1) into its anchor form, within a bounded
deviation tolerance. A form whose observed exchange ratio drifts beyond the
tolerance is flagged as de-pegged and par redemption is refused (fail-closed).

Ratios are expressed in basis points where 10000 bps = par (1.0000).
Redemption amounts are integer minor units.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Tuple

from .errors import SovereignCoreError

PAR_BPS = 10_000


class SinglenessError(SovereignCoreError):
    code = "SINGLENESS_OF_MONEY_ERROR"
    category = "compliance"


class MoneyClass(str, Enum):
    CENTRAL_BANK = "CENTRAL_BANK"
    COMMERCIAL_BANK_DEPOSIT = "COMMERCIAL_BANK_DEPOSIT"
    TOKENIZED_DEPOSIT = "TOKENIZED_DEPOSIT"
    STABLECOIN = "STABLECOIN"
    EMONEY = "EMONEY"


@dataclass(frozen=True)
class RedemptionRule:
    money_class: MoneyClass
    currency: str
    redeemable_into: MoneyClass
    max_deviation_bps: int

    def __post_init__(self) -> None:
        if not self.currency:
            raise SinglenessError("currency is required")
        if self.money_class == self.redeemable_into:
            raise SinglenessError("a money class cannot redeem into itself")
        if self.max_deviation_bps < 0:
            raise SinglenessError("max_deviation_bps must be non-negative")


@dataclass(frozen=True)
class ParVerdict:
    money_class: MoneyClass
    currency: str
    observed_ratio_bps: int
    deviation_bps: int
    at_par: bool
    within_tolerance: bool


class SinglenessRegistry:
    def __init__(self) -> None:
        self._rules: Dict[Tuple[MoneyClass, str], RedemptionRule] = {}

    def register(self, rule: RedemptionRule) -> None:
        key = (rule.money_class, rule.currency)
        if key in self._rules:
            raise SinglenessError(
                f"rule already registered for {rule.money_class.value}/{rule.currency}"
            )
        self._rules[key] = rule

    def _rule(self, money_class: MoneyClass, currency: str) -> RedemptionRule:
        rule = self._rules.get((money_class, currency))
        if rule is None:
            raise SinglenessError(
                f"no redemption rule for {money_class.value}/{currency} "
                f"(fail-closed)"
            )
        return rule

    def check_par(
        self, money_class: MoneyClass, currency: str, observed_ratio_bps: int
    ) -> ParVerdict:
        if observed_ratio_bps <= 0:
            raise SinglenessError("observed_ratio_bps must be positive")
        rule = self._rule(money_class, currency)
        deviation = abs(observed_ratio_bps - PAR_BPS)
        return ParVerdict(
            money_class=money_class,
            currency=currency,
            observed_ratio_bps=observed_ratio_bps,
            deviation_bps=deviation,
            at_par=deviation == 0,
            within_tolerance=deviation <= rule.max_deviation_bps,
        )

    def redeem_at_par(
        self,
        money_class: MoneyClass,
        currency: str,
        amount_minor: int,
        observed_ratio_bps: int,
    ) -> int:
        """Redeem into the anchor at par; refuse if de-pegged beyond tolerance."""
        if amount_minor <= 0:
            raise SinglenessError("amount_minor must be positive")
        verdict = self.check_par(money_class, currency, observed_ratio_bps)
        if not verdict.within_tolerance:
            raise SinglenessError(
                f"{money_class.value}/{currency} de-pegged: deviation "
                f"{verdict.deviation_bps} bps exceeds tolerance; par redemption refused"
            )
        # Singleness holds -> 1:1 par redemption into the anchor form.
        return amount_minor
