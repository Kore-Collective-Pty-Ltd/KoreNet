"""
KoreNet Truist Bank Banking Rail Connector.

Truist Bank (United States, BB&T + SunTrust successor):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- BIC: SNTRUS3AXXX · API: Truist Commercial / Treasury OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.Truist")

TRUIST_BIC = "SNTRUS3AXXX"
TRUIST_SWIFT = "SNTRUS3A"
TRUIST_COUNTRY = "US"
TRUIST_CURRENCY = "USD"
TRUIST_API_BASE = os.environ.get(
    "TRUIST_API_BASE", "https://api.truist.com/commercial/v1"
)
TRUIST_AUTH_URL = os.environ.get(
    "TRUIST_AUTH_URL", "https://api.truist.com/oauth2/token"
)

TRUIST_CHANNELS = {
    "DIGITAL_COMMERCIAL": "Truist Digital Commercial",
    "TREASURY_API": "Truist Treasury Management API",
    "SWIFT_ALLIANCE": "Truist SWIFT Alliance Access",
}


class TruistConnector(H2HStatementMixin, InternationalConnector):
    """Truist Bank connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "TRUIST"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="Truist Bank",
            bic=TRUIST_BIC,
            country=TRUIST_COUNTRY,
            currency=TRUIST_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TREASURY_API"
        if not self._api_base_url:
            self._api_base_url = TRUIST_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Truist Bank (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
