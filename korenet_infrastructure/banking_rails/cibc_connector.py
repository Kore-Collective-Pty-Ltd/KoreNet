"""
KoreNet Canadian Imperial Bank of Commerce (CIBC) Banking Rail Connector.

Canadian Imperial Bank of Commerce (Canada — Big Six):
- Lynx (Bank of Canada high-value RTGS), ACSS (retail batch clearing),
  Interac e-Transfer (real-time retail), SWIFT gpi / ISO 20022 pacs.008.
- BIC: CIBCCATTXXX · Institution number: 010 · API: CIBC Cash Management Online.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.CIBC")

CIBC_BIC = "CIBCCATTXXX"
CIBC_SWIFT = "CIBCCATT"
CIBC_COUNTRY = "CA"
CIBC_CURRENCY = "CAD"
CIBC_INSTITUTION = "010"
CIBC_API_BASE = os.environ.get("CIBC_API_BASE", "https://api.cibc.com/payments/v1")
CIBC_AUTH_URL = os.environ.get("CIBC_AUTH_URL", "https://api.cibc.com/oauth2/token")

CIBC_CHANNELS = {
    "CIBC_CASH_MGMT": "CIBC Cash Management Online",
    "PAYMENTS_API": "CIBC Payments API",
    "SWIFT_ALLIANCE": "CIBC SWIFT Alliance Access",
}


class CIBCConnector(H2HStatementMixin, InternationalConnector):
    """Canadian Imperial Bank of Commerce connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "CIBC"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="Canadian Imperial Bank of Commerce",
            bic=CIBC_BIC,
            country=CIBC_COUNTRY,
            currency=CIBC_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = CIBC_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = CIBC_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to CIBC (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
