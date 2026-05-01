"""
KoreNet Banking Rails Integration
Real banking rail connectors for South African payment infrastructure.

Supports:
- PASA EFT (Electronic Funds Transfer)
- PASA PayShap (Real-time low-value)
- SAMOS RTGS (Real-time Gross Settlement via SARB)
- Standard Bank Business Online API
- Open Banking (PSD2/SA equivalent)
- SWIFT gpi (cross-border)

All connectors implement the BankingRailConnector interface.
"""

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .sa_rail_connector import SARailConnector
from .standard_bank_connector import StandardBankConnector
from .capitec_connector import CapitecConnector
from .stanlib_connector import StanlibConnector
from .wells_fargo_connector import WellsFargoConnector
from .international_connector import InternationalConnector
from .zig_rail_connector import ZIGRailConnector
from .euroclear_connector import EuroclearConnector
from .clearstream_connector import ClearstreamConnector
from .investec_connector import InvestecConnector
from .absa_connector import ABSAConnector
from .fnb_connector import FNBConnector
from .rail_dispatcher import RailDispatcher

__all__ = [
    "BankingRailConnector",
    "BankingRailType",
    "PaymentRequest",
    "PaymentResponse",
    "PaymentStatus",
    "SlipCapture",
    "SARailConnector",
    "StandardBankConnector",
    "CapitecConnector",
    "StanlibConnector",
    "WellsFargoConnector",
    "InternationalConnector",
    "ZIGRailConnector",
    "EuroclearConnector",
    "ClearstreamConnector",
    "InvestecConnector",
    "ABSAConnector",
    "FNBConnector",
    "RailDispatcher",
]
