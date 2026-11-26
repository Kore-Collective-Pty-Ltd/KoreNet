"""
KoreNet Capital One Banking Rail Connector.

Capital One, N.A. (United States):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- BIC: HIBKUS3EXXX · API: Capital One Commercial / Intellix OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.CapitalOne")

CAP1_BIC = "HIBKUS3EXXX"
CAP1_SWIFT = "HIBKUS3E"
CAP1_COUNTRY = "US"
CAP1_CURRENCY = "USD"
CAP1_API_BASE = os.environ.get(
    "CAPITAL_ONE_API_BASE", "https://api.capitalone.com/commercial/v1"
)
CAP1_AUTH_URL = os.environ.get(
    "CAPITAL_ONE_AUTH_URL", "https://api.capitalone.com/oauth2/token"
)

CAP1_CHANNELS = {
    "INTELLIX": "Capital One Intellix",
    "TREASURY_API": "Capital One Treasury API",
    "SWIFT_ALLIANCE": "Capital One SWIFT Alliance Access",
}


class CapitalOneConnector(H2HStatementMixin, InternationalConnector):
    """Capital One, N.A. connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "CAPITAL_ONE"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="Capital One, N.A.",
            bic=CAP1_BIC,
            country=CAP1_COUNTRY,
            currency=CAP1_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TREASURY_API"
        if not self._api_base_url:
            self._api_base_url = CAP1_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Capital One (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
