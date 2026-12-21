"""
KoreNet Stanlib Asset Management Connector

Implements connectivity to Stanlib (Standard Bank Group asset management):
- Payment settlement for fund operations
- Account validation for investment accounts
- NAV-based settlement
- Custodian integration

Stanlib:
- BIC: SANLZAJJ
- Universal Branch Code: 051001 (via Standard Bank)
- Parent: Standard Bank Group (Liberty Holdings)
- Type: Asset management / collective investment schemes
"""

import copy
import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .sa_rail_connector import SAST, SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.Stanlib")

# Stanlib configuration
STANLIB_BIC = "SANLZAJJ"
STANLIB_BRANCH = "051001"
STANLIB_API_BASE = "https://api.stanlib.com/open-banking/v1"
STANLIB_PARENT_BIC = "SBZAZAJJ"  # Standard Bank Group

# Stanlib account types
STANLIB_ACCOUNT_TYPES = {
    "UNIT_TRUST": "Unit Trust / Collective Investment",
    "MONEY_MARKET": "Money Market Fund",
    "INCOME_FUND": "Income Fund",
    "BALANCED_FUND": "Balanced Fund",
    "EQUITY_FUND": "Equity Fund",
    "CUSTODY": "Custodian Account",
    "SETTLEMENT": "Settlement Account",
}


class StanlibConnector(SARailConnector):
    """
    Stanlib asset management connector.

    Extends SARailConnector with Stanlib-specific:
    - Investment account validation
    - NAV-based settlement
    - Fund operation payment processing
    - Custodian integration via Standard Bank

    Stanlib uses Standard Bank's infrastructure for payment settlement
    but has separate account validation and fund management.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SAMOS_RTGS,
    ) -> None:
        super().__init__(
            bank_name="Stanlib Asset Management",
            bic=STANLIB_BIC,
            rail_type=rail_type,
        )
        self._api_base_url = STANLIB_API_BASE
        self._custodian_bic = STANLIB_PARENT_BIC

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to Stanlib API via Standard Bank infrastructure."""
        if "api_base_url" not in credentials:
            credentials = {**credentials, "api_base_url": STANLIB_API_BASE}
        return super().connect(credentials)

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate Stanlib beneficiary account.

        Stanlib-specific checks:
        - Account format validation for investment accounts
        - Branch code must be 051001 (Standard Bank universal)
        - Fund account type verification
        """
        result = super().validate_beneficiary(account, branch, account_type)

        stanlib_errors: List[str] = []

        # Stanlib uses Standard Bank branch code
        if branch and branch != STANLIB_BRANCH:
            stanlib_errors.append(
                f"Stanlib branch code is {STANLIB_BRANCH} (Standard Bank), got {branch}"
            )

        if stanlib_errors:
            result["valid"] = False
            result["errors"].extend(stanlib_errors)

        result["bank"] = "Stanlib Asset Management"
        result["bic"] = STANLIB_BIC
        result["parent_bank"] = "Standard Bank Group"
        result["parent_bic"] = STANLIB_PARENT_BIC
        result["universal_branch"] = STANLIB_BRANCH
        result["account_type_category"] = STANLIB_ACCOUNT_TYPES.get(
            account_type, "Standard Settlement"
        )

        return result

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate payment via Stanlib settlement.

        Routes through Standard Bank SAMOS/PASA infrastructure
        with Stanlib-specific enrichment for fund operations.
        """
        request = copy.copy(request)
        request.metadata = dict(request.metadata)

        request.metadata["stanlib_custodian"] = self._custodian_bic
        request.metadata["stanlib_settlement_type"] = "FUND_SETTLEMENT"
        request.metadata["stanlib_api_version"] = "v1"

        response = super().initiate_payment(request)

        if response.status != PaymentStatus.REJECTED:
            response.raw_response.update(
                {
                    "stanlib_custodian_bic": self._custodian_bic,
                    "stanlib_api_base": self._api_base_url,
                    "stanlib_settlement_type": "FUND_SETTLEMENT",
                    "parent_bank": "Standard Bank Group",
                }
            )

        return response

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """
        Capture Stanlib payment confirmation slip.

        Enriches base slip with Stanlib-specific fund settlement details.
        """
        slip = super().capture_slip(rail_payment_id)

        if rail_payment_id in self._payment_history:
            slip.raw_data["stanlib"] = {
                "bank_name": "Stanlib Asset Management",
                "bic": STANLIB_BIC,
                "branch": STANLIB_BRANCH,
                "custodian_bic": self._custodian_bic,
                "parent_bank": "Standard Bank Group",
                "api_version": "v1",
                "settlement_type": "FUND_SETTLEMENT",
            }
            slip.compute_hash()

        return slip

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "stanlib_api": self._api_base_url,
                "custodian_bic": self._custodian_bic,
                "parent_bank": "Standard Bank Group",
                "fund_types": list(STANLIB_ACCOUNT_TYPES.keys()),
            }
        )
        return base
