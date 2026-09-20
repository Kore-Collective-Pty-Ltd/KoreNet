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
from .bank_zero_connector import BankZeroConnector
from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .bny_mellon_connector import BNYMellonConnector
from .bofa_connector import BofaConnector
from .capital_one_connector import CapitalOneConnector
from .capitec_connector import CapitecConnector
from .citibank_connector import CitibankConnector
from .clearstream_connector import ClearstreamConnector
from .csob_sk_camt053 import Camt053ParseError, parse_camt053
from .csob_sk_collector import CollectedFile, CsobSkSftpCollector
from .csob_sk_connector import CsobSkConnector
from .csob_sk_ledger_sync import CsobSkLedgerSync, LedgerSyncResult
from .csob_sk_pain002 import Pain002ParseError, Pain002Report, parse_pain002
from .euroclear_connector import EuroclearConnector
from .fnb_connector import FNBConnector
from .goldman_sachs_connector import GoldmanSachsConnector
from .international_connector import InternationalConnector
from .investec_connector import InvestecConnector
from .jpmorgan_connector import JPMorganConnector
from .nedbank_connector import NedbankConnector
from .pnc_connector import PNCConnector
from .rail_dispatcher import RailDispatcher
from .sa_rail_connector import SARailConnector
from .standard_bank_connector import StandardBankConnector
from .stanlib_connector import StanlibConnector
from .state_street_connector import StateStreetConnector
from .td_bank_us_connector import TDBankUSConnector
from .truist_connector import TruistConnector
from .tyme_bank_connector import TymeBankConnector
from .us_bancorp_connector import USBancorpConnector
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
    "CsobSkConnector",
    "CsobSkLedgerSync",
    "CsobSkSftpCollector",
    "parse_camt053",
    "Camt053ParseError",
    "parse_pain002",
    "Pain002Report",
    "Pain002ParseError",
    "CollectedFile",
    "LedgerSyncResult",
    "InvestecConnector",
    "ABSAConnector",
    "FNBConnector",
    "NedbankConnector",
    "JPMorganConnector",
    "GoldmanSachsConnector",
    "USBancorpConnector",
    "PNCConnector",
    "TruistConnector",
    "CapitalOneConnector",
    "TDBankUSConnector",
    "BNYMellonConnector",
    "StateStreetConnector",
    "NedbankConnector",
    "TymeBankConnector",
    "BankZeroConnector",
    "RailDispatcher",
]
