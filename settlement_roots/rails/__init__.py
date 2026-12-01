"""Route adapters for the settlement roots: ZAR EFT/RTGS, USD ACH/FEDWIRE."""
from .base import BankGateway, RailAdapter
from .eft import EftRailAdapter
from .rtgs import RtgsRailAdapter
from .ach import AchRailAdapter
from .fedwire import FedwireRailAdapter

ADAPTERS = {
    "EFT": EftRailAdapter,
    "RTGS": RtgsRailAdapter,
    "ACH": AchRailAdapter,
    "FEDWIRE": FedwireRailAdapter,
}

__all__ = ["RailAdapter", "BankGateway", "EftRailAdapter", "RtgsRailAdapter",
           "AchRailAdapter", "FedwireRailAdapter", "ADAPTERS"]
