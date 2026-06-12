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

from .absa_connector import ABSAConnector
from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .bofa_connector import BofaConnector
from .capitec_connector import CapitecConnector
from .citibank_connector import CitibankConnector
from .clearstream_connector import ClearstreamConnector
from .euroclear_connector import EuroclearConnector
from .fnb_connector import FNBConnector
from .international_connector import InternationalConnector
from .investec_connector import InvestecConnector
from .rail_dispatcher import RailDispatcher
from .sa_rail_connector import SARailConnector
from .standard_bank_connector import StandardBankConnector
from .stanlib_connector import StanlibConnector
from .wells_fargo_connector import WellsFargoConnector
from .zig_rail_connector import ZIGRailConnector

__all__ = [
    "BankingRailConnector",
    "BankingRailType",
    "PaymentRequest",
    "PaymentResponse",
    "PaymentStatus",
    "SlipCapture",
    "SARailConnector",
    "BofaConnector",
    "StandardBankConnector",
    "CapitecConnector",
    "CitibankConnector",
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
