"""
KoreNet National Bank of Canada Banking Rail Connector.

National Bank of Canada (Canada — sixth-largest, major):
- Lynx (Bank of Canada high-value RTGS), ACSS (retail batch clearing),
  Interac e-Transfer (real-time retail), SWIFT gpi / ISO 20022 pacs.008.
- BIC: BNDCCAMMXXX · Institution number: 006 · API: NBC Business / NatBank APIs.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.NationalBankCA")

NBC_BIC = "BNDCCAMMXXX"
NBC_SWIFT = "BNDCCAMM"
NBC_COUNTRY = "CA"
NBC_CURRENCY = "CAD"
NBC_INSTITUTION = "006"
NBC_API_BASE = os.environ.get(
    "NATIONAL_BANK_CA_API_BASE", "https://api.nbc.ca/payments/v1"
)
NBC_AUTH_URL = os.environ.get(
    "NATIONAL_BANK_CA_AUTH_URL", "https://api.nbc.ca/oauth2/token"
)

NBC_CHANNELS = {
    "NBC_BUSINESS": "National Bank Business",
    "PAYMENTS_API": "National Bank Payments API",
    "SWIFT_ALLIANCE": "National Bank SWIFT Alliance Access",
}


class NationalBankConnector(H2HStatementMixin, InternationalConnector):
    """National Bank of Canada connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "NATIONAL_BANK"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="National Bank of Canada",
            bic=NBC_BIC,
            country=NBC_COUNTRY,
            currency=NBC_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = NBC_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = NBC_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to National Bank of Canada (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
