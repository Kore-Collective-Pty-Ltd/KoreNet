"""
KoreNet Goldman Sachs Banking Rail Connector.

Goldman Sachs Bank USA (United States):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- BIC: GSCMUS33XXX · API: Goldman Sachs Transaction Banking (TxB) OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.GoldmanSachs")

GS_BIC = "GSCMUS33XXX"
GS_SWIFT = "GSCMUS33"
GS_COUNTRY = "US"
GS_CURRENCY = "USD"
GS_API_BASE = os.environ.get("GOLDMAN_SACHS_API_BASE", "https://api.goldman.com/txb/v1")
GS_AUTH_URL = os.environ.get(
    "GOLDMAN_SACHS_AUTH_URL", "https://api.goldman.com/oauth2/token"
)

GS_CHANNELS = {
    "TXB_API": "Goldman Sachs Transaction Banking API",
    "HOST_TO_HOST": "Goldman Sachs Host-to-Host (H2H)",
    "SWIFT_ALLIANCE": "Goldman Sachs SWIFT Alliance Access",
}


class GoldmanSachsConnector(H2HStatementMixin, InternationalConnector):
    """Goldman Sachs Bank USA connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "GOLDMAN_SACHS"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="Goldman Sachs Bank USA",
            bic=GS_BIC,
            country=GS_COUNTRY,
            currency=GS_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TXB_API"
        if not self._api_base_url:
            self._api_base_url = GS_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Goldman Sachs (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
