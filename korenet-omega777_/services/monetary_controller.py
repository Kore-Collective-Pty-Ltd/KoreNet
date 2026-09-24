"""Monetary Controller — Mint/burn logic for KUSDv2 supply management."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class SupplyAction(str, Enum):
    MINT = "mint"
    BURN = "burn"
    HOLD = "hold"


@dataclass
class SupplyEvent:
    action: SupplyAction
    amount: Decimal
    reason: str
    nav_at_execution: Decimal
    price_at_execution: Decimal


class MonetaryController:
    """Controls KUSDv2 supply via mint/burn tied to reserves.

    Rules:
    - Mint only when new reserves deposited
    - Burn only when reserves redeemed
    - Supply always ≤ total_reserves (reserve_ratio ≥ 1.0)
    """

    def __init__(self, reserve_ratio_min: Decimal = Decimal("1.0")) -> None:
        self._reserve_ratio_min = reserve_ratio_min
        self._circulating_supply = Decimal("0")
        self._total_reserves = Decimal("0")
        self._events: list[SupplyEvent] = []

    @property
    def circulating_supply(self) -> Decimal:
        return self._circulating_supply

    @property
    def reserve_ratio(self) -> Decimal:
        if self._circulating_supply == 0:
            return Decimal("Infinity")
        return self._total_reserves / self._circulating_supply

    def deposit_reserves(self, amount_usd: Decimal) -> None:
        """Record new reserves entering the system."""
        if amount_usd <= 0:
            raise ValueError("deposit amount must be positive")
        self._total_reserves += amount_usd
        logger.info("reserves_deposited", amount=str(amount_usd), total=str(self._total_reserves))

    def redeem_reserves(self, amount_usd: Decimal) -> None:
        """Record reserves leaving the system (redemption)."""
        if amount_usd <= 0:
            raise ValueError("redeem amount must be positive")
        if amount_usd > self._total_reserves:
            raise ValueError("insufficient reserves for redemption")
        self._total_reserves -= amount_usd
        logger.info("reserves_redeemed", amount=str(amount_usd), total=str(self._total_reserves))

    def mint(self, amount: Decimal, nav: Decimal, price: Decimal) -> SupplyEvent:
        """Mint new KUSDv2 — only if backed by reserves."""
        if amount <= 0:
            raise ValueError("mint amount must be positive")

        new_supply = self._circulating_supply + amount
        projected_ratio = self._total_reserves / new_supply if new_supply > 0 else Decimal("0")

        if projected_ratio < self._reserve_ratio_min:
            raise ValueError(
                f"mint would breach reserve ratio: {projected_ratio} < {self._reserve_ratio_min}"
            )

        self._circulating_supply = new_supply
        event = SupplyEvent(
            action=SupplyAction.MINT,
            amount=amount,
            reason="reserve-backed mint",
            nav_at_execution=nav,
            price_at_execution=price,
        )
        self._events.append(event)
        logger.info("kusdv2_minted", amount=str(amount), supply=str(self._circulating_supply))
        return event

    def burn(self, amount: Decimal, nav: Decimal, price: Decimal) -> SupplyEvent:
        """Burn KUSDv2 — reduces supply."""
        if amount <= 0:
            raise ValueError("burn amount must be positive")
        if amount > self._circulating_supply:
            raise ValueError("cannot burn more than circulating supply")

        self._circulating_supply -= amount
        event = SupplyEvent(
            action=SupplyAction.BURN,
            amount=amount,
            reason="supply contraction",
            nav_at_execution=nav,
            price_at_execution=price,
        )
        self._events.append(event)
        logger.info("kusdv2_burned", amount=str(amount), supply=str(self._circulating_supply))
        return event

    def get_status(self) -> dict:
        return {
            "circulating_supply": str(self._circulating_supply),
            "total_reserves_usd": str(self._total_reserves),
            "reserve_ratio": str(self.reserve_ratio),
            "events_count": len(self._events),
        }
