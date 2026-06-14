"""Treasury Engine — Portfolio rebalancing, yield optimization, NAV stabilization."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class AssetPosition:
    asset: str
    value_usd: Decimal
    target_weight: Decimal
    actual_weight: Decimal = Decimal("0")

    @property
    def drift_bps(self) -> int:
        return int((self.actual_weight - self.target_weight) * 10000)


@dataclass
class RebalanceOrder:
    asset: str
    action: str  # "buy" | "sell"
    amount_usd: Decimal
    reason: str


class TreasuryEngine:
    """Manages the multi-asset reserve portfolio backing KUSDv2.

    Assets: fiat, BTC, gold, bonds
    Functions: stabilize NAV, back supply, fund redemptions
    """

    def __init__(self) -> None:
        self._positions: dict[str, AssetPosition] = {
            "fiat": AssetPosition("fiat", Decimal("0"), Decimal("0.40")),
            "btc": AssetPosition("btc", Decimal("0"), Decimal("0.30")),
            "gold": AssetPosition("gold", Decimal("0"), Decimal("0.15")),
            "bonds": AssetPosition("bonds", Decimal("0"), Decimal("0.15")),
        }
        self._rebalance_threshold_bps: int = 200  # 2% drift triggers rebalance

    @property
    def total_value(self) -> Decimal:
        return sum(p.value_usd for p in self._positions.values())

    def update_position(self, asset: str, value_usd: Decimal) -> None:
        if asset not in self._positions:
            raise ValueError(f"unknown asset: {asset}")
        self._positions[asset].value_usd = value_usd
        self._recalculate_weights()

    def _recalculate_weights(self) -> None:
        total = self.total_value
        if total == 0:
            return
        for p in self._positions.values():
            p.actual_weight = p.value_usd / total

    def check_rebalance_needed(self) -> list[RebalanceOrder]:
        """Determine if portfolio rebalancing is needed."""
        orders: list[RebalanceOrder] = []
        total = self.total_value
        if total == 0:
            return orders

        for p in self._positions.values():
            if abs(p.drift_bps) > self._rebalance_threshold_bps:
                target_value = p.target_weight * total
                delta = target_value - p.value_usd
                action = "buy" if delta > 0 else "sell"
                orders.append(
                    RebalanceOrder(
                        asset=p.asset,
                        action=action,
                        amount_usd=abs(delta),
                        reason=f"drift={p.drift_bps}bps exceeds threshold",
                    )
                )
        if orders:
            logger.info("rebalance_needed", orders_count=len(orders))
        return orders

    def get_portfolio(self) -> dict:
        return {
            "total_value_usd": str(self.total_value),
            "positions": {
                k: {
                    "value_usd": str(v.value_usd),
                    "target_weight": str(v.target_weight),
                    "actual_weight": str(v.actual_weight),
                    "drift_bps": v.drift_bps,
                }
                for k, v in self._positions.items()
            },
        }
