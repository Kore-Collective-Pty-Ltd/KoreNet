"""USETTL universal-settlement rail adapters."""

from banking.usettl.adapters import (
    MasterQuantumRailAdapter,
    Omega111RailAdapter,
    OmegaSupremeRailAdapter,
    SovereignRailAdapter,
)
from banking.usettl.base import RAIL_TIERS, UsettlRailAdapter

__all__ = [
    "MasterQuantumRailAdapter",
    "Omega111RailAdapter",
    "OmegaSupremeRailAdapter",
    "SovereignRailAdapter",
    "RAIL_TIERS",
    "UsettlRailAdapter",
    "build_usettl_adapters",
]


def build_usettl_adapters(event_bus, settlement_engine):
    """Construct all four USETTL rail tiers against the shared real settlement engine."""
    return {
        "SOVEREIGN": SovereignRailAdapter(event_bus, settlement_engine),
        "MASTERQUANTUM": MasterQuantumRailAdapter(event_bus, settlement_engine),
        "OMEGASUPREME": OmegaSupremeRailAdapter(event_bus, settlement_engine),
        "OMEGA111": Omega111RailAdapter(event_bus, settlement_engine),
    }
