"""
KoreNet Scotiabank (Bank of Nova Scotia) Banking Rail Connector.

The Bank of Nova Scotia — Scotiabank (Canada — Big Six):
- Lynx (Bank of Canada high-value RTGS), ACSS (retail batch clearing),
  Interac e-Transfer (real-time retail), SWIFT gpi / ISO 20022 pacs.008.
- BIC: NOSCCATTXXX · Institution number: 002 · API: ScotiaConnect.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.Scotiabank")

BNS_BIC = "NOSCCATTXXX"
BNS_SWIFT = "NOSCCATT"
BNS_COUNTRY = "CA"
BNS_CURRENCY = "CAD"
BNS_INSTITUTION = "002"
BNS_API_BASE = os.environ.get(
    "SCOTIABANK_API_BASE", "https://api.scotiabank.com/payments/v1"
)
BNS_AUTH_URL = os.environ.get(
    "SCOTIABANK_AUTH_URL", "https://api.scotiabank.com/oauth2/token"
)

BNS_CHANNELS = {
    "SCOTIA_CONNECT": "ScotiaConnect",
    "PAYMENTS_API": "Scotiabank Payments API",
    "SWIFT_ALLIANCE": "Scotiabank SWIFT Alliance Access",
}


class ScotiabankConnector(H2HStatementMixin, InternationalConnector):
    """The Bank of Nova Scotia (Scotiabank) connector — Lynx / ACSS / Interac + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "SCOTIABANK"

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="The Bank of Nova Scotia",
            bic=BNS_BIC,
            country=BNS_COUNTRY,
            currency=BNS_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = BNS_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = BNS_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Scotiabank (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
