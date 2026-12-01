"""
KoreNet U.S. Bank (U.S. Bancorp) Banking Rail Connector.

U.S. Bank National Association (United States):
- Fedwire (RTGS), ACH / Same-Day ACH, CHIPS, SWIFT gpi / ISO 20022 pacs.008.
- BIC: USBKUS44XXX · API: U.S. Bank SinglePoint / Treasury Management OAuth2.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.USBancorp")

USB_BIC = "USBKUS44XXX"
USB_SWIFT = "USBKUS44"
USB_COUNTRY = "US"
USB_CURRENCY = "USD"
USB_API_BASE = os.environ.get(
    "US_BANCORP_API_BASE", "https://api.usbank.com/treasury/v1"
)
USB_AUTH_URL = os.environ.get(
    "US_BANCORP_AUTH_URL", "https://api.usbank.com/oauth2/token"
)

USB_CHANNELS = {
    "SINGLEPOINT": "U.S. Bank SinglePoint",
    "TREASURY_API": "U.S. Bank Treasury Management API",
    "SWIFT_ALLIANCE": "U.S. Bank SWIFT Alliance Access",
}


class USBancorpConnector(H2HStatementMixin, InternationalConnector):
    """U.S. Bank National Association connector — Fedwire / ACH / CHIPS + SWIFT gpi."""

    STATEMENT_ENV_PREFIX = "US_BANCORP"

    def __init__(self, rail_type: BankingRailType = BankingRailType.FEDWIRE) -> None:
        super().__init__(
            bank_name="U.S. Bank National Association",
            bic=USB_BIC,
            country=USB_COUNTRY,
            currency=USB_CURRENCY,
            rail_type=rail_type,
        )
        self._channel = "TREASURY_API"
        if not self._api_base_url:
            self._api_base_url = USB_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to U.S. Bank (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected
