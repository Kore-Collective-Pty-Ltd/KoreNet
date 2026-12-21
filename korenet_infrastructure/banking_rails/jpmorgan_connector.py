"""
KoreNet JPMorgan Chase Banking Rail Connector.

Implements connectivity to JPMorgan Chase Bank, N.A. (United States):
- Fedwire Funds Service (RTGS, same-day final)
- ACH / Same-Day ACH (via the Federal Reserve)
- CHIPS (large-value net settlement)
- SWIFT gpi / ISO 20022 pacs.008 (cross-border)

JPMorgan Chase:
- BIC:  CHASUS33XXX
- ABA routing: 021000021
- CHIPS UID: 0002
- API: J.P. Morgan Access / Payments API (OAuth2 client credentials)

Extends InternationalConnector (SWIFT + correspondent-domestic routing).
FAIL CLOSED: unknown BIC or validation failure = REJECTED.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.JPMorgan")

JPM_BIC = "CHASUS33XXX"
JPM_SWIFT = "CHASUS33"
JPM_COUNTRY = "US"
JPM_CURRENCY = "USD"
JPM_ABA_ROUTING = "021000021"
JPM_CHIPS_UID = "0002"
JPM_API_BASE = os.environ.get(
    "JPMORGAN_API_BASE", "https://api.jpmorgan.com/payments/v2"
)
JPM_AUTH_URL = os.environ.get(
    "JPMORGAN_AUTH_URL", "https://api.jpmorgan.com/oauth2/token"
)

# J.P. Morgan payment channels
JPM_CHANNELS = {
    "ACCESS": "J.P. Morgan ACCESS",
    "PAYMENTS_API": "J.P. Morgan Payments API",
    "HOST_TO_HOST": "J.P. Morgan Host-to-Host (H2H)",
    "SWIFT_ALLIANCE": "J.P. Morgan SWIFT Alliance Access",
}


class JPMorganConnector(H2HStatementMixin, InternationalConnector):
    """JPMorgan Chase Bank, N.A. connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "JPMORGAN"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="JPMorgan Chase Bank, N.A.",
            bic=JPM_BIC,
            country=JPM_COUNTRY,
            currency=JPM_CURRENCY,
            rail_type=rail_type,
        )
        self._aba_routing = JPM_ABA_ROUTING
        self._chips_uid = JPM_CHIPS_UID
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = JPM_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to JPMorgan Chase (%s): rail=%s, status=%s, api=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
                self._api_base_url or "(correspondent)",
            )
        return connected
