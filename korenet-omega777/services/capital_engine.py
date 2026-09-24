"""Capital Engine — Fee recycling and capital compounding.

Cycle: Liquidity → trades → fees → reinvest → reserves ↑

Continuously recycles trading profits back into reserves
to grow NAV and expand the system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class FeeSource(str, Enum):
    TRADING = "trading"
    SPREAD = "spread"
    CORRIDOR = "corridor"
    ONBOARDING = "onboarding"
    REDEMPTION = "redemption"


@dataclass
class FeeEvent:
    source: FeeSource
    amount_usd: Decimal
    exchange: str | None = None
    reinvested: bool = False


class CapitalEngine:
    """Recycles capital: Liquidity → trades → fees → reinvest → reserves ↑

    Tracks all fee income from:
    - Trading fees (execution spread capture)
    - Liquidity provision spreads
    - Corridor transaction fees
    - Onboarding fees
    - Redemption fees

    Then reinvests into reserves to grow NAV.
    """

    def __init__(self, reinvestment_ratio: Decimal = Decimal("0.80")) -> None:
        self._reinvestment_ratio = reinvestment_ratio  # 80% reinvested, 20% operational
        self._total_fees_earned: Decimal = Decimal("0")
        self._total_reinvested: Decimal = Decimal("0")
        self._total_operational: Decimal = Decimal("0")
        self._fee_events: list[FeeEvent] = []

    def record_fee(self, source: FeeSource, amount_usd: Decimal, exchange: str | None = None) -> None:
        """Record a fee earned from any source."""
        if amount_usd <= 0:
            return

        self._total_fees_earned += amount_usd
        event = FeeEvent(source=source, amount_usd=amount_usd, exchange=exchange)
        self._fee_events.append(event)
        logger.info("fee_recorded", source=source, amount_usd=str(amount_usd))

    def process_reinvestment(self) -> tuple[Decimal, Decimal]:
        """Process pending fees into reinvestment and operational pools.

        Returns (reinvested_amount, operational_amount).
        """
        pending = sum(
            e.amount_usd for e in self._fee_events if not e.reinvested
        )
        if pending <= 0:
            return Decimal("0"), Decimal("0")

        reinvest_amount = pending * self._reinvestment_ratio
        operational_amount = pending - reinvest_amount

        self._total_reinvested += reinvest_amount
        self._total_operational += operational_amount

        # Mark all as reinvested
        for e in self._fee_events:
            e.reinvested = True

        logger.info(
            "capital_recycled",
            reinvested_usd=str(reinvest_amount),
            operational_usd=str(operational_amount),
            total_reinvested=str(self._total_reinvested),
        )
        return reinvest_amount, operational_amount

    def get_status(self) -> dict:
        return {
            "total_fees_earned_usd": str(self._total_fees_earned),
            "total_reinvested_usd": str(self._total_reinvested),
            "total_operational_usd": str(self._total_operational),
            "reinvestment_ratio": str(self._reinvestment_ratio),
            "pending_fees_usd": str(
                sum(e.amount_usd for e in self._fee_events if not e.reinvested)
            ),
            "fee_breakdown": {
                source.value: str(
                    sum(e.amount_usd for e in self._fee_events if e.source == source)
                )
                for source in FeeSource
            },
        }
