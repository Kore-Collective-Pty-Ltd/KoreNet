"""
KoreNet Nedbank South Africa Banking Rail Connector.

Implements connectivity to Nedbank Limited (South Africa) — one of the SA "big five":
- PASA EFT / Same-Day EFT
- PayShap (real-time low-value)
- BankservAfrica RTC (Real-Time Clearing)
- SAMOS RTGS (SARB high-value real-time)
- SWIFT gpi (cross-border)

Nedbank API:
- Base URL: https://api.nedbank.co.za/apimarket/v3
- Auth: OAuth2 client credentials + mutual TLS
- Channels: Nedbank Business Hub, Host-to-Host, API Marketplace

Nedbank:
- BIC: NEDSZAJJ
- Universal Branch Code: 198765

Extends SARailConnector. FAIL CLOSED: any validation failure blocks the payment.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from .base import BankingRailType
from .h2h_statement_channel import H2HStatementMixin
from .sa_rail_connector import SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.Nedbank")

# Nedbank configuration
NEDBANK_API_BASE = os.environ.get(
    "NEDBANK_API_BASE", "https://api.nedbank.co.za/apimarket/v3"
)
NEDBANK_AUTH_URL = os.environ.get(
    "NEDBANK_AUTH_URL", "https://api.nedbank.co.za/oauth2/token"
)
NEDBANK_BIC = "NEDSZAJJ"
NEDBANK_BRANCH = "198765"
NEDBANK_SWIFT = "NEDSZAJJ"

# Nedbank payment channels
NEDBANK_CHANNELS = {
    "BUSINESS_HUB": "Nedbank Business Hub",
    "HOST_TO_HOST": "Nedbank Host-to-Host (H2H)",
    "API_MARKETPLACE": "Nedbank API Marketplace",
    "SWIFT_ALLIANCE": "Nedbank SWIFT Alliance Access",
}

# Nedbank payment types
NEDBANK_PAYMENT_TYPES = {
    "INTRA": "Internal transfer (within Nedbank)",
    "EFT": "Electronic Funds Transfer (to other SA banks)",
    "RTC": "BankservAfrica Real-Time Clearing",
    "RTGS": "SAMOS Real-Time Gross Settlement (high-value)",
    "PAYSHAP": "PayShap instant payment",
    "SWIFT": "International SWIFT payment",
}


class NedbankConnector(H2HStatementMixin, SARailConnector):
    """
    Nedbank Limited banking rail connector.

    Extends SARailConnector with Nedbank-specific:
    - OAuth2 authentication against the Nedbank API Marketplace
    - Payment initiation via Business Hub / Host-to-Host
    - Real-time status polling and confirmation slip capture
    - Beneficiary validation against the Nedbank directory
    """

    STATEMENT_ENV_PREFIX = "NEDBANK"

    def __init__(self, rail_type: BankingRailType = BankingRailType.SAMOS_RTGS) -> None:
        super().__init__(
            bank_name="Nedbank Limited",
            bic=NEDBANK_BIC,
            rail_type=rail_type,
        )
        self._api_base_url = NEDBANK_API_BASE
        self._auth_url = NEDBANK_AUTH_URL
        self._channel = "API_MARKETPLACE"
        self._branch_code = NEDBANK_BRANCH

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to the Nedbank API (OAuth2 + mTLS)."""
        self._channel = credentials.get(
            "channel", os.environ.get("NEDBANK_H2H_CHANNEL", "API_MARKETPLACE")
        )
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("auth_url"):
            self._auth_url = str(credentials["auth_url"]).strip()
        # Route the SARailConnector OAuth flow at the Nedbank token endpoint by default.
        credentials = dict(credentials)
        credentials.setdefault("token_url", self._auth_url)
        credentials.setdefault("api_base_url", self._api_base_url)
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to Nedbank (%s): rail=%s, status=%s, channel=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
                self._channel,
            )
        return connected
