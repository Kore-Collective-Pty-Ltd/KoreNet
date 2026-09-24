"""Global Bloc Expansion System — Multi-region economic bloc builder.

Bloc 1: Africa + Gulf
Bloc 2: Asia
Bloc 3: Europe

Connect: Africa ↔ Gulf ↔ Asia ↔ Europe
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class BlocStatus(str, Enum):
    PLANNING = "planning"
    SEEDING = "seeding"
    ACTIVE = "active"
    EXPANDING = "expanding"


@dataclass
class BlocMember:
    name: str
    jurisdiction: str
    joined_phase: int
    kusdv2_allocation_usd: Decimal = Decimal("0")


@dataclass
class Bloc:
    id: str
    name: str
    regions: list[str]
    status: BlocStatus = BlocStatus.PLANNING
    members: list[BlocMember] = field(default_factory=list)
    total_volume_usd: Decimal = Decimal("0")
    connections: list[str] = field(default_factory=list)  # connected bloc IDs


class GlobalBlocExpansion:
    """Manages multi-region economic bloc formation and interconnection.

    Monetary Loop: Liquidity → Trade → Demand → Reserves → NAV ↑ → Expansion
    """

    def __init__(self) -> None:
        self._blocs: dict[str, Bloc] = {
            "bloc-1": Bloc(
                id="bloc-1",
                name="Africa + Gulf",
                regions=["Africa", "Gulf"],
                connections=["bloc-2"],
            ),
            "bloc-2": Bloc(
                id="bloc-2",
                name="Asia",
                regions=["Asia"],
                connections=["bloc-1", "bloc-3"],
            ),
            "bloc-3": Bloc(
                id="bloc-3",
                name="Europe",
                regions=["Europe"],
                connections=["bloc-2"],
            ),
        }

    def seed_bloc(self, bloc_id: str, capital_usd: Decimal) -> None:
        """Seed a bloc with initial capital."""
        bloc = self._blocs.get(bloc_id)
        if not bloc:
            raise ValueError(f"unknown bloc: {bloc_id}")
        bloc.status = BlocStatus.SEEDING
        bloc.total_volume_usd += capital_usd
        logger.info("bloc_seeded", id=bloc_id, capital_usd=str(capital_usd))

    def activate_bloc(self, bloc_id: str) -> None:
        bloc = self._blocs.get(bloc_id)
        if not bloc:
            raise ValueError(f"unknown bloc: {bloc_id}")
        bloc.status = BlocStatus.ACTIVE
        logger.info("bloc_activated", id=bloc_id, name=bloc.name)

    def add_member(self, bloc_id: str, member: BlocMember) -> None:
        bloc = self._blocs.get(bloc_id)
        if not bloc:
            raise ValueError(f"unknown bloc: {bloc_id}")
        bloc.members.append(member)
        logger.info("bloc_member_added", bloc=bloc_id, member=member.name)

    def record_cross_bloc_trade(self, from_bloc: str, to_bloc: str, volume_usd: Decimal) -> None:
        """Record a trade flowing between two connected blocs."""
        bloc_a = self._blocs.get(from_bloc)
        bloc_b = self._blocs.get(to_bloc)
        if not bloc_a or not bloc_b:
            raise ValueError("invalid bloc IDs")
        if to_bloc not in bloc_a.connections:
            raise ValueError(f"blocs {from_bloc} and {to_bloc} are not connected")

        bloc_a.total_volume_usd += volume_usd
        bloc_b.total_volume_usd += volume_usd
        logger.info(
            "cross_bloc_trade",
            from_bloc=from_bloc,
            to_bloc=to_bloc,
            volume_usd=str(volume_usd),
        )

    def get_expansion_status(self) -> dict:
        return {
            "blocs": {
                k: {
                    "name": v.name,
                    "regions": v.regions,
                    "status": v.status,
                    "members_count": len(v.members),
                    "total_volume_usd": str(v.total_volume_usd),
                    "connections": v.connections,
                }
                for k, v in self._blocs.items()
            },
            "total_global_volume_usd": str(
                sum(b.total_volume_usd for b in self._blocs.values())
            ),
            "interconnections": [
                f"{k} ↔ {c}"
                for k, v in self._blocs.items()
                for c in v.connections
                if k < c  # avoid duplicates
            ],
        }
