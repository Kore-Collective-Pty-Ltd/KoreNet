"""NAV Oracle — Real-time Net Asset Value calculation for KUSDv2."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ReserveSnapshot:
    fiat_reserves_usd: Decimal = Decimal("0")
    btc_value_usd: Decimal = Decimal("0")
    gold_value_usd: Decimal = Decimal("0")
    bond_value_usd: Decimal = Decimal("0")
    circulating_supply: Decimal = Decimal("1")
    timestamp: float = field(default_factory=time.time)

    @property
    def total_reserves(self) -> Decimal:
        return (
            self.fiat_reserves_usd
            + self.btc_value_usd
            + self.gold_value_usd
            + self.bond_value_usd
        )

    @property
    def nav(self) -> Decimal:
        if self.circulating_supply <= 0:
            return Decimal("0")
        return self.total_reserves / self.circulating_supply


class NAVOracle:
    """Calculates and serves the authoritative NAV for KUSDv2.

    NAV = (fiat_reserves + BTC_value + gold_value + bond_value) / circulating_supply
    """

    def __init__(self, staleness_threshold_s: int = 30) -> None:
        self._staleness_threshold_s = staleness_threshold_s
        self._snapshot: ReserveSnapshot = ReserveSnapshot()
        self._history: list[ReserveSnapshot] = []

    @property
    def current_nav(self) -> Decimal:
        return self._snapshot.nav

    @property
    def is_stale(self) -> bool:
        return (time.time() - self._snapshot.timestamp) > self._staleness_threshold_s

    def update_reserves(self, snapshot: ReserveSnapshot) -> None:
        """Update the reserve snapshot — typically called by treasury-engine feeds."""
        if snapshot.circulating_supply <= 0:
            raise ValueError("circulating_supply must be positive")
        self._history.append(self._snapshot)
        self._snapshot = snapshot
        logger.info(
            "nav_updated",
            nav=str(self._snapshot.nav),
            total_reserves=str(self._snapshot.total_reserves),
            circulating_supply=str(self._snapshot.circulating_supply),
        )

    def get_nav(self) -> dict:
        """Return current NAV with staleness status."""
        if self.is_stale:
            logger.warning("nav_stale", age_s=time.time() - self._snapshot.timestamp)
        return {
            "nav": str(self._snapshot.nav),
            "total_reserves_usd": str(self._snapshot.total_reserves),
            "fiat_usd": str(self._snapshot.fiat_reserves_usd),
            "btc_usd": str(self._snapshot.btc_value_usd),
            "gold_usd": str(self._snapshot.gold_value_usd),
            "bond_usd": str(self._snapshot.bond_value_usd),
            "circulating_supply": str(self._snapshot.circulating_supply),
            "timestamp": self._snapshot.timestamp,
            "stale": self.is_stale,
        }
