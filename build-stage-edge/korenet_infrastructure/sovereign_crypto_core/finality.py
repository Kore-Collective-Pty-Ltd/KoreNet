"""Enhancement #39 — Finality abstraction layer.

A single vocabulary for "is this settled?" across heterogeneous rails:

  * RTGS        — settled on posting (instant finality, 1 "confirmation").
  * SWIFT/gpi   — finality on beneficiary credit confirmation.
  * Ethereum    — probabilistic then economic finality (N confirmations).
  * Solana-fast — fast finality (few confirmations).
  * Bitcoin     — confirmation-depth model (e.g. 6 blocks).

Finality thresholds are encoded per (rail, asset, corridor) and evaluated
against observed confirmations to yield a canonical
``OperationStatus`` (PENDING / PROVISIONAL / FINAL). Fail-closed: an unknown
rail/asset has NO default finality and must be configured explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional, Tuple

from .envelope import OperationStatus
from .errors import FinalityError


class RailFamily(str, Enum):
    RTGS = "RTGS"
    SWIFT_GPI = "SWIFT_GPI"
    ETHEREUM = "ETHEREUM"
    SOLANA_FAST = "SOLANA_FAST"
    BITCOIN = "BITCOIN"
    INTERNAL_LEDGER = "INTERNAL_LEDGER"


@dataclass(frozen=True)
class FinalityRule:
    """Confirmation thresholds for a rail/asset/corridor combination."""

    rail: RailFamily
    asset: str
    corridor: str
    provisional_confirmations: int
    final_confirmations: int
    max_reorg_depth: int = 0

    def __post_init__(self) -> None:
        if self.provisional_confirmations < 0 or self.final_confirmations < 0:
            raise FinalityError("confirmation thresholds must be non-negative")
        if self.final_confirmations < self.provisional_confirmations:
            raise FinalityError(
                "final_confirmations must be >= provisional_confirmations"
            )

    def evaluate(self, confirmations: int) -> OperationStatus:
        if confirmations < 0:
            raise FinalityError("confirmations must be non-negative")
        if confirmations >= self.final_confirmations:
            return OperationStatus.FINAL
        if confirmations >= self.provisional_confirmations:
            return OperationStatus.PROVISIONAL
        return OperationStatus.PENDING


@dataclass
class FinalityRegistry:
    """Fail-closed registry of finality rules keyed by (rail, asset, corridor)."""

    _rules: Dict[Tuple[str, str, str], FinalityRule] = field(default_factory=dict)

    def register(self, rule: FinalityRule) -> None:
        self._rules[(rule.rail.value, rule.asset.upper(), rule.corridor.upper())] = rule

    def resolve(self, rail: RailFamily, asset: str, corridor: str) -> FinalityRule:
        a, c = asset.upper(), corridor.upper()
        # Fallback ladder, most-specific first, before failing closed.
        for key in ((a, c), (a, "*"), ("*", c), ("*", "*")):
            rule = self._rules.get((rail.value, key[0], key[1]))
            if rule is not None:
                return rule
        raise FinalityError(
            f"no finality rule for rail={rail.value} asset={asset} "
            f"corridor={corridor}; refusing to assume finality"
        )

    def status(
        self, rail: RailFamily, asset: str, corridor: str, confirmations: int
    ) -> OperationStatus:
        return self.resolve(rail, asset, corridor).evaluate(confirmations)

    def is_final(
        self, rail: RailFamily, asset: str, corridor: str, confirmations: int
    ) -> bool:
        return (
            self.status(rail, asset, corridor, confirmations) == OperationStatus.FINAL
        )


def default_registry() -> FinalityRegistry:
    """Sensible, conservative defaults; corridors override as onboarded."""
    reg = FinalityRegistry()
    reg.register(
        FinalityRule(RailFamily.INTERNAL_LEDGER, "*", "*", 1, 1, max_reorg_depth=0)
    )
    reg.register(FinalityRule(RailFamily.RTGS, "*", "*", 1, 1, max_reorg_depth=0))
    reg.register(FinalityRule(RailFamily.SWIFT_GPI, "*", "*", 0, 1, max_reorg_depth=0))
    reg.register(FinalityRule(RailFamily.BITCOIN, "BTC", "*", 1, 6, max_reorg_depth=6))
    reg.register(
        FinalityRule(RailFamily.ETHEREUM, "ETH", "*", 12, 64, max_reorg_depth=64)
    )
    reg.register(
        FinalityRule(RailFamily.SOLANA_FAST, "SOL", "*", 1, 32, max_reorg_depth=32)
    )
    return reg
