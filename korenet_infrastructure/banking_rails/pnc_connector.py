"""
KoreNet PNC Bank Banking Rail Connector.

PNC Bank, N.A. (United States):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- BIC: PNCCUS33XXX · API: PINACLE Treasury Management OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.PNC")

PNC_BIC = "PNCCUS33XXX"
PNC_SWIFT = "PNCCUS33"
PNC_COUNTRY = "US"
PNC_CURRENCY = "USD"
PNC_API_BASE = os.environ.get("PNC_API_BASE", "https://api.pnc.com/treasury/v1")
PNC_AUTH_URL = os.environ.get("PNC_AUTH_URL", "https://api.pnc.com/oauth2/token")

PNC_CHANNELS = {
    "PINACLE": "PNC PINACLE",
    "TREASURY_API": "PNC Treasury Management API",
    "SWIFT_ALLIANCE": "PNC SWIFT Alliance Access",
}


class PNCConnector(H2HStatementMixin, InternationalConnector):
    """PNC Bank, N.A. connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "PNC"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="PNC Bank, N.A.",
            bic=PNC_BIC,
            country=PNC_COUNTRY,
            currency=PNC_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TREASURY_API"
        if not self._api_base_url:
            self._api_base_url = PNC_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to PNC Bank (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
