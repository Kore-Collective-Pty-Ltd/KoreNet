"""Exchange Inventory Manager — Real-time balance tracking across venues.

Tracks KUSDv2, BTC, USDC, USDT balances across all exchanges to:
- Feed routing decisions (route to exchange with inventory)
- Trigger rebalancing when skewed
- Calculate total system liquidity
- Detect stuck/missing funds
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ExchangeBalance:
    exchange: str
    asset: str
    total: Decimal = Decimal("0")
    available: Decimal = Decimal("0")
    locked: Decimal = Decimal("0")  # in open orders
    updated_at: float = field(default_factory=time.time)

    @property
    def utilization_pct(self) -> Decimal:
        if self.total == 0:
            return Decimal("0")
        return (self.locked / self.total) * 100


@dataclass
class RebalanceSignal:
    from_exchange: str
    to_exchange: str
    asset: str
    amount: Decimal
    reason: str


class ExchangeInventoryManager:
    """Tracks and rebalances inventory across all connected exchanges."""

    TRACKED_ASSETS = ["KUSDv2", "BTC", "USDC", "USDT"]
    EXCHANGES = ["binance", "kraken", "coinbase", "bybit"]

    def __init__(self, rebalance_threshold_pct: Decimal = Decimal("30")) -> None:
        self._threshold = rebalance_threshold_pct
        self._balances: dict[str, dict[str, ExchangeBalance]] = {}  # exchange → asset → balance
        for ex in self.EXCHANGES:
            self._balances[ex] = {}

    def update_balance(self, exchange: str, asset: str, total: Decimal,
                       available: Decimal, locked: Decimal) -> None:
        """Update balance for an exchange/asset pair."""
        if exchange not in self._balances:
            self._balances[exchange] = {}
        self._balances[exchange][asset] = ExchangeBalance(
            exchange=exchange, asset=asset,
            total=total, available=available, locked=locked,
        )

    def get_balance(self, exchange: str, asset: str) -> ExchangeBalance | None:
        return self._balances.get(exchange, {}).get(asset)

    def get_total_by_asset(self, asset: str) -> Decimal:
        """Total balance of an asset across all exchanges."""
        return sum(
            bal.total
            for ex_bals in self._balances.values()
            for a, bal in ex_bals.items()
            if a == asset
        )

    def get_available_by_asset(self, asset: str) -> Decimal:
        return sum(
            bal.available
            for ex_bals in self._balances.values()
            for a, bal in ex_bals.items()
            if a == asset
        )

    def check_rebalance(self, asset: str) -> list[RebalanceSignal]:
        """Check if inventory for an asset needs rebalancing across exchanges."""
        signals: list[RebalanceSignal] = []

        asset_balances = [
            (ex, bal) for ex, bals in self._balances.items()
            for a, bal in bals.items() if a == asset
        ]
        if len(asset_balances) < 2:
            return signals

        total = sum(bal.available for _, bal in asset_balances)
        if total == 0:
            return signals

        target_per_exchange = total / Decimal(len(asset_balances))

        # Find exchanges over/under target
        over: list[tuple[str, Decimal]] = []
        under: list[tuple[str, Decimal]] = []

        for ex, bal in asset_balances:
            deviation_pct = abs(bal.available - target_per_exchange) / target_per_exchange * 100
            if deviation_pct > self._threshold:
                if bal.available > target_per_exchange:
                    over.append((ex, bal.available - target_per_exchange))
                else:
                    under.append((ex, target_per_exchange - bal.available))

        # Match over → under
        for from_ex, surplus in over:
            for to_ex, deficit in under:
                amount = min(surplus, deficit)
                if amount > 0:
                    signals.append(RebalanceSignal(
                        from_exchange=from_ex, to_exchange=to_ex,
                        asset=asset, amount=amount,
                        reason=f"inventory skew > {self._threshold}%",
                    ))

        if signals:
            logger.info("inventory_rebalance_signals", asset=asset, count=len(signals))
        return signals

    def get_inventory_snapshot(self) -> dict:
        """Complete inventory snapshot across all exchanges."""
        snapshot: dict = {"exchanges": {}, "totals": {}}

        for ex, bals in self._balances.items():
            snapshot["exchanges"][ex] = {
                asset: {
                    "total": str(bal.total),
                    "available": str(bal.available),
                    "locked": str(bal.locked),
                    "utilization_pct": str(bal.utilization_pct),
                }
                for asset, bal in bals.items()
            }

        for asset in self.TRACKED_ASSETS:
            snapshot["totals"][asset] = {
                "total": str(self.get_total_by_asset(asset)),
                "available": str(self.get_available_by_asset(asset)),
            }

        return snapshot
