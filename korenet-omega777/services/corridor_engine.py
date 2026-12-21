"""Corridor Engine — Trade corridor management.

Active Corridors:
- Africa ↔ Gulf
- Gulf ↔ Asia

Uses KUSDv2 for: commodities, energy, manufacturing
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class CorridorStatus(str, Enum):
    ACTIVE = "active"
    PENDING = "pending"
    SUSPENDED = "suspended"


@dataclass
class TradeFlow:
    corridor_id: str
    direction: str
    volume_usd: Decimal = Decimal("0")
    trade_count: int = 0


@dataclass
class Corridor:
    id: str
    name: str
    region_a: str
    region_b: str
    status: CorridorStatus = CorridorStatus.PENDING
    allocated_capital_usd: Decimal = Decimal("0")
    sectors: list[str] = field(default_factory=list)
    flows: list[TradeFlow] = field(default_factory=list)


class CorridorEngine:
    """Manages sovereign trade corridors using KUSDv2."""

    def __init__(self) -> None:
        self._corridors: dict[str, Corridor] = {
            "africa-gulf": Corridor(
                id="africa-gulf",
                name="Africa ↔ Gulf",
                region_a="Africa",
                region_b="Gulf",
                sectors=["commodities", "energy"],
            ),
            "gulf-asia": Corridor(
                id="gulf-asia",
                name="Gulf ↔ Asia",
                region_a="Gulf",
                region_b="Asia",
                sectors=["energy", "manufacturing"],
            ),
            "asia-europe": Corridor(
                id="asia-europe",
                name="Asia ↔ Europe",
                region_a="Asia",
                region_b="Europe",
                sectors=["manufacturing", "technology"],
            ),
        }

    def activate_corridor(self, corridor_id: str, capital_usd: Decimal) -> None:
        corridor = self._corridors.get(corridor_id)
        if not corridor:
            raise ValueError(f"unknown corridor: {corridor_id}")
        corridor.status = CorridorStatus.ACTIVE
        corridor.allocated_capital_usd = capital_usd
        logger.info("corridor_activated", id=corridor_id, capital_usd=str(capital_usd))

    def record_trade(self, corridor_id: str, direction: str, volume_usd: Decimal) -> None:
        corridor = self._corridors.get(corridor_id)
        if not corridor:
            raise ValueError(f"unknown corridor: {corridor_id}")
        if corridor.status != CorridorStatus.ACTIVE:
            raise ValueError(f"corridor {corridor_id} not active")

        flow = next((f for f in corridor.flows if f.direction == direction), None)
        if not flow:
            flow = TradeFlow(corridor_id=corridor_id, direction=direction)
            corridor.flows.append(flow)
        flow.volume_usd += volume_usd
        flow.trade_count += 1

    def get_status(self) -> dict:
        return {
            "corridors": {
                k: {
                    "name": v.name,
                    "status": v.status,
                    "capital_usd": str(v.allocated_capital_usd),
                    "sectors": v.sectors,
                    "total_volume_usd": str(sum(f.volume_usd for f in v.flows)),
                    "trade_count": sum(f.trade_count for f in v.flows),
                }
                for k, v in self._corridors.items()
            }
        }
