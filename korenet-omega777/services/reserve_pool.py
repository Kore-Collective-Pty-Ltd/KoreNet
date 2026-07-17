"""Reserve Pool — Multi-asset stabilization pool backing KUSDv2.

Assets: fiat, BTC, gold, bonds
Functions: stabilize NAV, back supply, fund redemptions
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class PoolAsset:
    asset: str
    balance: Decimal = Decimal("0")
    locked: Decimal = Decimal("0")

    @property
    def available(self) -> Decimal:
        return self.balance - self.locked


class ReservePool:
    """Multi-asset reserve pool for KUSDv2 stability.

    Functions:
    - Stabilize NAV during market stress
    - Back circulating supply
    - Fund redemptions on demand
    """

    def __init__(self) -> None:
        self._assets: dict[str, PoolAsset] = {
            "fiat": PoolAsset("fiat"),
            "btc": PoolAsset("btc"),
            "gold": PoolAsset("gold"),
            "bonds": PoolAsset("bonds"),
        }

    def deposit(self, asset: str, amount: Decimal) -> None:
        if asset not in self._assets:
            raise ValueError(f"unsupported asset: {asset}")
        if amount <= 0:
            raise ValueError("amount must be positive")
        self._assets[asset].balance += amount
        logger.info("reserve_deposit", asset=asset, amount=str(amount))

    def withdraw(self, asset: str, amount: Decimal) -> None:
        if asset not in self._assets:
            raise ValueError(f"unsupported asset: {asset}")
        pool_asset = self._assets[asset]
        if amount > pool_asset.available:
            raise ValueError(f"insufficient available {asset}: {pool_asset.available}")
        pool_asset.balance -= amount
        logger.info("reserve_withdrawal", asset=asset, amount=str(amount))

    def lock_for_redemption(self, asset: str, amount: Decimal) -> None:
        pool_asset = self._assets[asset]
        if amount > pool_asset.available:
            raise ValueError(f"cannot lock more than available")
        pool_asset.locked += amount

    def release_lock(self, asset: str, amount: Decimal) -> None:
        pool_asset = self._assets[asset]
        pool_asset.locked = max(Decimal("0"), pool_asset.locked - amount)

    @property
    def total_value_usd(self) -> Decimal:
        # In production, prices would be fetched from oracle
        return sum(a.balance for a in self._assets.values())

    def get_status(self) -> dict:
        return {
            "total_value_usd": str(self.total_value_usd),
            "assets": {
                k: {
                    "balance": str(v.balance),
                    "locked": str(v.locked),
                    "available": str(v.available),
                }
                for k, v in self._assets.items()
            },
        }
