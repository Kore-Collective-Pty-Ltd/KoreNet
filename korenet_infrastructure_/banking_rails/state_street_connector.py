"""
KoreNet State Street Banking Rail Connector.

State Street Bank & Trust Company (United States):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- Custody / institutional treasury correspondent.
- BIC: SBOSUS33XXX · API: State Street Digital / Treasury OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.StateStreet")

SS_BIC = "SBOSUS33XXX"
SS_SWIFT = "SBOSUS33"
SS_COUNTRY = "US"
SS_CURRENCY = "USD"
SS_API_BASE = os.environ.get(
    "STATE_STREET_API_BASE", "https://api.statestreet.com/treasury/v1"
)
SS_AUTH_URL = os.environ.get(
    "STATE_STREET_AUTH_URL", "https://api.statestreet.com/oauth2/token"
)

SS_CHANNELS = {
    "MY_STATE_STREET": "State Street MyStateStreet",
    "TREASURY_API": "State Street Treasury API",
    "SWIFT_ALLIANCE": "State Street SWIFT Alliance Access",
}


class StateStreetConnector(H2HStatementMixin, InternationalConnector):
    """State Street Bank & Trust connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "STATE_STREET"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="State Street Bank & Trust Company",
            bic=SS_BIC,
            country=SS_COUNTRY,
            currency=SS_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TREASURY_API"
        if not self._api_base_url:
            self._api_base_url = SS_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to State Street (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
