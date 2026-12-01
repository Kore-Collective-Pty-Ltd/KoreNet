"""
KoreNet BNY Mellon Banking Rail Connector.

The Bank of New York Mellon (United States):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- Custody / treasury services correspondent.
- BIC: IRVTUS3NXXX · API: BNY Mellon NEXEN / Treasury Services OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.BNYMellon")

BNY_BIC = "IRVTUS3NXXX"
BNY_SWIFT = "IRVTUS3N"
BNY_COUNTRY = "US"
BNY_CURRENCY = "USD"
BNY_API_BASE = os.environ.get(
    "BNY_MELLON_API_BASE", "https://api.bnymellon.com/treasury/v1"
)
BNY_AUTH_URL = os.environ.get(
    "BNY_MELLON_AUTH_URL", "https://api.bnymellon.com/oauth2/token"
)

BNY_CHANNELS = {
    "NEXEN": "BNY Mellon NEXEN",
    "TREASURY_API": "BNY Mellon Treasury Services API",
    "SWIFT_ALLIANCE": "BNY Mellon SWIFT Alliance Access",
}


class BNYMellonConnector(H2HStatementMixin, InternationalConnector):
    """BNY Mellon connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "BNY_MELLON"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="The Bank of New York Mellon",
            bic=BNY_BIC,
            country=BNY_COUNTRY,
            currency=BNY_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TREASURY_API"
        if not self._api_base_url:
            self._api_base_url = BNY_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to BNY Mellon (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
