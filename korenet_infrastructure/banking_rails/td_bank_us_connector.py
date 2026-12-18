"""
KoreNet TD Bank (US) Banking Rail Connector.

TD Bank, N.A. (United States):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- BIC: TDOMUS33XXX · API: TD Commercial / Treasury OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.TDBankUS")

TD_BIC = "TDOMUS33XXX"
TD_SWIFT = "TDOMUS33"
TD_COUNTRY = "US"
TD_CURRENCY = "USD"
TD_API_BASE = os.environ.get("TD_BANK_US_API_BASE", "https://api.td.com/commercial/v1")
TD_AUTH_URL = os.environ.get("TD_BANK_US_AUTH_URL", "https://api.td.com/oauth2/token")

TD_CHANNELS = {
    "TD_ONLINE": "TD Commercial Plus / Online",
    "TREASURY_API": "TD Treasury Management API",
    "SWIFT_ALLIANCE": "TD SWIFT Alliance Access",
}


class TDBankUSConnector(H2HStatementMixin, InternationalConnector):
    """TD Bank, N.A. (US) connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "TD_BANK_US"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="TD Bank, N.A.",
            bic=TD_BIC,
            country=TD_COUNTRY,
            currency=TD_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TREASURY_API"
        if not self._api_base_url:
            self._api_base_url = TD_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to TD Bank US (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
